import re
from datetime import date

from sqlalchemy.orm import Session

from app.models import (
    InvoiceDB,
    JournalEntryDB,
    JournalLineDB,
    StatementDB,
    TransactionDB,
)

# BAS-konton för betalning av leverantörsfaktura
ACCOUNTS_PAYABLE = "2440"
BANK_ACCOUNT = "1930"

# Ord som inte säger något om vem leverantören är
SUPPLIER_STOPWORDS = {"ab", "hb", "kb", "inc", "ltd", "sverige", "sweden", "aktiebolag"}


def amounts_match(invoice: InvoiceDB, transaction: TransactionDB) -> bool:
    return abs(abs(transaction.amount) - invoice.total_amount) <= 0.01


def parse_date(value: str | None) -> date | None:
    if not value:
        return None

    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def supplier_words(supplier: str) -> set[str]:
    words = re.findall(r"[a-zåäö0-9]+", supplier.lower())
    return {w for w in words if len(w) > 2 and w not in SUPPLIER_STOPWORDS}


def match_score(invoice: InvoiceDB, transaction: TransactionDB) -> float:
    """
    Högre är bättre. Beloppet måste redan stämma; namn och datum avgör
    vilken transaktion som är rätt när flera har samma belopp.
    """
    score = 0.0

    description = transaction.description.lower()

    if any(word in description for word in supplier_words(invoice.supplier)):
        score += 10

    invoice_date = parse_date(invoice.invoice_date)
    transaction_date = parse_date(transaction.date)

    if invoice_date and transaction_date:
        days = (transaction_date - invoice_date).days

        if days < 0:
            # Betalning före fakturadatum är osannolik
            score -= 5
        else:
            # Närmare fakturadatum är bättre, max 5 poäng
            score += max(0, 5 - days / 15)

    return score


def create_payment_journal(
    db: Session,
    invoice: InvoiceDB,
    transaction: TransactionDB,
) -> JournalEntryDB:
    amount = abs(transaction.amount)
    description = f"Betalning {invoice.supplier}"

    entry = JournalEntryDB(
        invoice_id=invoice.id,
        transaction_id=transaction.id,
        kind="payment",
        status="draft",
        lines=[
            JournalLineDB(
                account=ACCOUNTS_PAYABLE,
                description=description,
                debit=amount,
                credit=0,
            ),
            JournalLineDB(
                account=BANK_ACCOUNT,
                description=description,
                debit=0,
                credit=amount,
            ),
        ],
    )

    db.add(entry)

    return entry


def link(db: Session, invoice: InvoiceDB, transaction: TransactionDB) -> None:
    invoice.paid = True
    invoice.paid_date = transaction.date

    transaction.status = "matched"
    transaction.matched_invoice_id = invoice.id

    create_payment_journal(db, invoice, transaction)


def unlink(db: Session, transaction: TransactionDB) -> None:
    """
    Tar bort kopplingen mellan en transaktion och dess faktura, inklusive
    betalningsverifikationen. Anroparen ansvarar för att den inte är bokförd.
    """
    entries = (
        db.query(JournalEntryDB)
        .filter(
            JournalEntryDB.transaction_id == transaction.id,
            JournalEntryDB.kind == "payment",
        )
        .all()
    )

    for entry in entries:
        db.delete(entry)

    invoice = transaction.invoice

    if invoice is not None:
        invoice.paid = False
        invoice.paid_date = None

    transaction.status = "unmatched"
    transaction.matched_invoice_id = None


def match_transactions(db: Session, user_id: int) -> int:
    """
    Match the user's unpaid invoices with their unmatched outgoing transactions.
    Returns the number of matches.
    """

    matches = 0

    invoices = (
        db.query(InvoiceDB)
        .filter(
            InvoiceDB.user_id == user_id,
            InvoiceDB.paid == False,
        )
        .order_by(InvoiceDB.invoice_date)
        .all()
    )

    transactions = (
        db.query(TransactionDB)
        .join(StatementDB, TransactionDB.statement_id == StatementDB.id)
        .filter(
            StatementDB.user_id == user_id,
            TransactionDB.status == "unmatched",
            TransactionDB.amount < 0,
        )
        .all()
    )

    for invoice in invoices:
        candidates = [
            transaction
            for transaction in transactions
            if transaction.status == "unmatched" and amounts_match(invoice, transaction)
        ]

        if not candidates:
            continue

        best = max(candidates, key=lambda t: match_score(invoice, t))

        link(db, invoice, best)

        matches += 1

    db.commit()

    return matches
