from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database import get_db
from app.models import InvoiceDB, JournalEntryDB, JournalLineDB, TransactionDB, UserDB
from app.schemas import (
    JournalCorrection,
    JournalEntryListItem,
    JournalEntryResponse,
    JournalLinesUpdate,
    ManualJournalCreate,
)
from app.services.bookkeeping import (
    BookkeepingError,
    approve_journal_entry,
    correct_journal_entry,
    create_manual_journal,
    validate_lines,
)
from app.services.matching import unlink
from app.services.files import file_response
from app.services.vat import entry_date

router = APIRouter(
    prefix="/journals",
    tags=["Journals"],
)


def get_user_journal(db: Session, journal_id: int, user_id: int) -> JournalEntryDB:
    entry = (
        db.query(JournalEntryDB)
        .filter(
            JournalEntryDB.id == journal_id,
            JournalEntryDB.user_id == user_id,
        )
        .first()
    )

    if entry is None:
        raise HTTPException(status_code=404, detail="Verifikationen hittades inte.")

    return entry


def require_draft(entry: JournalEntryDB):
    if entry.status != "draft":
        raise HTTPException(
            status_code=400,
            detail="Bokförda verifikationer kan inte ändras.",
        )


def journal_total(entry: JournalEntryDB) -> float:
    # Bilaffärer har också rader för lager och omvänd moms, så underlagets
    # belopp visar affären bättre än summan av alla debetrader
    if entry.kind in ("purchase", "sale") and entry.invoice is not None:
        return round(abs(entry.invoice.total_amount), 2)

    return round(sum(line.debit for line in entry.lines), 2)


@router.get("/", response_model=List[JournalEntryListItem])
async def read_journals(
    year: int | None = None,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    entries = (
        db.query(JournalEntryDB)
        .filter(JournalEntryDB.user_id == current_user.id)
        .all()
    )

    items = []

    for entry in entries:
        d = entry_date(entry)

        # Utkast utan datum visas alltid, så att de inte glöms bort
        if year is not None and d is not None and d.year != year:
            continue

        items.append(
            JournalEntryListItem(
                id=entry.id,
                invoice_id=entry.invoice_id,
                status=entry.status,
                kind=entry.kind,
                transaction_id=entry.transaction_id,
                corrected_by_id=entry.corrected_by_id,
                auto_booked=entry.auto_booked,
                series=entry.series,
                verification_number=entry.verification_number,
                created_at=entry.created_at,
                approved_at=entry.approved_at,
                date=d.isoformat() if d else None,
                supplier=entry.counterparty,
                text=entry.text,
                source=entry.source,
                invoice_number=entry.invoice.invoice_number if entry.invoice else None,
                invoice_date=entry.invoice.invoice_date if entry.invoice else None,
                doc_type=entry.doc_type,
                total=journal_total(entry),
            )
        )

    # Utkast överst, sedan nyast först
    return sorted(
        items,
        key=lambda i: (i.status == "draft", i.date or "", i.series, i.verification_number or 0),
        reverse=True,
    )


@router.get("/{journal_id}", response_model=JournalEntryResponse)
async def read_journal(
    journal_id: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    return get_user_journal(db, journal_id, current_user.id)


@router.get("/{journal_id}/file")
async def read_journal_file(
    journal_id: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    entry = get_user_journal(db, journal_id, current_user.id)

    return file_response(entry.file_path, None)


# --------- MANUAL ENTRY ---------
@router.post("/manual", response_model=JournalEntryResponse)
async def create_manual(
    request: ManualJournalCreate,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    try:
        return create_manual_journal(
            db,
            current_user.id,
            request.date,
            request.text,
            [line.model_dump() for line in request.lines],
        )
    except BookkeepingError as error:
        raise HTTPException(status_code=400, detail=str(error))


# --------- CORRECT A BOOKED ENTRY ---------
@router.post("/{journal_id}/correct", response_model=JournalEntryResponse)
async def correct_journal(
    journal_id: int,
    request: JournalCorrection,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    entry = get_user_journal(db, journal_id, current_user.id)

    lines = (
        [line.model_dump() for line in request.lines] if request.lines is not None else None
    )

    try:
        return correct_journal_entry(db, entry, request.date, lines)
    except BookkeepingError as error:
        raise HTTPException(status_code=400, detail=str(error))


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

    try:
        approve_journal_entry(db, entry, current_user.id)
    except BookkeepingError as error:
        raise HTTPException(status_code=400, detail=str(error))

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

    return {"message": "Verifikationen är borttagen."}
