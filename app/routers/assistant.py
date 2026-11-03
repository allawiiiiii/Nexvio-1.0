from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database import get_db
from app.models import UserDB
from app.schemas import (
    AssistantActionRequest,
    AssistantActionResponse,
    AssistantChatRequest,
    AssistantChatResponse,
)
from app.services.anomalies import find_anomalies
from app.services.assistant import ACTION_NAMES, chat, execute_action
from app.services.bookkeeping import BookkeepingError
from app.services.limits import ASSISTANT_QUESTIONS
from app.services.usage import AiLimitReached

router = APIRouter(
    prefix="/assistant",
    tags=["Assistant"],
)


@router.post("/chat", response_model=AssistantChatResponse)
def assistant_chat(
    request: AssistantChatRequest,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    if ASSISTANT_QUESTIONS.is_blocked(str(current_user.id)):
        raise HTTPException(
            status_code=429,
            detail="Du har ställt många frågor det senaste dygnet. Försök igen senare.",
        )

    ASSISTANT_QUESTIONS.add(str(current_user.id))

    if not request.messages or request.messages[-1].role != "user":
        raise HTTPException(status_code=400, detail="Sista meddelandet måste vara en fråga.")

    try:
        return chat(
            db,
            current_user,
            [message.model_dump() for message in request.messages],
        )
    except AiLimitReached as error:
        raise HTTPException(status_code=429, detail=str(error))
    except Exception as error:
        print("Assistant chat failed:", error)
        raise HTTPException(
            status_code=502,
            detail="Assistenten kunde inte svara just nu. Försök igen om en stund.",
        )


# --------- CONFIRMED ACTIONS ---------
@router.post("/actions", response_model=AssistantActionResponse)
def assistant_action(
    request: AssistantActionRequest,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    if request.tool not in ACTION_NAMES:
        raise HTTPException(status_code=400, detail="Okänd åtgärd.")

    try:
        message = execute_action(db, current_user, request.tool, request.arguments)
    except BookkeepingError as error:
        raise HTTPException(status_code=400, detail=str(error))

    return AssistantActionResponse(message=message)


@router.get("/anomalies")
def read_anomalies(
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    return find_anomalies(db, current_user.id)
