from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.core.security import get_current_user
from app.config import UPLOAD_FOLDER
from app.services.files import file_response
from app.models import InvoiceDB, JournalEntryDB, JournalLineDB, UserDB
from app.schemas import (
    InvoiceResponse,
    InvoiceDetailResponse,
    InvoiceUpdate,
    CurrencyConversion,
    ReverseChargeRequest,
    JournalEntryResponse,
)
from app.services.bookkeeping import (
    BookkeepingError,
    apply_reverse_charge,
    convert_to_sek,
    create_purchase_journal,
)
from app.services.documents import match_documents
from app.services.matching import unlink

router = APIRouter(
    prefix="/invoices",
    tags=["Invoices"],
)


@router.get("/", response_model=List[InvoiceResponse])
async def read_invoices(
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    return (
        db.query(InvoiceDB)
        .filter(
            InvoiceDB.user_id == current_user.id,
            InvoiceDB.doc_type == "invoice",
        )
        .all()
    )


@router.get("/{invoice_id}", response_model=InvoiceDetailResponse)
async def read_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    invoice = (
        db.query(InvoiceDB)
        .filter(InvoiceDB.id == invoice_id, InvoiceDB.user_id == current_user.id)
        .first()
    )

    if invoice is None:
        raise HTTPException(status_code=404, detail="Underlaget hittades inte.")

    return invoice


@router.get("/{invoice_id}/file")
async def read_invoice_file(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    invoice = (
        db.query(InvoiceDB)
        .filter(InvoiceDB.id == invoice_id, InvoiceDB.user_id == current_user.id)
        .first()
    )

    if invoice is None:
        raise HTTPException(status_code=404, detail="Underlaget hittades inte.")

    return file_response(invoice.file_path, invoice.filename)


# --------- REVERSE CHARGE ---------
@router.post("/{invoice_id}/reverse-charge", response_model=InvoiceDetailResponse)
async def add_invoice_reverse_charge(
    invoice_id: int,
    request: ReverseChargeRequest,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    invoice = (
        db.query(InvoiceDB)
        .filter(
            InvoiceDB.id == invoice_id,
            InvoiceDB.user_id == current_user.id,
        )
        .first()
    )

    if invoice is None:
        raise HTTPException(status_code=404, detail="Fakturan hittades inte.")

    try:
        apply_reverse_charge(db, invoice, request.kind)
    except BookkeepingError as error:
        raise HTTPException(status_code=400, detail=str(error))

    db.refresh(invoice)

    return invoice


# --------- CONVERT FOREIGN CURRENCY ---------
@router.post("/{invoice_id}/convert", response_model=InvoiceDetailResponse)
async def convert_invoice_currency(
    invoice_id: int,
    conversion: CurrencyConversion,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    invoice = (
        db.query(InvoiceDB)
        .filter(
            InvoiceDB.id == invoice_id,
            InvoiceDB.user_id == current_user.id,
            InvoiceDB.doc_type != "sales_invoice",
        )
        .first()
    )

    if invoice is None:
        raise HTTPException(status_code=404, detail="Underlaget hittades inte.")

    try:
        convert_to_sek(db, invoice, conversion.total_sek, conversion.reverse_charge)
    except BookkeepingError as error:
        raise HTTPException(status_code=400, detail=str(error))

    # I kronor kan beloppet nu stämma med en bankrad
    match_documents(db, current_user.id)

    db.refresh(invoice)

    return invoice


# --------- UPDATE INVOICE ---------
@router.patch("/{invoice_id}", response_model=InvoiceDetailResponse)
async def update_invoice(
    invoice_id: int,
    invoice_update: InvoiceUpdate,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    invoice = (
        db.query(InvoiceDB)
        .filter(
            InvoiceDB.id == invoice_id,
            InvoiceDB.user_id == current_user.id,
        )
        .first()
    )

    if invoice is None:
        raise HTTPException(status_code=404, detail="Underlaget hittades inte.")

    if invoice.doc_type == "sales_invoice":
        raise HTTPException(
            status_code=400,
            detail="Kundfakturor hanteras under Kundfakturor.",
        )

    update_data = invoice_update.model_dump(exclude_unset=True)

    for key, value in update_data.items():
        setattr(invoice, key, value)

    db.commit()
    db.refresh(invoice)

    return invoice


# --------- DELETE INVOICE ---------
@router.delete("/{invoice_id}")
async def delete_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    invoice = (
        db.query(InvoiceDB)
        .filter(
            InvoiceDB.id == invoice_id,
            InvoiceDB.user_id == current_user.id,
        )
        .first()
    )

    if invoice is None:
        raise HTTPException(status_code=404, detail="Underlaget hittades inte.")

    # Bokföringslagen: bokförda verifikationer får inte raderas, bara rättas
    if any(entry.status == "approved" for entry in invoice.journal_entries):
        label = "Kvittot är bokfört" if invoice.doc_type == "receipt" else "Fakturan är bokförd"
        raise HTTPException(
            status_code=400,
            detail=f"{label} och kan inte tas bort. Bokförda verifikationer måste rättas, inte raderas.",
        )

    for transaction in invoice.transactions:
        unlink(db, transaction)

    for entry in invoice.journal_entries:
        db.delete(entry)

    file_path = invoice.file_path

    db.delete(invoice)
    db.commit()

    # Ett obokfört underlag behöver inte arkiveras
    if file_path:
        (UPLOAD_FOLDER / file_path).unlink(missing_ok=True)

    return {"message": "Underlaget är borttaget."}


# --------- APPROVE INVOICE ---------
@router.post("/{invoice_id}/approve", response_model=InvoiceDetailResponse)
async def approve_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    invoice = (
        db.query(InvoiceDB)
        .filter(
            InvoiceDB.id == invoice_id,
            InvoiceDB.user_id == current_user.id,
        )
        .first()
    )

    if invoice is None:
        raise HTTPException(status_code=404, detail="Underlaget hittades inte.")

    if invoice.doc_type == "sales_invoice":
        raise HTTPException(
            status_code=400,
            detail="Kundfakturor hanteras under Kundfakturor.",
        )

    invoice.status = "approved"

    db.commit()
    db.refresh(invoice)

    return invoice


@router.post(
    "/{invoice_id}/journal",
    response_model=JournalEntryResponse,
)
async def create_journal(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    invoice = (
        db.query(InvoiceDB)
        .filter(
            InvoiceDB.id == invoice_id,
            InvoiceDB.user_id == current_user.id,
        )
        .first()
    )

    if invoice is None:
        raise HTTPException(
            status_code=404,
            detail="Underlaget hittades inte.",
        )

    if invoice.doc_type == "sales_invoice":
        raise HTTPException(
            status_code=400,
            detail="Kundfakturor hanteras under Kundfakturor.",
        )

    try:
        return create_purchase_journal(db, invoice)
    except BookkeepingError as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.get(
    "/{invoice_id}/journals",
    response_model=List[JournalEntryResponse],
)
async def read_invoice_journals(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    return (
        db.query(JournalEntryDB)
        .join(InvoiceDB, JournalEntryDB.invoice_id == InvoiceDB.id)
        .filter(
            InvoiceDB.id == invoice_id,
            InvoiceDB.user_id == current_user.id,
        )
        .order_by(JournalEntryDB.created_at)
        .all()
    )
