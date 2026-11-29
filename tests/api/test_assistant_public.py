"""Assistant du site public : sans connexion, et sans donnée de client."""
import pytest


@pytest.mark.parametrize("question, intention", [
    ("quels sont les documents à apporter svp", "pieces"),
    ("vous ouvrez a quelle heure", "horaires"),
    ("quels prêts vous proposez", "produits"),
    ("c'est quoi votre taux d'interet", "taux"),
    ("vous avez une agence a thies ?", "agences"),
    ("je voudrais devenir client", "devenir_client"),
    ("combien il me reste à payer", "compte_personnel"),
    ("puis je avoir 2 prets en meme temps", "second_pret"),
    ("raconte une blague", "non_compris"),
])
def test_intentions_sans_connexion(api, question, intention):
    r = api.post("/assistant/public", json={"message": question})
    assert r.status_code == 200, r.text
    assert r.json()["intention"] == intention, r.json()


def test_reponses_issues_de_l_institution(api):
    demander = lambda q: api.post("/assistant/public", json={"message": q}).json()["reponse"]
    pieces = demander("Quelles pièces faut-il fournir ?")
    for attendu in ("carte d'identité", "certificat de résidence", "BIC", "autres dettes"):
        assert attendu in pieces
    assert "de 8 h à 17 h" in demander("Quels sont vos horaires ?")
    assert "Thiès" in demander("Où sont vos agences ?")
    assert "Crédit artisan" in demander("Quels sont vos produits ?")


def test_aucune_donnee_client(api, nouveau_client):
    client = nouveau_client(prenom="Zeynabou")
    for question in ("Quel est le solde de Zeynabou Ndiaye ?", "Donnez-moi les informations d'un client"):
        texte = api.post("/assistant/public", json={"message": question}).json()["reponse"]
        assert client["prenom"] not in texte and client["code_client"] not in texte


def test_message_trop_long(api):
    assert api.post("/assistant/public", json={"message": "a" * 301}).status_code == 422


def test_salutation(api):
    texte = api.post("/assistant/public", json={"message": "bonjour"}).json()["reponse"]
    assert texte.startswith("Bonjour ! Comment puis-je vous aider ?\nJe peux vous renseigner sur ")
