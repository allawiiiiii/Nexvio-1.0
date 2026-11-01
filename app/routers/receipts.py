from pathlib import Path
from typing import List

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.config import UPLOAD_FOLDER
from app.services.files import save_file
from app.core.security import get_current_user
from app.database import get_db
from app.models import InvoiceDB, UserDB
from app.schemas import InvoiceResponse
from app.services.ai import extract_receipt_data
from app.services.ocr import extract_text_from_pdf, render_first_page_png

router = APIRouter(
    prefix="/receipts",
    tags=["Receipts"],
)

IMAGE_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}

MAX_SIZE = 15 * 1024 * 1024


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


@router.post("/upload")
async def upload_receipt(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    if file.filename is None:
        raise HTTPException(status_code=400, detail="Filnamn saknas.")

    extension = Path(file.filename).suffix.lower()

    if extension != ".pdf" and extension not in IMAGE_TYPES:
        raise HTTPException(
            status_code=400,
            detail="Kvitton kan laddas upp som PDF, JPG, PNG eller WEBP.",
        )

    data = await file.read()

    if len(data) > MAX_SIZE:
        raise HTTPException(status_code=400, detail="Filen är större än 15 MB.")

    file_path = save_file("receipts", data, extension)
    filepath = UPLOAD_FOLDER / file_path

    raw_text = None
    image = None

    if extension == ".pdf":
        raw_text = extract_text_from_pdf(str(filepath))

        # Skannad PDF utan textlager läses som bild
        if not raw_text:
            image = (render_first_page_png(str(filepath)), "image/png")
    else:
        image = (data, IMAGE_TYPES[extension])

    try:
        receipt_data = extract_receipt_data(raw_text, image)
    except Exception as error:
        print("Receipt extraction failed:", error)
        raise HTTPException(
            status_code=422,
            detail="Nexvio kunde inte läsa kvittot. Prova en tydligare bild.",
        )

    receipt = InvoiceDB(
        user_id=current_user.id,
        doc_type="receipt",
        filename=file.filename,
        file_path=file_path,
        status="review_required",
        raw_text=raw_text,
        supplier=receipt_data["supplier"],
        invoice_number=receipt_data.get("invoice_number"),
        invoice_date=receipt_data["invoice_date"],
        total_amount=receipt_data["total_amount"],
        vat_amount=receipt_data["vat_amount"],
        ai_summary=receipt_data["ai_summary"],
        # Ett kvitto är redan betalt när det laddas upp
        paid=True,
        paid_date=receipt_data["invoice_date"],
    )

    db.add(receipt)
    db.commit()
    db.refresh(receipt)

    return {
        "message": "Receipt uploaded successfully",
        "id": receipt.id,
        "filename": receipt.filename,
        "status": receipt.status,
    }
