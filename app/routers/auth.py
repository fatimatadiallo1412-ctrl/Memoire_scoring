import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm, OAuth2PasswordBearer
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_session
from app.deps import session_du_jeton, utilisateur_courant
from app.models import Journal, SessionConnexion, Utilisateur
from app.schemas import Jeton, UtilisateurOut
from app.security import DUREE_JETON_MINUTES, creer_jeton, decoder_jeton, verifier_mot_de_passe

router = APIRouter(prefix="/auth", tags=["authentification"])

MAX_ECHECS = 5
DUREE_VERROUILLAGE = timedelta(minutes=15)
MESSAGE_VERROUILLE = ("Trop de tentatives échouées. Réessayez dans 15 minutes "
                      "ou demandez la réinitialisation de votre mot de passe.")

# Comptes inexistants : même comportement que les vrais comptes (pour ne pas révéler lesquels existent).
# Compteur en mémoire, remis à zéro au redémarrage du serveur.
_INCONNUS: dict[str, deque] = defaultdict(deque)


def _inconnu_bloque(cle: str) -> bool:
    maintenant = time.monotonic()
    file = _INCONNUS[cle]
    while file and maintenant - file[0] > DUREE_VERROUILLAGE.total_seconds():
        file.popleft()
    return len(file) >= MAX_ECHECS


def _adresse_ip(requete: Request) -> str | None:
    transmise = requete.headers.get("x-forwarded-for")
    if transmise:
        return transmise.split(",")[0].strip()[:45]
    return requete.client.host[:45] if requete.client else None


@router.post("/login", response_model=Jeton)
def connexion(requete: Request,
              formulaire: OAuth2PasswordRequestForm = Depends(),
              session: Session = Depends(get_session)):
    cle = formulaire.username.strip().lower()
    maintenant = datetime.now(timezone.utc)
    utilisateur = session.scalar(select(Utilisateur).where(func.lower(Utilisateur.email) == cle))

    if utilisateur is not None:
        if utilisateur.verrouille_jusqua and utilisateur.verrouille_jusqua > maintenant:
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, MESSAGE_VERROUILLE)
    elif _inconnu_bloque(cle):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, MESSAGE_VERROUILLE)

    valide = (utilisateur is not None and utilisateur.actif
              and verifier_mot_de_passe(formulaire.password, utilisateur.mot_de_passe_hash))
    if not valide:
        if utilisateur is not None:
            utilisateur.echecs_connexion += 1
            verrouille = utilisateur.echecs_connexion >= MAX_ECHECS
            if verrouille:
                utilisateur.verrouille_jusqua = maintenant + DUREE_VERROUILLAGE
                utilisateur.echecs_connexion = 0
            session.add(Journal(utilisateur_id=None, entite="utilisateur", entite_id=utilisateur.id,
                                action="compte_verrouille" if verrouille else "connexion_echouee",
                                details={"adresse_ip": _adresse_ip(requete)}))
            session.commit()
        else:
            _INCONNUS[cle].append(time.monotonic())
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Identifiants incorrects")

    utilisateur.echecs_connexion = 0
    utilisateur.verrouille_jusqua = None
    utilisateur.derniere_connexion = maintenant
    expiration = maintenant + timedelta(minutes=DUREE_JETON_MINUTES)
    trace = SessionConnexion(utilisateur_id=utilisateur.id, debut=maintenant, expire_le=expiration,
                             derniere_activite=maintenant, adresse_ip=_adresse_ip(requete),
                             navigateur=(requete.headers.get("user-agent") or "")[:255] or None)
    session.add(trace)
    session.commit()
    return Jeton(access_token=creer_jeton(utilisateur.id, utilisateur.role.value, trace.id, expiration))


@router.post("/logout", status_code=204, response_class=Response)
def deconnexion(jeton: str = Depends(OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)),
                session: Session = Depends(get_session)):
    """Ferme la session du jeton. Toujours 204 : un jeton déjà expiré ou invalide n'a plus rien à fermer."""
    if not jeton:
        return Response(status_code=204)
    try:
        trace = session_du_jeton(decoder_jeton(jeton), session)
    except (jwt.PyJWTError, ValueError, TypeError):
        return Response(status_code=204)
    if trace is not None and trace.fin is None:
        trace.fin = datetime.now(timezone.utc)
        session.commit()
    return Response(status_code=204)


@router.get("/me", response_model=UtilisateurOut)
def moi(utilisateur: Utilisateur = Depends(utilisateur_courant)):
    return utilisateur
