from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database import get_db
from app.models import UserDB
from app.services.reports import build_balance_sheet, build_income_statement

router = APIRouter(
    prefix="/reports",
    tags=["Reports"],
)


@router.get("/income-statement")
def income_statement(
    start: date,
    end: date,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    if start > end:
        raise HTTPException(status_code=400, detail="Startdatum måste vara före slutdatum.")

    return build_income_statement(db, current_user.id, start, end)


@router.get("/balance-sheet")
def balance_sheet(
    as_of: date,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    return build_balance_sheet(db, current_user.id, as_of)
