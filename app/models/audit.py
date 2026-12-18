from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Journal(Base):
    """Trace des actions. Table en AJOUT SEUL (un déclencheur interdit UPDATE et DELETE)."""
    __tablename__ = "journal"
    __table_args__ = ({"schema": "audit"},)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    utilisateur_id: Mapped[int | None] = mapped_column(ForeignKey("ops.utilisateur.id"))
    action: Mapped[str] = mapped_column(String(50))
    entite: Mapped[str] = mapped_column(String(50))
    entite_id: Mapped[int | None] = mapped_column()
    details: Mapped[dict | None] = mapped_column(JSONB)
    horodatage: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

class SessionConnexion(Base):
    """Une session du personnel ou d'un client : de la connexion à la déconnexion (ou à l'expiration du jeton).

    Le jeton porte l'identifiant de sa session : une session fermée rend le jeton inutilisable.
    """
    __tablename__ = "session_connexion"
    __table_args__ = (
        Index("ix_session_connexion_debut", "debut"),
        Index("ix_session_connexion_utilisateur", "utilisateur_id", "debut"),
        {"schema": "audit"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    utilisateur_id: Mapped[int] = mapped_column(ForeignKey("ops.utilisateur.id"))
    debut: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expire_le: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    derniere_activite: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    fin: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))   # déconnexion volontaire
    adresse_ip: Mapped[str | None] = mapped_column(String(45))
    navigateur: Mapped[str | None] = mapped_column(String(255))
