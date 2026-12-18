"""Tableau de veille de l'administrateur : compteurs « à traiter » et activité récente (lue dans le journal).

L'activité ne montre que les événements qui concernent l'administrateur : comptes, accès, arrivée de
nouveaux clients et réglages. Les dossiers de crédit (scores, décisions, paiements) n'y figurent pas :
ils relèvent du gestionnaire et du directeur.
"""
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_session
from app.deps import exiger_roles
from app.models import (Client, DemandeReinitialisation, Journal, MessageContact, SessionConnexion,
                        Utilisateur)
from app.models.enums import Role

router = APIRouter(prefix="/administration", tags=["administration"])
ADMIN = exiger_roles(Role.ADMINISTRATEUR)

# Action du journal -> (catégorie, libellé). Seules ces actions sont visibles par l'administrateur.
ACTIONS = {
    "client_cree": ("clients", "Nouveau client enregistré"),
    "compte_client_cree": ("clients", "Espace client ouvert"),
    "client_affecte": ("clients", "Client confié à un autre gestionnaire"),
    "portefeuilles_repartis": ("clients", "Portefeuilles répartis entre gestionnaires"),
    "compte_cree": ("comptes", "Compte du personnel créé"),
    "compte_active": ("comptes", "Compte réactivé"),
    "compte_desactive": ("comptes", "Compte désactivé"),
    "administrateur_remplace": ("comptes", "Administrateur remplacé"),
    "mot_de_passe_reinitialise": ("acces", "Mot de passe réinitialisé"),
    "reinitialisation_rejetee": ("acces", "Demande de réinitialisation rejetée"),
    "mot_de_passe_change": ("acces", "Mot de passe personnel choisi"),
    "connexion_echouee": ("acces", "Tentative de connexion échouée"),
    "compte_verrouille": ("acces", "Compte verrouillé après 5 échecs"),
    "parametre_modifie": ("reglages", "Paramètre modifié"),
    "metier_cree": ("reglages", "Métier ajouté"),
    "metier_classe": ("reglages", "Métier classé"),
    "suivi_modele_produit": ("reglages", "Rapport de santé du modèle produit"),
}
Categorie = Literal["toutes", "clients", "comptes", "acces", "reglages"]


class CompteursOut(BaseModel):
    messages_non_traites: int
    reinitialisations_en_attente: int
    nouveaux_clients_7j: int
    espaces_clients_ouverts_7j: int


class EvenementOut(BaseModel):
    id: int
    horodatage: datetime
    action: str
    categorie: str
    libelle: str
    auteur: str | None          # None : action d'un script lancé sur le serveur
    auteur_role: Role | None
    cible: str | None


def _nombre_recent(session: Session, action: str, depuis: datetime) -> int:
    return session.scalar(select(func.count()).select_from(Journal)
                          .where(Journal.action == action, Journal.horodatage >= depuis)) or 0


@router.get("/compteurs", response_model=CompteursOut)
def compteurs(session: Session = Depends(get_session), _: Utilisateur = Depends(ADMIN)):
    depuis = datetime.now(timezone.utc) - timedelta(days=7)
    return CompteursOut(
        messages_non_traites=session.scalar(
            select(func.count()).select_from(MessageContact).where(MessageContact.traite.is_(False))) or 0,
        reinitialisations_en_attente=session.scalar(
            select(func.count()).select_from(DemandeReinitialisation)
            .where(DemandeReinitialisation.statut == "en_attente")) or 0,
        nouveaux_clients_7j=_nombre_recent(session, "client_cree", depuis),
        espaces_clients_ouverts_7j=_nombre_recent(session, "compte_client_cree", depuis),
    )


@router.get("/activite", response_model=list[EvenementOut])
def activite(
        categorie: Categorie = "toutes",
        limite: int = Query(100, ge=1, le=300),
        session: Session = Depends(get_session),
        _: Utilisateur = Depends(ADMIN)):
    actions = [a for a, (c, _l) in ACTIONS.items() if categorie in ("toutes", c)]
    lignes = session.scalars(select(Journal).where(Journal.action.in_(actions))
                             .order_by(Journal.id.desc()).limit(limite)).all()

    # Noms des auteurs et des cibles, chargés en deux requêtes.
    ids_utilisateurs = {j.utilisateur_id for j in lignes if j.utilisateur_id}
    ids_utilisateurs |= {j.entite_id for j in lignes if j.entite == "utilisateur" and j.entite_id}
    ids_clients = {j.entite_id for j in lignes if j.entite == "client" and j.entite_id}
    utilisateurs = {u.id: u for u in session.scalars(
        select(Utilisateur).where(Utilisateur.id.in_(ids_utilisateurs)))} if ids_utilisateurs else {}
    clients = {c.id: f"{c.prenom} {c.nom}" for c in session.scalars(
        select(Client).where(Client.id.in_(ids_clients)))} if ids_clients else {}

    resultat = []
    for j in lignes:
        cat, libelle = ACTIONS[j.action]
        auteur = utilisateurs.get(j.utilisateur_id)
        cible = None
        if j.entite == "utilisateur" and j.entite_id:
            u = utilisateurs.get(j.entite_id)
            cible = u.nom_complet if u else None
        elif j.entite == "client" and j.entite_id:
            cible = clients.get(j.entite_id)
        elif j.action == "parametre_modifie" and j.details:
            cible = j.details.get("cle")
        elif j.action in ("metier_cree", "metier_classe") and j.details:
            cible = j.details.get("code")
        if j.action == "mot_de_passe_change" or j.action == "administrateur_remplace":
            cible = None                 # l'auteur et la cible sont la même personne
        resultat.append(EvenementOut(
            id=j.id, horodatage=j.horodatage, action=j.action, categorie=cat, libelle=libelle,
            auteur=auteur.nom_complet if auteur else None, auteur_role=auteur.role if auteur else None,
            cible=cible))
    return resultat


# ---- Traçabilité des connexions -----------------------------------------------------------------
# Sans activité depuis ce délai, une session encore ouverte est montrée comme « inactive »
# (onglet fermé sans se déconnecter, par exemple).
DELAI_INACTIVITE = timedelta(minutes=15)
StatutSession = Literal["en_ligne", "inactive", "deconnectee", "expiree"]


class SessionOut(BaseModel):
    id: int
    utilisateur_id: int
    utilisateur: str
    email: str
    role: Role
    connexion: datetime
    deconnexion: datetime | None      # heure de déconnexion volontaire, ou d'expiration du jeton
    derniere_activite: datetime
    statut: StatutSession
    duree_minutes: int
    adresse_ip: str | None
    navigateur: str | None


def _statut(s: SessionConnexion, maintenant: datetime) -> tuple[StatutSession, datetime | None]:
    if s.fin is not None:
        return "deconnectee", s.fin
    if s.expire_le <= maintenant:
        return "expiree", s.expire_le
    if maintenant - s.derniere_activite > DELAI_INACTIVITE:
        return "inactive", None
    return "en_ligne", None


@router.get("/connexions", response_model=list[SessionOut])
def connexions(
        role: Role | None = None,
        utilisateur_id: int | None = None,
        jours: int = Query(30, ge=1, le=365),
        limite: int = Query(300, ge=1, le=1000),
        session: Session = Depends(get_session),
        _: Utilisateur = Depends(ADMIN)):
    """Qui s'est connecté, à quelle heure, et quand il s'est déconnecté (ou quand sa session a expiré)."""
    maintenant = datetime.now(timezone.utc)
    requete = (select(SessionConnexion, Utilisateur)
               .join(Utilisateur, Utilisateur.id == SessionConnexion.utilisateur_id)
               .where(SessionConnexion.debut >= maintenant - timedelta(days=jours)))
    if role is not None:
        requete = requete.where(Utilisateur.role == role)
    if utilisateur_id is not None:
        requete = requete.where(Utilisateur.id == utilisateur_id)
    lignes = session.execute(requete.order_by(SessionConnexion.debut.desc()).limit(limite)).all()

    resultat = []
    for s, u in lignes:
        statut, fin = _statut(s, maintenant)
        # Durée réelle : jusqu'à la déconnexion, jusqu'à maintenant si la personne est en ligne,
        # sinon jusqu'à la dernière action (et non jusqu'à l'expiration du jeton).
        borne = {"deconnectee": s.fin, "en_ligne": maintenant}.get(statut, s.derniere_activite)
        resultat.append(SessionOut(
            id=s.id, utilisateur_id=u.id, utilisateur=u.nom_complet, email=u.email, role=u.role,
            connexion=s.debut, deconnexion=fin, derniere_activite=s.derniere_activite, statut=statut,
            duree_minutes=max(0, int((borne - s.debut).total_seconds() // 60)),
            adresse_ip=s.adresse_ip, navigateur=s.navigateur))
    return resultat
