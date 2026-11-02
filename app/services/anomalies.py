from datetime import date, datetime, timedelta
from statistics import median

from sqlalchemy.orm import Session

from app.models import InvoiceDB, JournalEntryDB, StatementDB, TransactionDB
from app.services.vat import parse_date_or_none

# Hur gamla saker får bli innan de flaggas
UNPAID_DAYS = 30
UNMATCHED_DAYS = 14
DRAFT_DAYS = 14

# Ett belopp räknas som ovanligt om det är så här många gånger
# större än medianen för samma leverantör
UNUSUAL_FACTOR = 3


def kr(value: float, decimals: int = 0) -> str:
    """Svenskt beloppsformat: 12 500 kr, 1 249,50 kr."""
    formatted = f"{value:,.{decimals}f}".replace(",", " ").replace(".", ",")
    return f"{formatted} kr"


def document_label(invoice: InvoiceDB) -> str:
    return "Kvittot" if invoice.doc_type == "receipt" else "Fakturan"


def find_anomalies(db: Session, user_id: int, today: date | None = None) -> list[dict]:
    """
    Letar efter saker som ser fel ut eller har blivit liggande. Varje fynd har
    severity ("warning" eller "info"), en rubrik, en förklaring och en länk.
    """
    today = today or date.today()
    findings: list[dict] = []

    documents = (
        db.query(InvoiceDB)
        .filter(
            InvoiceDB.user_id == user_id,
            InvoiceDB.status.not_in(["processing", "failed"]),
        )
        .all()
    )

    # Möjliga dubbletter: samma leverantör, typ och belopp
    seen: dict[tuple, InvoiceDB] = {}

    # Kundfakturor skapas i Nexvio och numreras löpande, så de kan inte dubbleras
    purchases = [d for d in documents if d.doc_type != "sales_invoice"]

    for doc in sorted(purchases, key=lambda d: d.id):
        key = (doc.doc_type, doc.supplier.strip().lower(), round(doc.total_amount, 2))

        if key in seen:
            first = seen[key]
            same_number = (
                doc.invoice_number
                and first.invoice_number
                and doc.invoice_number == first.invoice_number
            )

            findings.append(
                {
                    "type": "duplicate",
                    "severity": "warning",
                    "title": f"Möjlig dubblett: {doc.supplier}",
                    "description": (
                        f"{document_label(doc)} på {kr(doc.total_amount, 2)} finns redan"
                        + (" med samma nummer." if same_number else " med samma belopp.")
                    ),
                    "href": f"/invoices/{doc.id}",
                    "document_ids": [first.id, doc.id],
                }
            )
        else:
            seen[key] = doc

    # Ovanligt höga belopp jämfört med leverantörens tidigare underlag
    by_supplier: dict[str, list[InvoiceDB]] = {}

    for doc in purchases:
        by_supplier.setdefault(doc.supplier.strip().lower(), []).append(doc)

    for docs in by_supplier.values():
        if len(docs) < 3:
            continue

        for doc in docs:
            others = [d.total_amount for d in docs if d.id != doc.id]
            typical = median(others)

            if typical > 0 and doc.total_amount > typical * UNUSUAL_FACTOR:
                findings.append(
                    {
                        "type": "unusual_amount",
                        "severity": "warning",
                        "title": f"Ovanligt högt belopp från {doc.supplier}",
                        "description": f"{kr(doc.total_amount)}, normalt runt {kr(typical)}.",
                        "href": f"/invoices/{doc.id}",
                        "document_ids": [doc.id],
                    }
                )

    # Underlag utan datum hamnar inte i någon moms- eller SIE-period
    for doc in documents:
        if parse_date_or_none(doc.invoice_date) is None:
            findings.append(
                {
                    "type": "missing_date",
                    "severity": "warning",
                    "title": f"{doc.supplier} saknar datum",
                    "description": f"{document_label(doc)} kommer inte med i momsrapport eller SIE-export.",
                    "href": f"/invoices/{doc.id}",
                    "document_ids": [doc.id],
                }
            )

    # Fakturor som varit obetalda länge
    for doc in documents:
        doc_date = parse_date_or_none(doc.invoice_date)

        if (
            doc.doc_type == "invoice"
            and not doc.paid
            and doc_date
            and (today - doc_date).days > UNPAID_DAYS
        ):
            findings.append(
                {
                    "type": "old_unpaid",
                    "severity": "warning",
                    "title": (
                        f"{doc.supplier}"
                        + (f" {doc.invoice_number}" if doc.invoice_number else "")
                        + f" obetald i {(today - doc_date).days} dagar"
                    ),
                    "description": "Ingen betalning har matchats. Är den betald från ett annat konto?",
                    "href": f"/invoices/{doc.id}",
                    "document_ids": [doc.id],
                }
            )

    # Kundfakturor som passerat förfallodagen
    for doc in documents:
        due = parse_date_or_none(doc.due_date)

        if (
            doc.doc_type == "sales_invoice"
            and doc.status == "booked"
            and not doc.paid
            and due
            and due < today
        ):
            findings.append(
                {
                    "type": "overdue_sales",
                    "severity": "warning",
                    "title": f"Kundfaktura {doc.invoice_number} till {doc.supplier} är förfallen",
                    "description": f"{kr(doc.total_amount)} skulle ha betalats {due.isoformat()}. Dags att påminna kunden?",
                    "href": f"/sales-invoices/{doc.id}",
                    "document_ids": [doc.id],
                }
            )

    # Utbetalningar från banken som saknar underlag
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

    old_unmatched = [
        t
        for t in transactions
        if (d := parse_date_or_none(t.date)) and (today - d).days > UNMATCHED_DAYS
    ]

    if old_unmatched:
        total = sum(-t.amount for t in old_unmatched)

        findings.append(
            {
                "type": "missing_receipt",
                "severity": "info",
                "title": f"{len(old_unmatched)} utbetalningar saknar underlag",
                "description": f"Totalt {kr(total)}. Ladda upp kvitton eller fakturor för dem.",
                "href": "/transactions",
                "transaction_ids": [t.id for t in old_unmatched],
            }
        )

    # Förslag som legat obokförda länge
    cutoff = datetime.utcnow() - timedelta(days=DRAFT_DAYS)

    old_drafts = (
        db.query(JournalEntryDB)
        .filter(
            JournalEntryDB.user_id == user_id,
            JournalEntryDB.status == "draft",
            JournalEntryDB.created_at < cutoff,
        )
        .count()
    )

    if old_drafts:
        findings.append(
            {
                "type": "old_drafts",
                "severity": "info",
                "title": f"{old_drafts} förslag har väntat i över {DRAFT_DAYS} dagar",
                "description": "Granska och bokför dem så att momsen och SIE-filen blir kompletta.",
                "href": "/journals",
            }
        )

    # Varningar först
    return sorted(findings, key=lambda f: f["severity"] != "warning")
