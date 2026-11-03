"""
Masshantering av fakturor och kvitton: filer tas emot direkt och läses sedan
i bakgrunden, tre åt gången. Granskningslistan avgör med fasta regler vilka
förslag som är säkra att bokföra utan manuell kontroll.
"""

import hashlib
import threading
import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import DAILY_DOCUMENT_LIMIT, UPLOAD_FOLDER
from app.database import SessionLocal
from app.models import (
    UserDB,
    FortnoxConnectionDB,
    InvoiceDB,
    JournalEntryDB,
    StatementDB,
    TransactionDB,
)
from app.services import ai
from app.services.bookkeeping import (
    BookkeepingError,
    approve_journal_entry,
    cost_lines,
    create_purchase_journal,
    remembered_accounts,
)
from app.services.files import save_file
from app.services.matching import match_transactions, supplier_key
from app.services.ocr import extract_text_from_pdf, render_first_page_png
from app.services.usage import AiLimitReached, check_ai_quota
from app.services.vat import parse_date_or_none

IMAGE_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}

MAX_SIZE = 15 * 1024 * 1024

# Ett underlag som stått som "processing" så här länge har tappats,
# t.ex. för att servern startats om, och får läsas om
STUCK_AFTER = timedelta(minutes=5)

# Högst tre samtidiga AI-anrop, oavsett hur många filer som laddas upp
_executor = ThreadPoolExecutor(max_workers=3)

# Två trådar får inte matcha samtidigt: de kan välja samma banktransaktion
_match_lock = threading.Lock()


class DocumentError(Exception):
    """Fel som ska visas för användaren."""


def create_document(
    db: Session,
    user_id: int,
    doc_type: str,
    filename: str,
    data: bytes,
) -> tuple[InvoiceDB, bool]:
    """Sparar filen och skapar underlaget. Returnerar (underlag, redan_uppladdat)."""
    extension = Path(filename).suffix.lower()

    if extension in (".heic", ".heif"):
        raise DocumentError("HEIC stöds inte. Spara bilden som JPG eller ladda upp den från mobilens webbläsare.")

    if extension != ".pdf" and extension not in IMAGE_TYPES:
        raise DocumentError("Filen måste vara PDF, JPG, PNG eller WEBP.")

    if len(data) > MAX_SIZE:
        raise DocumentError("Filen är större än 15 MB.")

    since = datetime.utcnow() - timedelta(days=1)

    uploaded_today = (
        db.query(InvoiceDB)
        .filter(
            InvoiceDB.user_id == user_id,
            InvoiceDB.file_hash.is_not(None),
            InvoiceDB.created_at >= since,
        )
        .count()
    )

    if uploaded_today >= DAILY_DOCUMENT_LIMIT:
        raise DocumentError(
            f"Gränsen på {DAILY_DOCUMENT_LIMIT} uppladdningar per dygn är nådd. Försök igen senare."
        )

    file_hash = hashlib.sha256(data).hexdigest()

    existing = (
        db.query(InvoiceDB)
        .filter(InvoiceDB.user_id == user_id, InvoiceDB.file_hash == file_hash)
        .first()
    )

    if existing:
        return existing, True

    try:
        check_ai_quota(user_id)
    except AiLimitReached as error:
        raise DocumentError(str(error))

    folder = "receipts" if doc_type == "receipt" else "invoices"

    document = InvoiceDB(
        user_id=user_id,
        doc_type=doc_type,
        status="processing",
        filename=filename,
        file_path=save_file(folder, data, extension),
        file_hash=file_hash,
        # Filnamnet visas tills leverantören är inläst
        supplier=filename,
        total_amount=0,
        vat_amount=0,
        paid=doc_type == "receipt",
    )

    db.add(document)
    db.commit()
    db.refresh(document)

    return document, False


def enqueue(document_id: int) -> None:
    _executor.submit(process_document, document_id)


def read_file(document: InvoiceDB) -> tuple[str | None, tuple[bytes, str] | None]:
    path = UPLOAD_FOLDER / document.file_path
    extension = path.suffix.lower()

    if extension != ".pdf":
        return None, (path.read_bytes(), IMAGE_TYPES[extension])

    text = extract_text_from_pdf(str(path))

    if text:
        return text, None

    # Skannad PDF utan textlager läses som bild
    return None, (render_first_page_png(str(path)), "image/png")


def apply_extracted(document: InvoiceDB, data: dict) -> None:
    supplier = str(data.get("supplier") or "").strip()

    if not supplier:
        raise ValueError("AI:n hittade ingen leverantör")

    document.supplier = supplier
    document.invoice_number = data.get("invoice_number") or None
    document.total_amount = float(data["total_amount"])
    document.vat_amount = float(data.get("vat_amount") or 0)
    document.ai_summary = data.get("ai_summary")
    document.currency = str(data.get("currency") or "SEK").upper()

    # Ett datum som inte går att tolka lämnas tomt och flaggas i granskningen
    invoice_date = parse_date_or_none(data.get("invoice_date"))
    document.invoice_date = invoice_date.isoformat() if invoice_date else None

    due_date = parse_date_or_none(data.get("due_date"))
    document.due_date = due_date.isoformat() if due_date else None

    if document.doc_type == "receipt":
        document.paid_date = document.invoice_date


def process_document(document_id: int) -> None:
    """Läser ett underlag, skapar ett bokföringsförslag och provar att matcha banken."""
    db = SessionLocal()

    try:
        document = db.get(InvoiceDB, document_id)

        if document is None or document.status != "processing":
            return

        try:
            text, image = read_file(document)
            data = ai.extract_document(
                document.doc_type, text, image, user_id=document.user_id
            )
            apply_extracted(document, data)

            document.status = "review_required"
            document.processing_error = None
            db.commit()
        except AiLimitReached as error:
            db.rollback()

            document.status = "failed"
            document.processing_error = str(error)
            db.commit()
            return
        except Exception:
            db.rollback()
            print("Document processing failed:", traceback.format_exc())

            document.status = "failed"
            document.processing_error = "Nexvio kunde inte läsa filen. Prova en tydligare bild."
            db.commit()
            return

        # Att förslag eller matchning misslyckas ska inte stoppa underlaget;
        # det syns i granskningen som "inget förslag"
        try:
            create_purchase_journal(db, document, require_approved=False)
        except Exception:
            db.rollback()
            print("Journal suggestion failed:", traceback.format_exc())

        try:
            match_documents(db, document.user_id)
        except Exception:
            db.rollback()
            print("Matching failed:", traceback.format_exc())
    finally:
        db.close()


def match_documents(db: Session, user_id: int) -> None:
    with _match_lock:
        match_transactions(db, user_id)
        auto_book_safe(db, user_id)


def auto_book_safe(db: Session, user_id: int) -> None:
    """Bokför säkra underlag och deras betalningar om användaren har valt det."""
    user = db.get(UserDB, user_id)

    if user is None or not user.auto_book:
        return

    ready = [row["id"] for row in build_inbox(db, user_id)["ready"]]

    book_safe(db, user_id, ready, auto=True)


def recover_interrupted() -> None:
    """
    Körs när servern startar. Jobb i bakgrunden försvinner vid en omstart, så
    filer som inte hann läsas köas igen och avbrutna Fortnox-importer markeras.
    """
    db = SessionLocal()

    try:
        waiting = db.query(InvoiceDB.id).filter(InvoiceDB.status == "processing").all()

        for (document_id,) in waiting:
            enqueue(document_id)

        interrupted = (
            db.query(FortnoxConnectionDB)
            .filter(FortnoxConnectionDB.import_status == "running")
            .all()
        )

        for connection in interrupted:
            connection.import_status = "failed"
            connection.import_step = None
            connection.import_error = "Importen avbröts av en omstart. Starta den igen."

        db.commit()
    except Exception:
        # Till exempel om databasen inte är migrerad än; servern ska ändå starta
        db.rollback()
        print("Recovery on startup failed:", traceback.format_exc())
    finally:
        db.close()


def retry_document(db: Session, document: InvoiceDB) -> None:
    stuck = (
        document.status == "processing"
        and document.created_at < datetime.utcnow() - STUCK_AFTER
    )

    if document.status != "failed" and not stuck:
        raise DocumentError("Underlaget kan inte läsas om just nu.")

    document.status = "processing"
    document.processing_error = None
    db.commit()


# --------- Granskning ---------


def review_reasons(
    document: InvoiceDB,
    entry: JournalEntryDB | None,
    accounts: dict,
    duplicates: set[int],
    today: date,
) -> list[str]:
    """Skäl att en människa ska titta. Inga skäl betyder att förslaget är säkert."""
    reasons = []

    if entry is None:
        return ["Inget bokföringsförslag"]

    if document.currency != "SEK":
        reasons.append(f"Valutan är {document.currency}: ange beloppet i kronor")

    invoice_date = parse_date_or_none(document.invoice_date)

    if invoice_date is None:
        reasons.append("Datum saknas")
    elif invoice_date > today:
        reasons.append("Datumet ligger i framtiden")

    if document.total_amount <= 0:
        reasons.append("Beloppet saknas")

    if document.vat_amount <= 0:
        reasons.append("Ingen moms hittad")
    elif document.vat_amount > document.total_amount * 0.2 + 1:
        # 25 % moms på nettot är högst 20 % av totalbeloppet
        reasons.append("Momsen ser för hög ut")

    if document.id in duplicates:
        reasons.append("Möjlig dubblett")

    total_debit = sum(line.debit for line in entry.lines)
    vat_lines = sum(line.debit for line in entry.lines if line.account.startswith("26"))

    if abs(total_debit - document.total_amount) > 0.01:
        reasons.append("Förslaget stämmer inte med totalbeloppet")

    if abs(vat_lines - document.vat_amount) > 0.01:
        reasons.append("Förslaget stämmer inte med momsen")

    credit_account = "1930" if document.doc_type == "receipt" else "2440"

    if not any(line.account == credit_account and line.credit for line in entry.lines):
        reasons.append(f"Förslaget krediterar inte {credit_account}")

    key = supplier_key(document.supplier)
    known = accounts.get(key) if key else None
    costs = {line.account for line in cost_lines(entry)}

    # Representation gäller oavsett leverantör: avdraget beror på antal personer
    if any(account.startswith("607") for account in costs):
        reasons.append("Representation: momsavdraget är begränsat")

    if known is None:
        reasons.append("Ny leverantör: kontrollera kontot")
    elif costs != {known}:
        reasons.append(f"Annat konto än senast ({known})")

    return reasons


def find_duplicates(documents: list[InvoiceDB]) -> set[int]:
    """Samma leverantör, belopp och datum, eller samma fakturanummer och leverantör."""
    seen: dict[tuple, int] = {}
    duplicates: set[int] = set()

    for document in sorted(documents, key=lambda d: d.id):
        if document.status in ("processing", "failed"):
            continue

        key = supplier_key(document.supplier)
        keys = [(key, document.doc_type, round(document.total_amount, 2), document.invoice_date)]

        if document.invoice_number:
            keys.append((key, document.doc_type, document.invoice_number))

        for k in keys:
            if k in seen:
                duplicates.update({seen[k], document.id})
            else:
                seen[k] = document.id

    return duplicates


def build_inbox(db: Session, user_id: int) -> dict:
    documents = (
        db.query(InvoiceDB)
        .filter(
            InvoiceDB.user_id == user_id,
            InvoiceDB.doc_type.in_(["invoice", "receipt"]),
        )
        .all()
    )

    accounts = remembered_accounts(db, user_id)
    duplicates = find_duplicates(documents)
    today = date.today()

    processing, failed, ready, needs_review = [], [], [], []

    for document in documents:
        if document.source != "nexvio":
            continue

        row = {
            "id": document.id,
            "doc_type": document.doc_type,
            "supplier": document.supplier,
            "date": document.invoice_date,
            "total": document.total_amount,
            "vat": document.vat_amount,
            "currency": document.currency,
            "filename": document.filename,
        }

        if document.status == "processing":
            processing.append(row)
            continue

        if document.status == "failed":
            failed.append({**row, "error": document.processing_error})
            continue

        purchases = [e for e in document.journal_entries if e.kind == "purchase"]

        # Redan bokförda underlag är klara och visas inte
        if any(e.status == "approved" for e in purchases):
            continue

        entry = next((e for e in purchases if e.status == "draft"), None)
        reasons = review_reasons(document, entry, accounts, duplicates, today)

        row["journal_id"] = entry.id if entry else None
        row["accounts"] = sorted(line.account for line in cost_lines(entry)) if entry else []
        row["reasons"] = reasons

        (needs_review if reasons else ready).append(row)

    by_date = lambda r: r["date"] or ""

    transactions = (
        db.query(TransactionDB)
        .join(StatementDB, TransactionDB.statement_id == StatementDB.id)
        .filter(StatementDB.user_id == user_id)
        .all()
    )

    linked = {t.matched_invoice_id for t in transactions if t.matched_invoice_id}

    return {
        "processing": processing,
        "failed": failed,
        "ready": sorted(ready, key=by_date),
        "needs_review": sorted(needs_review, key=by_date),
        "payments_ready": len(bookable_payments(db, user_id)),
        "bank_without_document": sorted(
            (
                {"id": t.id, "date": t.date, "description": t.description, "amount": t.amount}
                for t in transactions
                if t.status == "unmatched" and t.amount < 0
            ),
            key=by_date,
        ),
        "receipts_without_bank": sorted(
            (
                {"id": d.id, "supplier": d.supplier, "date": d.invoice_date, "total": d.total_amount}
                for d in documents
                if d.doc_type == "receipt"
                and d.source == "nexvio"
                and d.status not in ("processing", "failed")
                and d.id not in linked
            ),
            key=by_date,
        ),
        "has_statements": bool(transactions),
    }


def bookable_payments(db: Session, user_id: int) -> list[JournalEntryDB]:
    """Betalningsförslag där själva fakturan redan är bokförd."""
    drafts = (
        db.query(JournalEntryDB)
        .filter(
            JournalEntryDB.user_id == user_id,
            JournalEntryDB.kind == "payment",
            JournalEntryDB.status == "draft",
        )
        .all()
    )

    return [
        entry
        for entry in drafts
        if entry.invoice is not None
        and (
            entry.invoice.source != "nexvio"
            or any(
                other.status == "approved" and other.kind != "payment"
                for other in entry.invoice.journal_entries
            )
        )
    ]


def book_safe(db: Session, user_id: int, document_ids: list[int], auto: bool = False) -> dict:
    """
    Bokför de valda underlagen om de fortfarande är säkra. Reglerna körs om här,
    så att inget bokförs utifrån en lista som hunnit bli gammal.
    """
    inbox = build_inbox(db, user_id)
    ready = {row["id"]: row for row in inbox["ready"]}

    booked, skipped = 0, 0

    for document_id in sorted(set(document_ids), key=lambda i: (ready.get(i, {}).get("date") or "", i)):
        row = ready.get(document_id)

        if row is None:
            skipped += 1
            continue

        entry = db.get(JournalEntryDB, row["journal_id"])

        try:
            entry.auto_booked = auto
            approve_journal_entry(db, entry, user_id)
            booked += 1
        except BookkeepingError:
            db.rollback()
            skipped += 1

    payments = 0

    for entry in bookable_payments(db, user_id):
        try:
            entry.auto_booked = auto
            approve_journal_entry(db, entry, user_id)
            payments += 1
        except BookkeepingError:
            db.rollback()

    return {"booked": booked, "skipped": skipped, "payments": payments}
