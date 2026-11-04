from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database import get_db
from app.models import FixedAssetDB, UserDB
from app.services import annual_report, year_end
from app.services.bookkeeping import BookkeepingError, parse_booking_date

router = APIRouter(
    prefix="/year-end",
    tags=["Year end"],
)


class InventoryRequest(BaseModel):
    value: float


class AccrualItem(BaseModel):
    kind: Literal["prepaid", "accrued"]
    description: str = Field(min_length=1, max_length=200)
    account: str
    amount: float


class AccrualsRequest(BaseModel):
    items: list[AccrualItem]


class TaxRequest(BaseModel):
    adjustment: float = 0


class UndoRequest(BaseModel):
    date: str


class AnnualReportDetails(BaseModel):
    business: str | None = Field(default=None, max_length=5000)
    events: str | None = Field(default=None, max_length=5000)
    other_notes: str | None = Field(default=None, max_length=5000)
    employees: float | None = Field(default=None, ge=0)
    previous_employees: float | None = Field(default=None, ge=0)
    dividend: float = 0


class AssetCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    acquired_on: str
    cost: float = Field(gt=0)
    useful_years: int = Field(default=5, ge=1, le=50)


def valid_year(year: int) -> int:
    if not 2000 <= year <= 2100:
        raise HTTPException(status_code=400, detail="Ogiltigt år.")

    return year


def run(db: Session, action, *args):
    try:
        action(db, *args)
    except BookkeepingError as error:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(error))


@router.get("/assets")
def read_assets(
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    assets = db.query(FixedAssetDB).filter(FixedAssetDB.user_id == current_user.id).all()

    return [
        {
            "id": asset.id,
            "name": asset.name,
            "acquired_on": asset.acquired_on,
            "cost": asset.cost,
            "useful_years": asset.useful_years,
        }
        for asset in assets
    ]


@router.post("/assets", status_code=201)
def add_asset(
    request: AssetCreate,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    try:
        acquired_on = parse_booking_date(request.acquired_on)
    except BookkeepingError as error:
        raise HTTPException(status_code=400, detail=str(error))

    asset = FixedAssetDB(
        user_id=current_user.id,
        name=request.name.strip(),
        acquired_on=acquired_on,
        cost=round(request.cost, 2),
        useful_years=request.useful_years,
    )

    db.add(asset)
    db.commit()

    return {"id": asset.id}


@router.delete("/assets/{asset_id}")
def delete_asset(
    asset_id: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    asset = (
        db.query(FixedAssetDB)
        .filter(FixedAssetDB.id == asset_id, FixedAssetDB.user_id == current_user.id)
        .first()
    )

    if asset is None:
        raise HTTPException(status_code=404, detail="Tillgången hittades inte.")

    db.delete(asset)
    db.commit()

    return {"message": "Tillgången är borttagen ur registret."}


@router.get("/{year}")
def read_status(
    year: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    return year_end.build_status(db, current_user.id, valid_year(year))


@router.get("/{year}/annual-report")
def read_annual_report(
    year: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    return annual_report.build_annual_report(db, current_user.id, valid_year(year))


@router.put("/{year}/annual-report")
def update_annual_report(
    year: int,
    request: AnnualReportDetails,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    run(db, annual_report.save_details, current_user.id, valid_year(year), request.model_dump())

    return annual_report.build_annual_report(db, current_user.id, year)


@router.post("/{year}/inventory")
def inventory(
    year: int,
    request: InventoryRequest,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    run(db, year_end.book_inventory, current_user.id, valid_year(year), request.value)

    return year_end.build_status(db, current_user.id, year)


@router.post("/{year}/depreciation")
def depreciation(
    year: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    run(db, year_end.book_depreciation, current_user.id, valid_year(year))

    return year_end.build_status(db, current_user.id, year)


@router.post("/{year}/accruals")
def accruals(
    year: int,
    request: AccrualsRequest,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    items = [item.model_dump() for item in request.items]
    run(db, year_end.book_accruals, current_user.id, valid_year(year), items)

    return year_end.build_status(db, current_user.id, year)


@router.post("/{year}/tax")
def tax(
    year: int,
    request: TaxRequest,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    run(db, year_end.book_tax, current_user.id, valid_year(year), request.adjustment)

    return year_end.build_status(db, current_user.id, year)


@router.post("/{year}/result")
def result(
    year: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    run(db, year_end.book_result, current_user.id, valid_year(year))

    return year_end.build_status(db, current_user.id, year)


@router.post("/{year}/undo/{step}")
def undo(
    year: int,
    step: str,
    request: UndoRequest,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    run(db, year_end.undo_step, current_user.id, valid_year(year), step, request.date)

    return year_end.build_status(db, current_user.id, year)
