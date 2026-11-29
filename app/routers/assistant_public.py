"""Route publique (sans connexion) de l'assistant du site."""
import time
from collections import defaultdict, deque

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.assistant.public import comprendre_public, repondre_public
from app.db import get_session

router = APIRouter(tags=["assistant public"])

# Limite simple, en mémoire, comme pour le formulaire de contact.
FENETRE_SECONDES = 600
MAX_QUESTIONS = 40
_QUESTIONS: dict[str, deque] = defaultdict(deque)


def _verifier_limite(adresse: str) -> None:
    maintenant = time.monotonic()
    file = _QUESTIONS[adresse]
    while file and maintenant - file[0] > FENETRE_SECONDES:
        file.popleft()
    if len(file) >= MAX_QUESTIONS:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            "Trop de questions. Réessayez dans quelques minutes.")
    file.append(maintenant)


class QuestionPubliqueIn(BaseModel):
    message: str = Field(min_length=1, max_length=300)


class ReponsePubliqueOut(BaseModel):
    intention: str
    reponse: str


@router.post("/assistant/public", response_model=ReponsePubliqueOut)
def poser_question_publique(donnees: QuestionPubliqueIn, requete: Request,
                            session: Session = Depends(get_session)):
    """Rien n'est enregistré : ni la question, ni l'adresse du visiteur."""
    _verifier_limite(requete.client.host if requete.client else "inconnu")
    intention, _ = comprendre_public(donnees.message)
    return ReponsePubliqueOut(intention=intention, reponse=repondre_public(intention, session))
