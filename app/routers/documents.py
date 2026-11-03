from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database import get_db
from app.models import InvoiceDB, UserDB
from app.services.documents import (
    DocumentError,
    book_safe,
    build_inbox,
    create_document,
    enqueue,
    retry_document,
)
from app.services.notifications import build_notifications

router = APIRouter(
    prefix="/documents",
    tags=["Documents"],
)


class BookSafeRequest(BaseModel):
    document_ids: list[int]


@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    doc_type: Literal["invoice", "receipt"] = Form(...),
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    """Tar emot filen direkt; själva inläsningen sker i bakgrunden."""
    if file.filename is None:
        raise HTTPException(status_code=400, detail="Filnamn saknas.")

    data = await file.read()

    try:
        document, duplicate = create_document(
            db, current_user.id, doc_type, file.filename, data
        )
    except DocumentError as error:
        raise HTTPException(status_code=400, detail=str(error))

    if not duplicate:
        enqueue(document.id)

    return {"id": document.id, "duplicate": duplicate, "status": document.status}


@router.get("/notifications")
def read_notifications(
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    return build_notifications(db, current_user.id)


@router.get("/inbox")
def read_inbox(
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    return build_inbox(db, current_user.id)


@router.post("/book-safe")
def book_safe_documents(
    request: BookSafeRequest,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    return book_safe(db, current_user.id, request.document_ids)


@router.post("/{document_id}/retry")
def retry(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    document = (
        db.query(InvoiceDB)
        .filter(InvoiceDB.id == document_id, InvoiceDB.user_id == current_user.id)
        .first()
    )

    if document is None:
        raise HTTPException(status_code=404, detail="Underlaget hittades inte.")

    try:
        retry_document(db, document)
    except DocumentError as error:
        raise HTTPException(status_code=400, detail=str(error))

    enqueue(document.id)

    return {"id": document.id, "status": document.status}
