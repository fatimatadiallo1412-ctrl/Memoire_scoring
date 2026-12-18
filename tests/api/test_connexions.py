"""Traçabilité des accès : heures de connexion et de déconnexion visibles par l'administrateur."""
import pytest

from tests.api.conftest import COMPTES, MOT_DE_PASSE


def _connecter(api, cle):
    r = api.post("/auth/login", data={"username": COMPTES[cle][0], "password": MOT_DE_PASSE},
                 headers={"User-Agent": "Navigateur de test"})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


@pytest.mark.parametrize("qui", ["agent", "directeur"])
def test_reserve_a_l_administrateur(api, entetes, qui):
    assert api.get("/administration/connexions", headers=entetes[qui]).status_code == 403


def test_connexion_puis_deconnexion_tracees(api, entetes):
    jeton = _connecter(api, "directeur")
    session = api.get("/administration/connexions?role=decideur", headers=entetes["admin"]).json()[0]
    assert session["utilisateur"] == "Directeur de test"
    assert session["statut"] == "en_ligne" and session["deconnexion"] is None
    assert session["navigateur"] == "Navigateur de test"

    assert api.post("/auth/logout", headers=jeton).status_code == 204
    apres = next(s for s in api.get("/administration/connexions?role=decideur", headers=entetes["admin"]).json()
                 if s["id"] == session["id"])
    assert apres["statut"] == "deconnectee" and apres["deconnexion"] is not None


def test_le_jeton_ne_sert_plus_apres_deconnexion(api):
    jeton = _connecter(api, "agent2")
    assert api.get("/auth/me", headers=jeton).status_code == 200
    api.post("/auth/logout", headers=jeton)
    assert api.get("/auth/me", headers=jeton).status_code == 401


def test_deconnexion_sans_jeton_sans_erreur(api):
    assert api.post("/auth/logout").status_code == 204
    assert api.post("/auth/logout", headers={"Authorization": "Bearer abc.def.ghi"}).status_code == 204


def test_filtre_par_role(api, entetes):
    _connecter(api, "agent")
    roles = {s["role"] for s in api.get("/administration/connexions?role=agent_credit",
                                        headers=entetes["admin"]).json()}
    assert roles == {"agent_credit"}


def test_echec_de_connexion_visible_dans_l_activite(api, entetes):
    api.post("/auth/login", data={"username": COMPTES["agent2"][0], "password": "mauvais"})
    dernier = api.get("/administration/activite?categorie=acces", headers=entetes["admin"]).json()[0]
    assert dernier["action"] == "connexion_echouee"
    assert dernier["cible"] == "Second agent de test"
    _connecter(api, "agent2")             # remet le compteur d'échecs à zéro
