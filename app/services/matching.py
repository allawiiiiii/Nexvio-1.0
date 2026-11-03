import re
import unicodedata
from datetime import date

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models import (
    InvoiceDB,
    JournalEntryDB,
    JournalLineDB,
    StatementDB,
    TransactionDB,
)

# BAS-konton för betalningar
ACCOUNTS_PAYABLE = "2440"
ACCOUNTS_RECEIVABLE = "1510"
BANK_ACCOUNT = "1930"

# Hur många dagar bankdatumet får skilja från underlagets datum vid automatisk
# matchning (före, efter). Kortköp dras några dagar efter köpet, medan fakturor
# betalas närmare förfallodagen. Utanför fönstret kan man fortfarande matcha manuellt.
RECEIPT_DAYS = (-3, 10)
INVOICE_DAYS = (-10, 120)

# Ord som inte säger något om vem leverantören är
SUPPLIER_STOPWORDS = {"ab", "hb", "kb", "inc", "ltd", "sverige", "sweden", "aktiebolag"}


def is_incoming(invoice: InvoiceDB) -> bool:
    """Kundfakturor betalas in till banken; allt annat betalas ut."""
    return invoice.doc_type == "sales_invoice"


def direction_matches(invoice: InvoiceDB, transaction: TransactionDB) -> bool:
    return transaction.amount > 0 if is_incoming(invoice) else transaction.amount < 0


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


def fold(text: str) -> str:
    """Banker skriver ofta utan å, ä, ö och é: "CAFE LINDGARDEN"."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def name_matches(invoice: InvoiceDB, transaction: TransactionDB) -> bool:
    description = fold(transaction.description)
    return any(fold(word) in description for word in supplier_words(invoice.supplier))


def date_fits(invoice: InvoiceDB, transaction: TransactionDB) -> bool:
    invoice_date = parse_date(invoice.invoice_date)
    transaction_date = parse_date(transaction.date)

    # Utan datum är beloppet inte nog: då måste namnet också stämma
    if invoice_date is None or transaction_date is None:
        return name_matches(invoice, transaction)

    earliest, latest = RECEIPT_DAYS if invoice.doc_type == "receipt" else INVOICE_DAYS

    return earliest <= (transaction_date - invoice_date).days <= latest


def supplier_key(supplier: str) -> frozenset[str] | None:
    """Samma nyckel för "Clas Ohlson" och "Clas Ohlson AB"."""
    return frozenset(supplier_words(supplier)) or None


def match_score(invoice: InvoiceDB, transaction: TransactionDB) -> float:
    """
    Högre är bättre. Beloppet måste redan stämma; namn och datum avgör
    vilken transaktion som är rätt när flera har samma belopp.
    """
    score = 0.0

    description = transaction.description.lower()

    if name_matches(invoice, transaction):
        score += 10

    # Kunder anger ofta fakturanumret som referens vid inbetalning
    if is_incoming(invoice) and invoice.invoice_number and invoice.invoice_number in description:
        score += 20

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


def manual_match_error(invoice: InvoiceDB, transaction: TransactionDB) -> str | None:
    """Returnerar ett felmeddelande om transaktionen inte får kopplas till underlaget."""
    if transaction.status != "unmatched":
        return "Transaktionen är redan matchad."

    if invoice.doc_type == "receipt":
        if invoice.transactions:
            return "Kvittot är redan kopplat till en transaktion."
    elif invoice.paid:
        return "Fakturan är redan betald."

    if is_incoming(invoice) and invoice.status != "booked":
        return "Kundfakturan måste skickas innan den kan matchas."

    if not direction_matches(invoice, transaction):
        if is_incoming(invoice):
            return "Kundfakturor kan bara matchas mot inbetalningar."

        return "Endast utbetalningar kan matchas mot leverantörsfakturor och kvitton."

    if not amounts_match(invoice, transaction):
        return "Beloppet stämmer inte med fakturans totalbelopp."

    return None


def create_payment_journal(
    db: Session,
    invoice: InvoiceDB,
    transaction: TransactionDB,
) -> JournalEntryDB:
    amount = abs(transaction.amount)

    # Inbetalning från kund: 1930 mot 1510. Betalning till leverantör: 2440 mot 1930.
    if is_incoming(invoice):
        description = f"Inbetalning {invoice.supplier} faktura {invoice.invoice_number}"
        debit_account, credit_account = BANK_ACCOUNT, ACCOUNTS_RECEIVABLE
    else:
        description = f"Betalning {invoice.supplier}"
        debit_account, credit_account = ACCOUNTS_PAYABLE, BANK_ACCOUNT

    entry = JournalEntryDB(
        user_id=invoice.user_id,
        invoice_id=invoice.id,
        transaction_id=transaction.id,
        kind="payment",
        status="draft",
        lines=[
            JournalLineDB(
                account=debit_account,
                description=description,
                debit=amount,
                credit=0,
            ),
            JournalLineDB(
                account=credit_account,
                description=description,
                debit=0,
                credit=amount,
            ),
        ],
    )

    db.add(entry)

    return entry


def link(db: Session, invoice: InvoiceDB, transaction: TransactionDB) -> None:
    transaction.status = "matched"
    transaction.matched_invoice_id = invoice.id

    # Ett kvitto är redan bokfört mot 1930, så banktransaktionen
    # kopplas bara till det som underlag. En faktura får en betalning.
    if invoice.doc_type == "receipt":
        return

    invoice.paid = True
    invoice.paid_date = transaction.date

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

    if invoice is not None and invoice.doc_type != "receipt":
        invoice.paid = False
        invoice.paid_date = None

    transaction.status = "unmatched"
    transaction.matched_invoice_id = None


def match_transactions(db: Session, user_id: int) -> int:
    """
    Match the user's unpaid invoices, receipts and sent sales invoices with
    their unmatched bank transactions.
    Returns the number of matches.
    """

    matches = 0

    # Obetalda fakturor, och kvitton som inte redan har en banktransaktion
    linked_ids = db.query(TransactionDB.matched_invoice_id).filter(
        TransactionDB.matched_invoice_id.is_not(None)
    )

    invoices = (
        db.query(InvoiceDB)
        .filter(
            InvoiceDB.user_id == user_id,
            or_(
                InvoiceDB.paid == False,
                (InvoiceDB.doc_type == "receipt") & InvoiceDB.id.not_in(linked_ids),
            ),
            # Underlag som inte är färdiglästa har inget belopp än
            InvoiceDB.status.not_in(["processing", "failed"]),
            # Kundfakturor matchas först när de är skickade
            or_(InvoiceDB.doc_type != "sales_invoice", InvoiceDB.status == "booked"),
            # En kreditfaktura är ingen inbetalning att matcha
            InvoiceDB.credit_for_id.is_(None),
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
        )
        .all()
    )

    for invoice in invoices:
        candidates = [
            transaction
            for transaction in transactions
            if transaction.status == "unmatched"
            and direction_matches(invoice, transaction)
            and amounts_match(invoice, transaction)
            and date_fits(invoice, transaction)
        ]

        if not candidates:
            continue

        best = max(candidates, key=lambda t: match_score(invoice, t))

        link(db, invoice, best)

        matches += 1

    db.commit()

    return matches
