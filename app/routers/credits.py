from datetime import date
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.calendrier import generer_calendrier, mensualite_constante
from app.db import get_session
from app.deps import exiger_roles
from app.models import Credit, Decision, Echeance, Journal, ProduitCredit, Utilisateur
from app.models.enums import Role, StatutDossier
from app.routers.demandes import LECTURE, charger_demande, exiger_aucun_pret_non_solde
from app.portefeuille import credit_accessible
from app.schemas import CreditOut, DecaissementIn, EcheanceOut
from app.workflow import changer_statut
from sqlalchemy import func, select
from app.models import Credit, Decision, DemandeCredit, Echeance, Journal, Paiement, ProduitCredit, Utilisateur
from app.schemas import (CreditOut, DecaissementIn, EcheanceOut, PaiementIn,
                         PaiementOut, SituationOut)
from app.suivi import situation_credit
router = APIRouter(tags=["crédits"])


@router.post("/demandes/{demande_id}/decaisser", response_model=CreditOut,
             status_code=status.HTTP_201_CREATED)
def decaisser(demande_id: int, donnees: DecaissementIn | None = None,
              session: Session = Depends(get_session),
              utilisateur: Utilisateur = Depends(
                  exiger_roles(Role.AGENT_CREDIT))):
    demande = charger_demande(session, demande_id, utilisateur)
    if demande.statut not in (StatutDossier.ACCORDE, StatutDossier.ACCORDE_MODIFIE):
        raise HTTPException(status.HTTP_409_CONFLICT,
                            "Seul un dossier accordé peut être décaissé")
    exiger_aucun_pret_non_solde(session, demande)

    # Les conditions du crédit sont celles de la dernière décision du directeur
    decision = session.scalars(
        select(Decision).where(Decision.demande_id == demande_id)
        .order_by(Decision.decide_le.desc()).limit(1)).first()
    if decision is None or decision.montant_accorde is None:
        raise HTTPException(status.HTTP_409_CONFLICT,
                            "Aucune décision d'accord trouvée pour ce dossier")

    produit = session.get(ProduitCredit, demande.produit_id)
    taux = float(produit.taux_annuel) / 100          # 24.00 (%) -> 0.24
    montant, duree = decision.montant_accorde, decision.duree_accordee
    jour, mode, reference = _controler_decaissement(donnees, decision)

    credit = Credit(
        demande_id=demande.id, client_id=demande.client_id,
        montant_accorde=montant, duree_mois=duree, taux_annuel=taux,
        mensualite=mensualite_constante(montant, duree, taux),
        date_decaissement=jour, decaisse_par=utilisateur.id,
        mode_decaissement=mode, reference_decaissement=reference)
    session.add(credit)
    session.flush()          # attribue credit.id sans valider la transaction

    for ligne in generer_calendrier(montant, duree, taux, jour):
        session.add(Echeance(credit_id=credit.id, **ligne))

    changer_statut(demande, StatutDossier.DECAISSE)
    changer_statut(demande, StatutDossier.EN_REMBOURSEMENT)
    session.add(Journal(utilisateur_id=utilisateur.id, action="decaissement",
                        entite="credit", entite_id=credit.id,
                        details={"demande_id": demande.id, "montant": montant,
                                 "duree_mois": duree, "date": jour.isoformat(),
                                 "mode": mode, "reference": reference}))
    session.commit()
    session.refresh(credit)
    return credit


@router.get("/demandes/{demande_id}/credit", response_model=CreditOut)
def credit_du_dossier(demande_id: int, session: Session = Depends(get_session),
                      utilisateur: Utilisateur = Depends(exiger_roles(*LECTURE))):
    charger_demande(session, demande_id, utilisateur)
    credit = session.scalars(select(Credit).where(Credit.demande_id == demande_id)).first()
    if credit is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ce dossier n'a pas de crédit décaissé")
    return credit


@router.get("/credits/{credit_id}/echeances", response_model=list[EcheanceOut])
def echeances_du_credit(credit_id: int, session: Session = Depends(get_session),
                        utilisateur: Utilisateur = Depends(exiger_roles(*LECTURE))):
    if not credit_accessible(session, credit_id, utilisateur):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Crédit introuvable")
    return session.scalars(select(Echeance).where(Echeance.credit_id == credit_id)
                           .order_by(Echeance.numero)).all()
def _credit_brut(session: Session, credit_id: int) -> Credit:
    credit = session.get(Credit, credit_id)
    if credit is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Crédit introuvable")
    return credit


def _situation(session: Session, credit: Credit) -> dict:
    echeances = session.scalars(select(Echeance).where(Echeance.credit_id == credit.id)).all()
    total_paye = session.scalar(
        select(func.coalesce(func.sum(Paiement.montant), 0))
        .where(Paiement.credit_id == credit.id))
    return situation_credit(echeances, int(total_paye), date.today())


@router.post("/credits/{credit_id}/paiements", response_model=PaiementOut,
             status_code=status.HTTP_201_CREATED)
def enregistrer_paiement(credit_id: int, donnees: PaiementIn,
                         session: Session = Depends(get_session),
                         utilisateur: Utilisateur = Depends(
                             exiger_roles(Role.AGENT_CREDIT))):
    credit = _credit_ou_404(session, credit_id, utilisateur)
    demande = session.get(DemandeCredit, credit.demande_id)
    if demande.statut not in (StatutDossier.EN_REMBOURSEMENT, StatutDossier.CONTENTIEUX):
        raise HTTPException(status.HTTP_409_CONFLICT,
                            "Ce crédit n'accepte plus de paiement")

    jour = donnees.date_paiement or date.today()
    if jour > date.today():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            "La date de paiement ne peut pas être dans le futur")
    if jour < credit.date_decaissement:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            "La date de paiement précède le décaissement")

    situation = _situation(session, credit)
    if donnees.montant > situation["reste_a_payer"]:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"Le montant dépasse le reste à payer ({situation['reste_a_payer']})")

    paiement = Paiement(credit_id=credit.id, montant=donnees.montant,
                        date_paiement=jour, mode=donnees.mode,
                        enregistre_par=utilisateur.id)
    session.add(paiement)
    session.flush()

    # Si ce paiement solde le crédit, le dossier passe à "solde"
    if donnees.montant == situation["reste_a_payer"]:
        changer_statut(demande, StatutDossier.SOLDE)

    session.add(Journal(utilisateur_id=utilisateur.id, action="paiement",
                        entite="credit", entite_id=credit.id,
                        details={"montant": donnees.montant, "mode": donnees.mode}))
    session.commit()
    session.refresh(paiement)
    return paiement


@router.get("/credits/{credit_id}/paiements", response_model=list[PaiementOut])
def historique_paiements(credit_id: int, session: Session = Depends(get_session),
                         utilisateur: Utilisateur = Depends(exiger_roles(*LECTURE))):
    _credit_ou_404(session, credit_id, utilisateur)
    return session.scalars(select(Paiement).where(Paiement.credit_id == credit_id)
                           .order_by(Paiement.date_paiement, Paiement.id)).all()


@router.get("/credits/{credit_id}/situation", response_model=SituationOut)
def situation_du_credit(credit_id: int, session: Session = Depends(get_session),
                        utilisateur: Utilisateur = Depends(exiger_roles(*LECTURE))):
    return _situation(session, _credit_ou_404(session, credit_id, utilisateur))


def _credit_ou_404(session: Session, credit_id: int, utilisateur: Utilisateur) -> Credit:
    """Le crédit n'est renvoyé que si son client est dans le portefeuille de l'utilisateur."""
    if not credit_accessible(session, credit_id, utilisateur):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Crédit introuvable")
    return _credit_brut(session, credit_id)


# ---------- Décaissement : contrôles, aperçu, détail ----------
def _controler_decaissement(donnees, decision):
    """Règles : mode obligatoire, date ni future ni antérieure à la décision,
    référence obligatoire hors espèces."""
    if donnees is None or not donnees.mode_decaissement:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            "Précisez le mode de décaissement")
    jour = donnees.date_decaissement or date.today()
    if jour > date.today():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            "La date de décaissement ne peut pas être dans le futur")
    if decision.decide_le is not None and jour < decision.decide_le.date():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            "La date de décaissement précède la décision du directeur")
    reference = (donnees.reference or "").strip() or None
    if donnees.mode_decaissement != "especes" and not reference:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            "Indiquez la référence de la transaction (mobile money ou virement)")
    return jour, donnees.mode_decaissement, reference


@router.get("/demandes/{demande_id}/apercu-decaissement")
def apercu_decaissement(demande_id: int, date_decaissement: date | None = None,
                        session: Session = Depends(get_session),
                        utilisateur: Utilisateur = Depends(exiger_roles(Role.AGENT_CREDIT))):
    """Calcule le récapitulatif et le calendrier SANS rien enregistrer."""
    demande = charger_demande(session, demande_id, utilisateur=utilisateur)
    if demande.statut not in (StatutDossier.ACCORDE, StatutDossier.ACCORDE_MODIFIE):
        raise HTTPException(status.HTTP_409_CONFLICT, "Seul un dossier accordé peut être décaissé")
    decision = session.scalars(
        select(Decision).where(Decision.demande_id == demande_id)
        .order_by(Decision.decide_le.desc()).limit(1)).first()
    if decision is None or decision.montant_accorde is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Aucune décision d'accord trouvée")
    produit = session.get(ProduitCredit, demande.produit_id)
    taux = float(produit.taux_annuel) / 100
    montant, duree = decision.montant_accorde, decision.duree_accordee
    jour = date_decaissement or date.today()
    calendrier = generer_calendrier(montant, duree, taux, jour)
    total = sum(l["montant_du"] for l in calendrier)
    return {
        "client_id": demande.client_id, "montant": montant, "duree_mois": duree,
        "taux_annuel": taux, "mensualite": mensualite_constante(montant, duree, taux),
        "total_a_rembourser": total, "cout_credit": total - montant,
        "date_min": decision.decide_le.date().isoformat() if decision.decide_le else None,
        "date_max": date.today().isoformat(),
        "calendrier": calendrier,
    }


@router.get("/credits/{credit_id}/decaissement")
def detail_decaissement(credit_id: int, session: Session = Depends(get_session),
                        utilisateur: Utilisateur = Depends(exiger_roles(*LECTURE))):
    credit = _credit_ou_404(session, credit_id)
    charger_demande(session, credit.demande_id, utilisateur=utilisateur)      # applique la règle de portefeuille
    agent = session.get(Utilisateur, credit.decaisse_par)
    return {
        "credit_id": credit.id, "date_decaissement": credit.date_decaissement,
        "mode_decaissement": credit.mode_decaissement,
        "reference_decaissement": credit.reference_decaissement,
        "decaisse_par": agent.nom_complet if agent else None,
        "montant_accorde": credit.montant_accorde, "duree_mois": credit.duree_mois,
        "taux_annuel": float(credit.taux_annuel), "mensualite": credit.mensualite,
    }
