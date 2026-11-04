from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database import get_db
from app.models import UserDB
from app.services.closing import build_calendar, build_period_check

router = APIRouter(
    prefix="/closing",
    tags=["Closing"],
)


@router.get("/check")
def period_check(
    start: date,
    end: date,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    if start > end:
        raise HTTPException(status_code=400, detail="Startdatum måste vara före slutdatum.")

    return build_period_check(db, current_user.id, start, end)


@router.get("/calendar")
def calendar(current_user: UserDB = Depends(get_current_user)):
    return build_calendar(date.today())
