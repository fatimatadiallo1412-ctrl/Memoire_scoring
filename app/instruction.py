"""Instruction du dossier : vérifications de l'agent de crédit avant la décision.

Règles de politique de crédit, distinctes du modèle : le score n'est pas modifié par ce formulaire.
"""
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.calendrier import mensualite_constante
from app.historique import resume_historique
from app.models import Client, Credit, DemandeCredit, ProduitCredit
from app.models.enums import StatutDossier
from app.parametres import lire_parametres

# Un crédit dans l'un de ces statuts n'est pas soldé.
STATUTS_NON_SOLDES = (StatutDossier.DECAISSE, StatutDossier.EN_REMBOURSEMENT, StatutDossier.CONTENTIEUX)


def prets_non_soldes(session: Session, demande: DemandeCredit) -> list[str]:
    """Numéros des autres dossiers du client dont le crédit n'est pas soldé."""
    return list(session.scalars(
        select(DemandeCredit.numero)
        .join(Credit, Credit.demande_id == DemandeCredit.id)
        .where(DemandeCredit.client_id == demande.client_id,
               DemandeCredit.id != demande.id,
               DemandeCredit.statut.in_(STATUTS_NON_SOLDES))
        .order_by(DemandeCredit.id)))


def contexte_instruction(session: Session, demande: DemandeCredit) -> dict:
    """Ce que l'application sait déjà, sans ressaisie par l'agent."""
    client = session.get(Client, demande.client_id)
    produit = session.get(ProduitCredit, demande.produit_id)
    return {
        "revenu_mensuel": client.revenu_mensuel,
        "mensualite_demandee": mensualite_constante(
            demande.montant_demande, demande.duree_mois, float(produit.taux_annuel) / 100),
        "endettement_max": float(lire_parametres(session)["endettement_max"]),
        # resume_historique compte ce qui précède le jour donné : demain, pour inclure aujourd'hui.
        "historique": resume_historique(session, client.id, date.today() + timedelta(days=1)),
        "prets_non_soldes": prets_non_soldes(session, demande),
    }


def alertes_instruction(saisie: dict, contexte: dict) -> tuple[float | None, list[str]]:
    """Taux d'endettement toutes mensualités comprises, et points qui exigent une justification."""
    revenu = contexte["revenu_mensuel"]
    charges = contexte["mensualite_demandee"] + saisie["mensualites_externes"]
    endettement = round(charges / revenu, 3) if revenu > 0 else None

    alertes = []
    if not saisie["bic_consulte"]:
        alertes.append("bic_non_consulte")
    elif saisie["bic_impaye"]:
        alertes.append("impaye_bic")
    if endettement is None or endettement > contexte["endettement_max"]:
        alertes.append("endettement_total")
    return endettement, alertes
