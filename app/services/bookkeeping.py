from datetime import datetime

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import InvoiceDB, JournalEntryDB, JournalLineDB


def validate_lines(lines: list[dict]) -> str | None:
    """Returnerar ett felmeddelande om raderna inte utgör en giltig verifikation."""
    if len(lines) < 2:
        return "En verifikation måste ha minst två rader."

    for line in lines:
        account = str(line["account"]).strip()

        if not (account.isdigit() and len(account) == 4):
            return f"Ogiltigt BAS-konto: {account or '(tomt)'}."

        if line["debit"] < 0 or line["credit"] < 0:
            return "Belopp får inte vara negativa."

        if line["debit"] > 0 and line["credit"] > 0:
            return f"Konto {account} har både debet och kredit på samma rad."

        if line["debit"] == 0 and line["credit"] == 0:
            return f"Konto {account} saknar belopp."

    total_debit = sum(line["debit"] for line in lines)
    total_credit = sum(line["credit"] for line in lines)

    if abs(total_debit - total_credit) > 0.01:
        return "Verifikationen är inte balanserad (debet ≠ kredit)."

    return None


def next_verification_number(db: Session, user_id: int) -> int:
    # Nexvio numrerar i serie A; importerade serier (B, C, ...) lämnas orörda
    current = (
        db.query(func.max(JournalEntryDB.verification_number))
        .filter(
            JournalEntryDB.user_id == user_id,
            JournalEntryDB.series == "A",
        )
        .scalar()
    )

    return (current or 0) + 1


class BookkeepingError(Exception):
    """Ett regelbrott som ska visas för användaren."""


def create_purchase_journal(db: Session, invoice: InvoiceDB) -> JournalEntryDB:
    """
    Skapar ett AI-genererat bokföringsförslag för en godkänd faktura eller
    ett godkänt kvitto. Finns redan ett förslag returneras det.
    """
    # Importeras här så att modulen kan användas utan OpenAI-klienten
    from app.services.ai import suggest_journal_entry

    if invoice.source != "nexvio":
        raise BookkeepingError("Underlaget är redan bokfört i Fortnox och bokförs inte igen.")

    if invoice.status != "approved":
        raise BookkeepingError("Underlaget måste godkännas först.")

    existing = (
        db.query(JournalEntryDB)
        .filter(
            JournalEntryDB.invoice_id == invoice.id,
            JournalEntryDB.kind == "purchase",
        )
        .first()
    )

    if existing:
        return existing

    ai_result = suggest_journal_entry(invoice)

    if "lines" not in ai_result:
        raise BookkeepingError("AI:n returnerade inga verifikationsrader.")

    error = validate_lines(ai_result["lines"])

    if error:
        raise BookkeepingError(f"AI-förslaget är ogiltigt: {error}")

    entry = JournalEntryDB(
        user_id=invoice.user_id,
        invoice_id=invoice.id,
        status="draft",
        lines=[
            JournalLineDB(
                account=str(line["account"]).strip(),
                description=line.get("description"),
                debit=line["debit"],
                credit=line["credit"],
            )
            for line in ai_result["lines"]
        ],
    )

    db.add(entry)
    db.commit()
    db.refresh(entry)

    return entry


def approve_journal_entry(db: Session, entry: JournalEntryDB, user_id: int) -> None:
    """Bokför ett utkast och ger det nästa löpnummer."""
    if entry.status != "draft":
        raise BookkeepingError("Bokförda verifikationer kan inte ändras.")

    error = validate_lines(
        [
            {"account": line.account, "debit": line.debit, "credit": line.credit}
            for line in entry.lines
        ]
    )

    if error:
        raise BookkeepingError(error)

    entry.status = "approved"
    entry.approved_at = datetime.utcnow()
    entry.verification_number = next_verification_number(db, user_id)

    db.commit()
