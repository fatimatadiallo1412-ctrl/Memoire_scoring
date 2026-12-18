import os
from datetime import datetime, timedelta, timezone
import jwt
from dotenv import load_dotenv
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

_hasher = PasswordHasher()


def hasher_mot_de_passe(mot_de_passe: str) -> str:
    return _hasher.hash(mot_de_passe)


def verifier_mot_de_passe(mot_de_passe: str, empreinte: str) -> bool:
    try:
        return _hasher.verify(empreinte, mot_de_passe)
    except VerifyMismatchError:
        return False

load_dotenv()

CLE_SECRETE = os.environ["SECRET_KEY"]
ALGORITHME = "HS256"
LONGUEUR_MIN_CLE = 32  # octets : minimum recommandé pour HS256 (RFC 7518, § 3.2)

if len(CLE_SECRETE.encode()) < LONGUEUR_MIN_CLE:
    raise RuntimeError(
        f"SECRET_KEY trop courte ({len(CLE_SECRETE.encode())} octets, minimum {LONGUEUR_MIN_CLE}). "
        "Générez-en une avec : python -c \"import secrets; print(secrets.token_urlsafe(48))\"")
DUREE_JETON_MINUTES = 480


def creer_jeton(utilisateur_id: int, role: str, session_id: int | None = None,
                expiration: datetime | None = None) -> str:
    """Le jeton porte l'identifiant de la session de connexion (« sid ») : fermer la session l'invalide."""
    expiration = expiration or datetime.now(timezone.utc) + timedelta(minutes=DUREE_JETON_MINUTES)
    charge = {"sub": str(utilisateur_id), "role": role, "exp": expiration}
    if session_id is not None:
        charge["sid"] = session_id
    return jwt.encode(charge, CLE_SECRETE, algorithm=ALGORITHME)


def decoder_jeton(jeton: str) -> dict:
    return jwt.decode(jeton, CLE_SECRETE, algorithms=[ALGORITHME])    