from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database import get_db
from app.models import InvoiceDB, UserDB
from app.schemas import InvoiceResponse

router = APIRouter(
    prefix="/receipts",
    tags=["Receipts"],
)


@router.get("/", response_model=List[InvoiceResponse])
async def read_receipts(
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    return (
        db.query(InvoiceDB)
        .filter(
            InvoiceDB.user_id == current_user.id,
            InvoiceDB.doc_type == "receipt",
        )
        .order_by(InvoiceDB.invoice_date.desc())
        .all()
    )
