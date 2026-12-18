from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import SessionConnexion, Utilisateur
from app.models.enums import Role
from app.security import decoder_jeton

schema_oauth = OAuth2PasswordBearer(tokenUrl="/auth/login")
# La dernière activité d'une session n'est réécrite qu'une fois par minute au plus.
PAS_ACTIVITE = timedelta(minutes=1)


def session_du_jeton(charge: dict, session: Session) -> SessionConnexion | None:
    sid = charge.get("sid")
    return session.get(SessionConnexion, int(sid)) if sid is not None else None


def utilisateur_courant(
    requete: Request,
    jeton: str = Depends(schema_oauth),
    session: Session = Depends(get_session),
) -> Utilisateur:
    erreur = HTTPException(status.HTTP_401_UNAUTHORIZED, "Jeton invalide ou expiré",
                           headers={"WWW-Authenticate": "Bearer"})
    try:
        charge = decoder_jeton(jeton)
        utilisateur_id = int(charge["sub"])
        connexion = session_du_jeton(charge, session)
    except (jwt.PyJWTError, KeyError, ValueError, TypeError):
        raise erreur
    utilisateur = session.get(Utilisateur, utilisateur_id)
    if utilisateur is None or not utilisateur.actif:
        raise erreur
    if connexion is not None:
        if connexion.utilisateur_id != utilisateur.id or connexion.fin is not None:
            raise erreur                 # session fermée par une déconnexion
        maintenant = datetime.now(timezone.utc)
        if maintenant - connexion.derniere_activite >= PAS_ACTIVITE:
            connexion.derniere_activite = maintenant
            session.commit()
    if utilisateur.doit_changer_mdp and requete.url.path not in ("/auth/me", "/auth/mot-de-passe"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Vous devez d'abord changer votre mot de passe.")
    return utilisateur


def exiger_roles(*roles: Role):
    """Fabrique une dépendance qui n'accepte que les rôles indiqués."""
    def verification(utilisateur: Utilisateur = Depends(utilisateur_courant)) -> Utilisateur:
        if utilisateur.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Accès refusé pour ce rôle")
        return utilisateur
    return verification