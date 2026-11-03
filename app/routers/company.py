from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database import get_db
from app.models import CompanyDB, UserDB
from app.schemas import Automation, CompanyBase, CompanyResponse, PeriodLock
from app.services.bookkeeping import BookkeepingError, parse_booking_date
from app.services.documents import match_documents
from app.services.sales import missing_company_fields

router = APIRouter(
    prefix="/company",
    tags=["Company"],
)


def to_response(company: CompanyDB) -> CompanyResponse:
    response = CompanyResponse.model_validate(company)
    response.missing_fields = missing_company_fields(company)

    return response


@router.get("/", response_model=CompanyResponse)
def read_company(
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    company = db.query(CompanyDB).filter(CompanyDB.user_id == current_user.id).first()

    if company is None:
        raise HTTPException(status_code=404, detail="Företagsuppgifter saknas.")

    return to_response(company)


@router.put("/", response_model=CompanyResponse)
def save_company(
    data: CompanyBase,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    company = db.query(CompanyDB).filter(CompanyDB.user_id == current_user.id).first()

    if company is None:
        company = CompanyDB(user_id=current_user.id)
        db.add(company)

    for key, value in data.model_dump().items():
        # Tomma strängar sparas som "saknas"
        setattr(company, key, (value.strip() or None) if isinstance(value, str) else value)

    if not company.name:
        raise HTTPException(status_code=400, detail="Företagsnamn krävs.")

    db.commit()
    db.refresh(company)

    return to_response(company)


@router.get("/lock")
def read_lock(current_user: UserDB = Depends(get_current_user)):
    return {"locked_through": current_user.locked_through}


@router.put("/lock")
def update_lock(
    request: PeriodLock,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    try:
        current_user.locked_through = (
            parse_booking_date(request.through) if request.through else None
        )
    except BookkeepingError as error:
        raise HTTPException(status_code=400, detail=str(error))

    db.commit()

    return {"locked_through": current_user.locked_through}


@router.get("/automation")
def read_automation(current_user: UserDB = Depends(get_current_user)):
    return {"auto_book": current_user.auto_book}


@router.put("/automation")
def update_automation(
    request: Automation,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    current_user.auto_book = request.auto_book
    db.commit()

    if request.auto_book:
        match_documents(db, current_user.id)

    return {"auto_book": current_user.auto_book}
