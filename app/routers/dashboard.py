from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database import get_db
from app.models import InvoiceDB, JournalEntryDB, StatementDB, TransactionDB, UserDB
from app.schemas import DashboardResponse

router = APIRouter(
    prefix="/dashboard",
    tags=["Dashboard"],
)


@router.get("/", response_model=DashboardResponse)
def get_dashboard(
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    invoices = db.query(func.count(InvoiceDB.id)).filter(
        InvoiceDB.user_id == current_user.id
    )

    invoices_total = invoices.scalar() or 0

    invoices_paid = invoices.filter(InvoiceDB.paid == True).scalar() or 0

    invoices_unpaid = invoices_total - invoices_paid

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

    journal_entries_total = (
        db.query(func.count(JournalEntryDB.id))
        .join(InvoiceDB, JournalEntryDB.invoice_id == InvoiceDB.id)
        .filter(InvoiceDB.user_id == current_user.id)
        .scalar()
        or 0
    )

    return DashboardResponse(
        invoices_total=invoices_total,
        invoices_paid=invoices_paid,
        invoices_unpaid=invoices_unpaid,
        transactions_total=transactions_total,
        transactions_matched=transactions_matched,
        transactions_unmatched=transactions_unmatched,
        journal_entries_total=journal_entries_total,
    )
