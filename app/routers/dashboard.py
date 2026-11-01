from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database import get_db
from app.models import InvoiceDB, JournalEntryDB, StatementDB, TransactionDB, UserDB
from app.schemas import DashboardResponse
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
    )
