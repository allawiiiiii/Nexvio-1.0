from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database import get_db
from app.models import InvoiceDB, JournalEntryDB, StatementDB, TransactionDB, UserDB
from app.schemas import DashboardResponse
from app.services.closing import vat_deadline
from app.services.reports import booked_entries
from app.services.vat import build_vat_report

router = APIRouter(
    prefix="/dashboard",
    tags=["Dashboard"],
)


def current_quarter(today: date) -> tuple[date, date]:
    first_month = (today.month - 1) // 3 * 3 + 1
    start = date(today.year, first_month, 1)

    if first_month == 10:
        end = date(today.year, 12, 31)
    else:
        end = date.fromordinal(date(today.year, first_month + 3, 1).toordinal() - 1)

    return start, end


COST_GROUPS = [
    ("Varor och material", "4000", "4999"),
    ("Lokal", "5000", "5299"),
    ("Fordon och resor", "5600", "5899"),
    ("Personal", "7000", "7699"),
    ("Övriga kostnader", "3000", "8999"),
]


def month_start(day: date, months_back: int = 0) -> date:
    index = day.year * 12 + day.month - 1 - months_back

    return date(index // 12, index % 12 + 1, 1)


def month_figures(db: Session, user_id: int, today: date) -> dict:
    """Bokförda verifikationer och kostnader, denna och förra månaden."""
    this_month, last_month = month_start(today), month_start(today, 1)

    booked = {this_month: 0, last_month: 0}
    costs = {this_month: 0.0, last_month: 0.0}
    groups: dict[str, float] = {}

    for entry, day in booked_entries(db, user_id):
        key = month_start(day)

        if key not in booked:
            continue

        if entry.kind not in ("correction", "closing"):
            booked[key] += 1

        for line in entry.lines:
            if not "4000" <= line.account <= "7999":
                continue

            amount = line.debit - line.credit
            costs[key] += amount

            if key == this_month:
                label = next(g[0] for g in COST_GROUPS if g[1] <= line.account <= g[2])
                groups[label] = groups.get(label, 0) + amount

    return {
        "booked_this_month": booked[this_month],
        "booked_last_month": booked[last_month],
        "costs_this_month": round(costs[this_month], 2),
        "costs_last_month": round(costs[last_month], 2),
        "cost_breakdown": sorted(
            ({"label": label, "amount": round(amount, 2)} for label, amount in groups.items() if amount > 0),
            key=lambda row: -row["amount"],
        ),
    }


@router.get("/", response_model=DashboardResponse)
def get_dashboard(
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    invoices = db.query(func.count(InvoiceDB.id)).filter(
        InvoiceDB.user_id == current_user.id,
        InvoiceDB.doc_type == "invoice",
    )

    receipts = db.query(func.count(InvoiceDB.id)).filter(
        InvoiceDB.user_id == current_user.id,
        InvoiceDB.doc_type == "receipt",
    )

    invoices_total = invoices.scalar() or 0

    invoices_paid = invoices.filter(InvoiceDB.paid == True).scalar() or 0

    invoices_unpaid = invoices_total - invoices_paid

    invoices_review_required = (
        invoices.filter(InvoiceDB.status != "approved").scalar() or 0
    )

    purchase_journals = db.query(JournalEntryDB.invoice_id).filter(
        JournalEntryDB.kind == "purchase"
    )

    invoices_without_journal = (
        invoices.filter(
            InvoiceDB.status == "approved",
            InvoiceDB.source == "nexvio",
            InvoiceDB.id.not_in(purchase_journals),
        ).scalar()
        or 0
    )

    receipts_review_required = (
        receipts.filter(InvoiceDB.status != "approved").scalar() or 0
    )

    receipts_without_journal = (
        receipts.filter(
            InvoiceDB.status == "approved",
            InvoiceDB.source == "nexvio",
            InvoiceDB.id.not_in(purchase_journals),
        ).scalar()
        or 0
    )

    unpaid_amount = (
        db.query(func.sum(InvoiceDB.total_amount))
        .filter(
            InvoiceDB.user_id == current_user.id,
            InvoiceDB.doc_type == "invoice",
            InvoiceDB.paid == False,
        )
        .scalar()
        or 0.0
    )

    receivables_amount = (
        db.query(func.sum(InvoiceDB.total_amount))
        .filter(
            InvoiceDB.user_id == current_user.id,
            InvoiceDB.doc_type == "sales_invoice",
            InvoiceDB.status == "booked",
            InvoiceDB.paid == False,
        )
        .scalar()
        or 0.0
    )

    transactions = (
        db.query(func.count(TransactionDB.id))
        .join(StatementDB, TransactionDB.statement_id == StatementDB.id)
        .filter(StatementDB.user_id == current_user.id)
    )

    transactions_total = transactions.scalar() or 0

    transactions_matched = (
        transactions.filter(TransactionDB.status == "matched").scalar() or 0
    )

    transactions_unmatched = transactions_total - transactions_matched

    transactions_unmatched_outgoing = (
        transactions.filter(
            TransactionDB.status == "unmatched",
            TransactionDB.amount < 0,
        ).scalar()
        or 0
    )

    statements_total = (
        db.query(func.count(StatementDB.id))
        .filter(StatementDB.user_id == current_user.id)
        .scalar()
        or 0
    )

    journals = (
        db.query(func.count(JournalEntryDB.id))
        .filter(JournalEntryDB.user_id == current_user.id)
    )

    journal_entries_total = journals.scalar() or 0

    journal_drafts = journals.filter(JournalEntryDB.status == "draft").scalar() or 0

    quarter_start, quarter_end = current_quarter(date.today())

    vat = build_vat_report(db, current_user.id, quarter_start, quarter_end)

    return DashboardResponse(
        invoices_total=invoices_total,
        invoices_paid=invoices_paid,
        invoices_unpaid=invoices_unpaid,
        transactions_total=transactions_total,
        transactions_matched=transactions_matched,
        transactions_unmatched=transactions_unmatched,
        journal_entries_total=journal_entries_total,
        invoices_review_required=invoices_review_required,
        invoices_without_journal=invoices_without_journal,
        receipts_review_required=receipts_review_required,
        receipts_without_journal=receipts_without_journal,
        unpaid_amount=round(unpaid_amount, 2),
        receivables_amount=round(receivables_amount, 2),
        journal_drafts=journal_drafts,
        transactions_unmatched_outgoing=transactions_unmatched_outgoing,
        statements_total=statements_total,
        vat_quarter_start=quarter_start.isoformat(),
        vat_quarter_end=quarter_end.isoformat(),
        vat_quarter_net=vat["net_vat"],
        vat_quarter_due=vat_deadline(quarter_start.year, (quarter_start.month - 1) // 3 + 1).isoformat(),
        **month_figures(db, current_user.id, date.today()),
    )
