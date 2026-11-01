from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database import get_db
from app.models import UserDB
from app.schemas import VatReportResponse
from app.services.vat import build_vat_report

router = APIRouter(
    prefix="/vat",
    tags=["VAT"],
)


@router.get("/report", response_model=VatReportResponse)
def read_vat_report(
    start: date,
    end: date,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    if end < start:
        raise HTTPException(
            status_code=400,
            detail="Periodens slutdatum måste vara efter startdatum.",
        )

    return build_vat_report(db, current_user.id, start, end)
