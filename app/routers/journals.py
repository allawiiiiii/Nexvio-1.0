from datetime import datetime
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database import get_db
from app.models import InvoiceDB, JournalEntryDB, JournalLineDB, TransactionDB, UserDB
from app.schemas import (
    JournalEntryListItem,
    JournalEntryResponse,
    JournalLinesUpdate,
)
from app.services.bookkeeping import next_verification_number, validate_lines
from app.services.matching import unlink

router = APIRouter(
    prefix="/journals",
    tags=["Journals"],
)


def get_user_journal(db: Session, journal_id: int, user_id: int) -> JournalEntryDB:
    entry = (
        db.query(JournalEntryDB)
        .join(InvoiceDB, JournalEntryDB.invoice_id == InvoiceDB.id)
        .filter(
            JournalEntryDB.id == journal_id,
            InvoiceDB.user_id == user_id,
        )
        .first()
    )

    if entry is None:
        raise HTTPException(status_code=404, detail="Journal entry not found")

    return entry


def require_draft(entry: JournalEntryDB):
    if entry.status != "draft":
        raise HTTPException(
            status_code=400,
            detail="Bokförda verifikationer kan inte ändras.",
        )


@router.get("/", response_model=List[JournalEntryListItem])
async def read_journals(
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    entries = (
        db.query(JournalEntryDB)
        .join(InvoiceDB, JournalEntryDB.invoice_id == InvoiceDB.id)
        .filter(InvoiceDB.user_id == current_user.id)
        .order_by(JournalEntryDB.created_at.desc())
        .all()
    )

    return [
        JournalEntryListItem(
            id=entry.id,
            invoice_id=entry.invoice_id,
            status=entry.status,
            kind=entry.kind,
            transaction_id=entry.transaction_id,
            verification_number=entry.verification_number,
            created_at=entry.created_at,
            approved_at=entry.approved_at,
            supplier=entry.invoice.supplier,
            invoice_number=entry.invoice.invoice_number,
            invoice_date=entry.invoice.invoice_date,
            total=sum(line.debit for line in entry.lines),
        )
        for entry in entries
    ]


@router.get("/{journal_id}", response_model=JournalEntryResponse)
async def read_journal(
    journal_id: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    return get_user_journal(db, journal_id, current_user.id)


# --------- UPDATE LINES ---------
@router.put("/{journal_id}/lines", response_model=JournalEntryResponse)
async def update_journal_lines(
    journal_id: int,
    update: JournalLinesUpdate,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    entry = get_user_journal(db, journal_id, current_user.id)
    require_draft(entry)

    lines = [line.model_dump() for line in update.lines]

    error = validate_lines(lines)

    if error:
        raise HTTPException(status_code=400, detail=error)

    entry.lines = [
        JournalLineDB(
            account=line["account"].strip(),
            description=line["description"],
            debit=line["debit"],
            credit=line["credit"],
        )
        for line in lines
    ]

    db.commit()
    db.refresh(entry)

    return entry


# --------- APPROVE (BOOK) ---------
@router.post("/{journal_id}/approve", response_model=JournalEntryResponse)
async def approve_journal(
    journal_id: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    entry = get_user_journal(db, journal_id, current_user.id)
    require_draft(entry)

    error = validate_lines(
        [
            {
                "account": line.account,
                "debit": line.debit,
                "credit": line.credit,
            }
            for line in entry.lines
        ]
    )

    if error:
        raise HTTPException(status_code=400, detail=error)

    entry.status = "approved"
    entry.approved_at = datetime.utcnow()
    entry.verification_number = next_verification_number(db, current_user.id)

    db.commit()
    db.refresh(entry)

    return entry


# --------- DELETE DRAFT ---------
@router.delete("/{journal_id}")
async def delete_journal(
    journal_id: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    entry = get_user_journal(db, journal_id, current_user.id)
    require_draft(entry)

    # Att ta bort ett betalningsförslag betyder att matchningen var fel
    if entry.kind == "payment" and entry.transaction_id is not None:
        transaction = db.get(TransactionDB, entry.transaction_id)

        if transaction is not None:
            unlink(db, transaction)
    else:
        db.delete(entry)

    db.commit()

    return {"message": "Journal entry deleted successfully"}
