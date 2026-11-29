from datetime import date, datetime

from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy import (BigInteger, Boolean, CheckConstraint, Date, DateTime,
                        Enum as SAEnum, ForeignKey, Index, Integer, Numeric,
                        String, Text,UniqueConstraint, func)
from sqlalchemy.orm import Mapped, mapped_column

from app.models import enums as E
from app.models.base import Base


SCHEMA = "ops"


def enum_col(enum_cls, name, **kw):
    """Colonne à valeurs fermées : stockée en texte, avec une contrainte CHECK en base."""
    return mapped_column(
        SAEnum(enum_cls, name=name, native_enum=False, length=32,
               create_constraint=True, validate_strings=True,
               values_callable=lambda e: [m.value for m in e]),
        **kw)


class Agence(Base):
    __tablename__ = "agence"
    __table_args__ = ({"schema": SCHEMA},)

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    nom: Mapped[str] = mapped_column(String(100))
    zone: Mapped[str] = mapped_column(String(100))
    actif: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")


class ProduitCredit(Base):
    __tablename__ = "produit_credit"
    __table_args__ = (
        CheckConstraint("montant_min <= montant_max", name="plage_montant"),
        CheckConstraint("duree_min_mois <= duree_max_mois", name="plage_duree"),
        {"schema": SCHEMA},
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    libelle: Mapped[str] = mapped_column(String(100))
    montant_min: Mapped[int] = mapped_column(BigInteger)
    montant_max: Mapped[int] = mapped_column(BigInteger)
    duree_min_mois: Mapped[int] = mapped_column(Integer)
    duree_max_mois: Mapped[int] = mapped_column(Integer)
    taux_annuel: Mapped[float] = mapped_column(Numeric(5, 2))
    actif: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")


class Client(Base):
    __tablename__ = "client"
    __table_args__ = (
        Index("ix_client_nom_prenom", "nom", "prenom"),
        CheckConstraint("revenu_mensuel >= 0", name="revenu_positif"),
        CheckConstraint("nb_enfants >= 0", name="enfants_positif"),
        CheckConstraint("taille_menage >= 1", name="menage_minimum"),
        CheckConstraint("epargne_mensuelle >= 0", name="epargne_positive"),
        CheckConstraint("usage_mobile_money IN ('jamais', 'occasionnel', 'regulier')",
                        name="usage_mobile_money_connu"),
        {"schema": SCHEMA},
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    code_client: Mapped[str] = mapped_column(String(20), unique=True)

    # Identité
    nom: Mapped[str] = mapped_column(String(100))
    prenom: Mapped[str] = mapped_column(String(100))
    date_naissance: Mapped[date] = mapped_column(Date)
    sexe: Mapped[str | None] = mapped_column(String(1))   # identification et audit seulement, jamais donné au modèle
    telephone: Mapped[str | None] = mapped_column(String(20), index=True)
    adresse: Mapped[str | None] = mapped_column(String(200))
    agence_id: Mapped[int] = mapped_column(ForeignKey(f"{SCHEMA}.agence.id"))

    # Portefeuille : gestionnaire (agent de crédit) responsable de ce client
    gestionnaire_id: Mapped[int | None] = mapped_column(
        ForeignKey(f"{SCHEMA}.utilisateur.id", use_alter=True, name="fk_client_gestionnaire"),
        index=True)

    # Variables utilisées par le modèle
    type_revenu: Mapped[str] = mapped_column(String(30))
    profession: Mapped[str | None] = mapped_column(String(60))
    # Catégorie du modèle correspondant à la profession (tenue à jour par l'API ; vide = à classer)
    categorie_profession: Mapped[str | None] = mapped_column(String(40))
    situation_familiale: Mapped[str] = mapped_column(String(30))
    type_logement: Mapped[str] = mapped_column(String(30))
    anciennete_activite_mois: Mapped[int] = mapped_column(Integer, default=0)
    nb_enfants: Mapped[int] = mapped_column(Integer, default=0)
    taille_menage: Mapped[int] = mapped_column(Integer, default=1)
    possede_bien_immobilier: Mapped[bool] = mapped_column(Boolean, default=False)
    possede_vehicule: Mapped[bool] = mapped_column(Boolean, default=False)
    revenu_mensuel: Mapped[int] = mapped_column(BigInteger, default=0)   # en FCFA

    # Variables propres à la microfinance : collectées pour les futurs modèles appris sur les
    # données de l'institution. Le modèle v4 (Home Credit) ne les utilise pas. Vide = non renseigné.
    epargne_mensuelle: Mapped[int | None] = mapped_column(BigInteger)          # en FCFA
    membre_groupement: Mapped[bool | None] = mapped_column(Boolean)            # tontine, GIE, groupement
    usage_mobile_money: Mapped[str | None] = mapped_column(String(20))         # jamais / occasionnel / regulier
    activite_saisonniere: Mapped[bool | None] = mapped_column(Boolean)

    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    maj_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(),
                                             onupdate=func.now())


class Utilisateur(Base):
    __tablename__ = "utilisateur"
    __table_args__ = ({"schema": SCHEMA},)

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    nom_complet: Mapped[str] = mapped_column(String(150))
    mot_de_passe_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[E.Role] = enum_col(E.Role, "role")
    agence_id: Mapped[int | None] = mapped_column(ForeignKey(f"{SCHEMA}.agence.id"))
    client_id: Mapped[int | None] = mapped_column(ForeignKey(f"{SCHEMA}.client.id"), unique=True)
    actif: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    derniere_connexion: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    doit_changer_mdp: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    echecs_connexion: Mapped[int] = mapped_column(default=0, server_default="0")
    verrouille_jusqua: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DemandeCredit(Base):
    """Le dossier : il suit tout le cycle de vie, de la saisie au solde, par son statut."""
    __tablename__ = "demande_credit"
    __table_args__ = (
        CheckConstraint("montant_demande > 0", name="montant_positif"),
        CheckConstraint("duree_mois > 0", name="duree_positive"),
        CheckConstraint("garantie IN ('aucune', 'caution_solidaire', 'garant', 'epargne_nantie')",
                        name="garantie_connue"),
        Index("ix_demande_credit_statut", "statut"),
        {"schema": SCHEMA},
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    numero: Mapped[str] = mapped_column(String(30), unique=True)
    client_id: Mapped[int] = mapped_column(ForeignKey(f"{SCHEMA}.client.id"), index=True)
    produit_id: Mapped[int] = mapped_column(ForeignKey(f"{SCHEMA}.produit_credit.id"))
    instructeur_id: Mapped[int] = mapped_column(ForeignKey(f"{SCHEMA}.utilisateur.id"))
    montant_demande: Mapped[int] = mapped_column(BigInteger)
    duree_mois: Mapped[int] = mapped_column(Integer)
    objet: Mapped[str | None] = mapped_column(String(200))
    # Garantie proposée (non utilisée par le modèle v4) : aucune / caution_solidaire / garant / epargne_nantie
    garantie: Mapped[str | None] = mapped_column(String(30))
    statut: Mapped[E.StatutDossier] = enum_col(
        E.StatutDossier, "statut_dossier", default=E.StatutDossier.BROUILLON)
    date_demande: Mapped[date] = mapped_column(Date)
    avis_instruction: Mapped[str | None] = mapped_column(Text)
    avis_instruction_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Formulaire d'instruction et éléments calculés à son enregistrement (app/instruction.py)
    instruction: Mapped[dict | None] = mapped_column(JSONB)
    # Dernière modification des données utiles au scoring : si elle est postérieure
    # au score, le score est invalidé (règle de gestion du cahier des charges).
    donnees_modifiees_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now())
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    maj_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
class Decision(Base):
    """Décision humaine. Table en AJOUT SEUL : une décision n'est jamais modifiée."""
    __tablename__ = "decision"
    __table_args__ = (
        CheckConstraint(
            "decision NOT IN ('accorder', 'accorder_modifie') OR "
            "(montant_accorde IS NOT NULL AND duree_accordee IS NOT NULL)",
            name="montant_si_accord"),
        CheckConstraint(
            "concordance IS DISTINCT FROM FALSE OR "
            "(commentaire IS NOT NULL AND length(trim(commentaire)) > 0)",
            name="motif_si_divergence"),
        CheckConstraint(
            "decision <> 'refuser' OR recommandation_modele IS NULL OR recommandation_modele = 'refus' "
            "OR (motif_client IS NOT NULL AND length(trim(motif_client)) > 0)",
            name="motif_client_si_refus_contre_modele"),
        {"schema": SCHEMA},
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    demande_id: Mapped[int] = mapped_column(ForeignKey(f"{SCHEMA}.demande_credit.id"), index=True)
    score_id: Mapped[int | None] = mapped_column(ForeignKey("ml.score.id"))
    decideur_id: Mapped[int] = mapped_column(ForeignKey(f"{SCHEMA}.utilisateur.id"))
    decision: Mapped[E.TypeDecision] = enum_col(E.TypeDecision, "type_decision")
    montant_accorde: Mapped[int | None] = mapped_column(BigInteger)
    duree_accordee: Mapped[int | None] = mapped_column(Integer)
    commentaire: Mapped[str | None] = mapped_column(Text)            # interne, jamais montré au client
    # Motif rédigé pour le client (obligatoire pour un refus contre l'avis du modèle)
    motif_client: Mapped[str | None] = mapped_column(Text)
    # Recommandation du modèle au moment de la décision, conservée À PART de la décision
    recommandation_modele: Mapped[str | None] = mapped_column(String(30))
    concordance: Mapped[bool | None] = mapped_column(Boolean)
    decide_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
class Parametre(Base):
    """Paramètres de politique de crédit, modifiables par le directeur."""
    __tablename__ = "parametre"
    __table_args__ = ({"schema": SCHEMA},)

    cle: Mapped[str] = mapped_column(String(40), primary_key=True)
    valeur: Mapped[float] = mapped_column(Numeric(12, 4))
    description: Mapped[str] = mapped_column(String(200))
    modifie_par: Mapped[int | None] = mapped_column(ForeignKey(f"{SCHEMA}.utilisateur.id"))
    modifie_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
class Credit(Base):
    __tablename__ = "credit"
    __table_args__ = (
        CheckConstraint("montant_accorde > 0", name="ck_credit_montant"),
        CheckConstraint("duree_mois > 0", name="ck_credit_duree"),
        {"schema": "ops"},
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    demande_id: Mapped[int] = mapped_column(
        ForeignKey("ops.demande_credit.id"), unique=True
    )
    client_id: Mapped[int] = mapped_column(ForeignKey("ops.client.id"))
    montant_accorde: Mapped[int] = mapped_column(BigInteger)
    duree_mois: Mapped[int]
    taux_annuel: Mapped[float] = mapped_column(Numeric(6, 4))
    mensualite: Mapped[int] = mapped_column(BigInteger)
    date_decaissement: Mapped[date] = mapped_column(Date)
    decaisse_par: Mapped[int] = mapped_column(ForeignKey("ops.utilisateur.id"))
    mode_decaissement: Mapped[str | None] = mapped_column(String(20))
    reference_decaissement: Mapped[str | None] = mapped_column(String(60))
    cree_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Echeance(Base):
    __tablename__ = "echeance"
    __table_args__ = (
        UniqueConstraint("credit_id", "numero", name="uq_echeance_credit_numero"),
        {"schema": "ops"},
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    credit_id: Mapped[int] = mapped_column(ForeignKey("ops.credit.id"))
    numero: Mapped[int]
    date_echeance: Mapped[date] = mapped_column(Date)
    montant_du: Mapped[int] = mapped_column(BigInteger)
    capital: Mapped[int] = mapped_column(BigInteger)
    interet: Mapped[int] = mapped_column(BigInteger)    
class Paiement(Base):
    """Paiement reçu sur un crédit. Table en AJOUT SEUL."""
    __tablename__ = "paiement"
    __table_args__ = (
        CheckConstraint("montant > 0", name="ck_paiement_montant"),
        CheckConstraint("mode IN ('especes', 'mobile_money', 'virement')",
                        name="ck_paiement_mode"),
        {"schema": "ops"},
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    credit_id: Mapped[int] = mapped_column(ForeignKey("ops.credit.id"), index=True)
    montant: Mapped[int] = mapped_column(BigInteger)
    date_paiement: Mapped[date] = mapped_column(Date)
    mode: Mapped[str] = mapped_column(String(20), default="especes")
    enregistre_par: Mapped[int] = mapped_column(ForeignKey("ops.utilisateur.id"))
    cree_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now())


class Rappel(Base):
    """Rappel de remboursement affiché dans l'espace client : un seul par (échéance, type)."""
    __tablename__ = "rappel"
    __table_args__ = (
        UniqueConstraint("echeance_id", "type_rappel", name="uq_rappel_echeance_type"),
        {"schema": "ops"},
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("ops.client.id"), index=True)
    credit_id: Mapped[int] = mapped_column(ForeignKey("ops.credit.id"))
    echeance_id: Mapped[int] = mapped_column(ForeignKey("ops.echeance.id"))
    type_rappel: Mapped[str] = mapped_column(String(20))
    canal: Mapped[str] = mapped_column(String(20), default="espace_client",
                                       server_default="espace_client")
    jour: Mapped[date] = mapped_column(Date)            # le jour pour lequel il a été généré
    message: Mapped[str] = mapped_column(Text)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    lu_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
