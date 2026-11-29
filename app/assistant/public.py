"""Assistant du site public : questions générales sur l'institution.

Il n'accède à AUCUNE donnée de client : ses réponses viennent de textes rédigés à l'avance et
des seuls référentiels « agences » et « produits de crédit ».
"""
from functools import lru_cache

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.assistant.classifieur import RACINE, charger_phrases, entrainer
from app.models import Agence, ProduitCredit

FICHIER_PHRASES = RACINE / "data" / "assistant" / "phrases_public.csv"
SEUIL = 0.30

# Produits présentés sur la page « Nos produits » (voir frontend/src/vitrine.js).
PRODUITS_PUBLICS = ("COMMERCE", "ARTISAN", "AGRICOLE", "EQUIPEMENT")
PIECES = ("la carte d'identité",
          "le certificat de résidence",
          "l'accord pour la consultation du Bureau d'Information sur le Crédit (BIC)",
          "la déclaration de vos autres dettes")
HORAIRES = "Nos agences sont ouvertes du lundi au vendredi, de 8 h à 17 h."

SUJETS = "nos produits et leurs taux, les pièces à fournir, nos agences et horaires, ou comment devenir client"
TEXTES = {
    "salutation": f"Bonjour ! Comment puis-je vous aider ?\nJe peux vous renseigner sur {SUJETS}.",
    "remerciement": "Avec plaisir. N'hésitez pas si vous avez une autre question.",
    "aide": f"Posez-moi une question sur {SUJETS}.",
    "pieces": "Pour une demande de crédit, préparez :\n- " + "\n- ".join(PIECES),
    "horaires": HORAIRES,
    "devenir_client": ("Présentez votre projet à un gestionnaire en agence : il faut être majeur et apporter "
                       "les pièces demandées. Vous pouvez aussi nous écrire depuis la page « Contactez-nous »."),
    "second_pret": "Un prêt en cours chez nous doit être soldé avant d'en obtenir un nouveau.",
    "contact": "Écrivez-nous depuis la page « Contactez-nous », ou passez en agence. " + HORAIRES,
    "compte_personnel": ("Je n'ai accès à aucun compte ni dossier. Si vous êtes client, connectez-vous à votre "
                         "espace ; sinon, ou en cas de difficulté, rapprochez-vous de votre agence."),
    "non_compris": f"Je n'ai pas compris votre question. Je peux répondre sur {SUJETS}.",
}


@lru_cache(maxsize=1)
def modele_public():
    return entrainer(charger_phrases(FICHIER_PHRASES))


def comprendre_public(texte: str) -> tuple[str, float]:
    modele = modele_public()
    proba = modele.predict_proba([texte])[0]
    indice = int(proba.argmax())
    intention, confiance = str(modele.classes_[indice]), float(proba[indice])
    if intention == "hors_sujet" or confiance < SEUIL:
        return "non_compris", confiance
    return intention, confiance


def _fcfa(montant: int) -> str:
    return f"{montant:,}".replace(",", "\u00a0")   # espace insécable : le nombre ne se coupe pas


def _produits(session: Session):
    return session.scalars(select(ProduitCredit).where(
        ProduitCredit.actif.is_(True), ProduitCredit.code.in_(PRODUITS_PUBLICS))
        .order_by(ProduitCredit.libelle)).all()


def repondre_public(intention: str, session: Session) -> str:
    if intention == "produits":
        lignes = [f"- {p.libelle} : {_fcfa(p.montant_min)} à {_fcfa(p.montant_max)} FCFA, "
                  f"sur {p.duree_min_mois} à {p.duree_max_mois} mois" for p in _produits(session)]
        return "Nos crédits :\n" + "\n".join(lignes)
    if intention == "taux":
        lignes = [f"- {p.libelle} : {float(p.taux_annuel):g} % par an".replace(".", ",")
                  for p in _produits(session)]
        return "Nos taux d'intérêt :\n" + "\n".join(lignes)
    if intention == "agences":
        agences = session.scalars(select(Agence).where(Agence.actif.is_(True)).order_by(Agence.nom)).all()
        return "Nos agences :\n" + "\n".join(f"- {a.nom} ({a.zone})" for a in agences) + "\n" + HORAIRES
    return TEXTES[intention]
