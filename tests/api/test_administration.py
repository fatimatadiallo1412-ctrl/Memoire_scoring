"""Veille de l'administrateur : compteurs « à traiter » et activité récente."""
import pytest


@pytest.mark.parametrize("qui", ["agent", "directeur"])
@pytest.mark.parametrize("route", ["/administration/compteurs", "/administration/activite"])
def test_reserve_a_l_administrateur(api, entetes, qui, route):
    assert api.get(route, headers=entetes[qui]).status_code == 403


def test_un_message_de_contact_augmente_le_compteur(api, entetes):
    avant = api.get("/administration/compteurs", headers=entetes["admin"]).json()["messages_non_traites"]
    r = api.post("/contact", json={"nom": "Prospect Test", "email": "prospect.test@gmail.com",
                                   "objet": "Devenir client", "message": "Je souhaite ouvrir un compte."})
    assert r.status_code == 201, r.text
    apres = api.get("/administration/compteurs", headers=entetes["admin"]).json()["messages_non_traites"]
    assert apres == avant + 1


def test_un_nouveau_client_apparait_dans_l_activite(api, entetes, nouveau_client):
    avant = api.get("/administration/compteurs", headers=entetes["admin"]).json()["nouveaux_clients_7j"]
    client = nouveau_client(qui="agent")
    compteurs = api.get("/administration/compteurs", headers=entetes["admin"]).json()
    assert compteurs["nouveaux_clients_7j"] == avant + 1

    activite = api.get("/administration/activite?categorie=clients", headers=entetes["admin"]).json()
    dernier = activite[0]
    assert dernier["action"] == "client_cree"
    assert dernier["cible"] == f"{client['prenom']} {client['nom']}"
    assert dernier["auteur"] == "Agent de test"
    assert dernier["auteur_role"] == "agent_credit"


def test_l_ouverture_d_un_espace_client_est_visible(api, entetes, nouveau_client):
    client = nouveau_client(qui="agent")
    r = api.post("/comptes/client", json={"client_id": client["id"], "email": f"client.test{client['id']}@gmail.com"},
                 headers=entetes["agent"])
    assert r.status_code == 201, r.text
    actions = [e["action"] for e in api.get("/administration/activite", headers=entetes["admin"]).json()[:3]]
    assert "compte_client_cree" in actions


def test_les_dossiers_de_credit_n_apparaissent_pas(api, entetes, dossier_soumis):
    """Scores, décisions et paiements restent hors de la vue de l'administrateur."""
    actions = {e["action"] for e in api.get("/administration/activite?limite=300", headers=entetes["admin"]).json()}
    assert not actions & {"dossier_cree", "dossier_score", "dossier_soumis", "decision", "decaissement", "paiement"}


def test_categorie_inconnue_refusee(api, entetes):
    assert api.get("/administration/activite?categorie=dossiers", headers=entetes["admin"]).status_code == 422
