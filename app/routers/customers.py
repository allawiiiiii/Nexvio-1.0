from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database import get_db
from app.models import CustomerDB, UserDB
from app.schemas import CustomerBase, CustomerResponse

router = APIRouter(
    prefix="/customers",
    tags=["Customers"],
)


def clean(data: CustomerBase) -> dict:
    return {
        key: (value.strip() or None) if isinstance(value, str) else value
        for key, value in data.model_dump().items()
    }


@router.get("/", response_model=List[CustomerResponse])
def read_customers(
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    return (
        db.query(CustomerDB)
        .filter(CustomerDB.user_id == current_user.id)
        .order_by(CustomerDB.name)
        .all()
    )


@router.post("/", response_model=CustomerResponse, status_code=201)
def create_customer(
    data: CustomerBase,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    values = clean(data)

    if not values["name"]:
        raise HTTPException(status_code=400, detail="Kundens namn krävs.")

    customer = CustomerDB(user_id=current_user.id, **values)

    db.add(customer)
    db.commit()
    db.refresh(customer)

    return customer


@router.put("/{customer_id}", response_model=CustomerResponse)
def update_customer(
    customer_id: int,
    data: CustomerBase,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    customer = (
        db.query(CustomerDB)
        .filter(CustomerDB.id == customer_id, CustomerDB.user_id == current_user.id)
        .first()
    )

    if customer is None:
        raise HTTPException(status_code=404, detail="Kunden hittades inte.")

    values = clean(data)

    if not values["name"]:
        raise HTTPException(status_code=400, detail="Kundens namn krävs.")

    for key, value in values.items():
        setattr(customer, key, value)

    db.commit()
    db.refresh(customer)

    return customer
