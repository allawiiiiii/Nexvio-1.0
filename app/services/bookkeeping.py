from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import InvoiceDB, JournalEntryDB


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
    current = (
        db.query(func.max(JournalEntryDB.verification_number))
        .join(InvoiceDB, JournalEntryDB.invoice_id == InvoiceDB.id)
        .filter(InvoiceDB.user_id == user_id)
        .scalar()
    )

    return (current or 0) + 1
