from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database import get_db
from app.models import CompanyDB, InvoiceDB, UserDB, VehicleDB
from app.services.bookkeeping import BookkeepingError
from app.services.documents import IMAGE_TYPES, MAX_SIZE
from app.services.files import save_file
from app.services.vehicles import cancel_vehicle, create_vehicle, sell_vehicle, to_row

router = APIRouter(
    prefix="/vehicles",
    tags=["Vehicles"],
)


class VehicleCreate(BaseModel):
    reg_number: str = Field(min_length=1, max_length=20)
    make_model: str = Field(min_length=1, max_length=200)
    vin: str | None = Field(default=None, max_length=50)
    purchase_type: str
    seller_name: str = Field(min_length=1, max_length=200)
    purchase_date: str
    purchase_price: float
    purchase_vat: float | None = None
    import_base: float | None = None


class VehicleSale(BaseModel):
    sale_date: str
    sale_price: float
    customer_id: int


def get_user_vehicle(db: Session, vehicle_id: int, user_id: int) -> VehicleDB:
    vehicle = (
        db.query(VehicleDB)
        .filter(VehicleDB.id == vehicle_id, VehicleDB.user_id == user_id)
        .first()
    )

    if vehicle is None:
        raise HTTPException(status_code=404, detail="Bilen hittades inte.")

    return vehicle


@router.get("/")
def read_vehicles(
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    vehicles = (
        db.query(VehicleDB)
        .filter(VehicleDB.user_id == current_user.id, VehicleDB.status != "cancelled")
        .order_by(VehicleDB.purchase_date.desc(), VehicleDB.id.desc())
        .all()
    )

    return [to_row(vehicle) for vehicle in vehicles]


@router.get("/{vehicle_id}")
def read_vehicle(
    vehicle_id: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    return to_row(get_user_vehicle(db, vehicle_id, current_user.id))


@router.post("/", status_code=201)
def add_vehicle(
    request: VehicleCreate,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    try:
        return to_row(create_vehicle(db, current_user.id, request.model_dump()))
    except BookkeepingError as error:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(error))


@router.post("/{vehicle_id}/sell")
def sell(
    vehicle_id: int,
    request: VehicleSale,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    vehicle = get_user_vehicle(db, vehicle_id, current_user.id)
    company = db.query(CompanyDB).filter(CompanyDB.user_id == current_user.id).first()

    try:
        sold = sell_vehicle(
            db,
            vehicle,
            company,
            current_user.id,
            request.sale_date,
            request.sale_price,
            request.customer_id,
        )
    except BookkeepingError as error:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(error))

    return to_row(sold)


@router.post("/{vehicle_id}/cancel")
def cancel(
    vehicle_id: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    vehicle = get_user_vehicle(db, vehicle_id, current_user.id)

    try:
        cancel_vehicle(db, vehicle)
    except BookkeepingError as error:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(error))

    return {"message": "Inköpet är makulerat."}


@router.post("/{vehicle_id}/file")
async def upload_purchase_file(
    vehicle_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    """Köpeavtal eller inköpsfaktura, som är bilens underlag i bokföringen."""
    vehicle = get_user_vehicle(db, vehicle_id, current_user.id)
    extension = Path(file.filename or "").suffix.lower()

    if extension != ".pdf" and extension not in IMAGE_TYPES:
        raise HTTPException(status_code=400, detail="Filen måste vara PDF, JPG, PNG eller WEBP.")

    data = await file.read()

    if len(data) > MAX_SIZE:
        raise HTTPException(status_code=400, detail="Filen är större än 15 MB.")

    invoice = db.get(InvoiceDB, vehicle.purchase_invoice_id)
    invoice.filename = file.filename
    invoice.file_path = save_file("invoices", data, extension)
    db.commit()

    return {"message": "Underlaget är sparat."}
