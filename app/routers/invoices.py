from typing import List
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
from app.database import get_db
from app.core.security import get_current_user
from app.config import UPLOAD_FOLDER
from app.services.files import file_response, save_file
from pathlib import Path
from app.models import InvoiceDB, JournalEntryDB, JournalLineDB, UserDB
from app.schemas import (
    InvoiceResponse,
    InvoiceDetailResponse,
    InvoiceUpdate,
    JournalEntryResponse,
)
from app.services.ai import extract_invoice_data
from app.services.ocr import extract_text_from_pdf
from app.services.bookkeeping import BookkeepingError, create_purchase_journal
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
        raise HTTPException(status_code=404, detail="Invoice not found")

    return invoice


@router.post("/upload")
async def upload_invoice(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    if file.filename is None:
        raise HTTPException(
            status_code=400,
            detail="Filnamn saknas.",
        )

    extension = Path(file.filename).suffix.lower()

    if extension != ".pdf":
        raise HTTPException(
            status_code=400,
            detail="Endast PDF-fakturor stöds just nu.",
        )

    # Unikt namn på disk så att filer med samma namn inte skriver över varandra
    file_path = save_file("invoices", await file.read(), extension)

    raw_text = extract_text_from_pdf(str(UPLOAD_FOLDER / file_path))

    try:
        invoice_data = extract_invoice_data(raw_text)
    except Exception as error:
        print("Invoice extraction failed:", error)
        raise HTTPException(
            status_code=422,
            detail="Nexvio kunde inte läsa fakturan. Kontrollera att PDF:en innehåller text.",
        )

    invoice = InvoiceDB(
        user_id=current_user.id,
        filename=file.filename,
        file_path=file_path,
        status="review_required",
        raw_text=raw_text,
        supplier=invoice_data["supplier"],
        invoice_number=invoice_data["invoice_number"],
        invoice_date=invoice_data["invoice_date"],
        total_amount=invoice_data["total_amount"],
        vat_amount=invoice_data["vat_amount"],
        ai_summary=invoice_data["ai_summary"],
    )

    db.add(invoice)
    db.commit()
    db.refresh(invoice)

    return {
        "message": "Invoice uploaded successfully",
        "id": invoice.id,
        "filename": invoice.filename,
        "status": invoice.status,
    }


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
        raise HTTPException(status_code=404, detail="Invoice not found")

    return file_response(invoice.file_path, invoice.filename)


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
        raise HTTPException(status_code=404, detail="Invoice not found")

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
        raise HTTPException(status_code=404, detail="Invoice not found")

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

    db.delete(invoice)
    db.commit()

    return {"message": "Invoice deleted successfully"}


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
        raise HTTPException(status_code=404, detail="Invoice not found")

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
            detail="Invoice not found",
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
