"""Formulaire d'instruction : contrôles, alertes et blocage d'un second prêt."""
from tests.api.conftest import instruction


def _dossier_score(api, entetes, base, client, montant=200_000):
    a = entetes["agent"]
    r = api.post("/demandes", headers=a, json={"client_id": client["id"], "produit_id": base["produits"]["MICRO"],
                                               "montant_demande": montant, "duree_mois": 12})
    assert r.status_code == 201, r.text
    numero = r.json()["id"]
    for etape in ("completer", "scorer"):
        assert api.post(f"/demandes/{numero}/{etape}", headers=a).status_code == 200
    return numero


def _instruire(api, entetes, numero, **modifs):
    return api.post(f"/demandes/{numero}/instruire", headers=entetes["agent"], json=instruction(**modifs))


def test_formulaire_incomplet_refuse(api, entetes, base, nouveau_client):
    numero = _dossier_score(api, entetes, base, nouveau_client())
    for modifs in ({"infos_verifiees": False}, {"bic_accord_client": False}, {"bic_impaye": None},
                   {"bic_date": "2999-01-01"}, {"bic_consulte": False}, {"avis": "   court   "}):
        assert _instruire(api, entetes, numero, **modifs).status_code == 422, modifs


def test_alerte_exige_une_justification(api, entetes, base, nouveau_client):
    numero = _dossier_score(api, entetes, base, nouveau_client())
    modifs = {"mensualites_externes": 100_000, "bic_impaye": True}
    assert _instruire(api, entetes, numero, justification_alertes="  ", **modifs).status_code == 422
    r = _instruire(api, entetes, numero, **modifs)
    assert r.status_code == 200, r.text
    fiche = r.json()["instruction"]
    assert fiche["alertes"] == ["impaye_bic", "endettement_total"]
    assert fiche["endettement_total"] > fiche["endettement_max"]


def test_bic_non_consulte_avec_motif(api, entetes, base, nouveau_client):
    numero = _dossier_score(api, entetes, base, nouveau_client())
    r = _instruire(api, entetes, numero, bic_consulte=False, bic_motif_non_consultation="Service indisponible")
    assert r.status_code == 200, r.text
    fiche = r.json()["instruction"]
    assert fiche["alertes"] == ["bic_non_consulte"] and fiche["bic_impaye"] is None


def test_pret_non_solde_bloque_puis_libere(api, entetes, base, nouveau_client):
    client = nouveau_client(revenu=400_000)
    a, d = entetes["agent"], entetes["directeur"]
    premier = _dossier_score(api, entetes, base, client)
    second = _dossier_score(api, entetes, base, client)
    assert _instruire(api, entetes, premier).status_code == 200
    assert api.post(f"/demandes/{premier}/soumettre", headers=a).status_code == 200
    r = api.post(f"/demandes/{premier}/decider", headers=d,
                 json={"decision": "accorder", "commentaire": "Dossier examiné."})
    assert r.status_code == 201, r.text
    r = api.post(f"/demandes/{premier}/decaisser", headers=a, json={"mode_decaissement": "especes"})
    assert r.status_code == 201, r.text
    credit = r.json()

    r = _instruire(api, entetes, second)
    assert r.status_code == 409 and "non soldé" in r.json()["detail"]

    total = sum(e["montant_du"] for e in api.get(f"/credits/{credit['id']}/echeances", headers=a).json())
    r = api.post(f"/credits/{credit['id']}/paiements", headers=a, json={"montant": total})
    assert r.status_code == 201, r.text
    r = _instruire(api, entetes, second)
    assert r.status_code == 200, r.text
    assert r.json()["instruction"]["historique"]["nb_credits_anterieurs"] == 1
