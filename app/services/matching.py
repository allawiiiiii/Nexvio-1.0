from sqlalchemy.orm import Session

from app.models import InvoiceDB, StatementDB, TransactionDB


def match_transactions(db: Session, user_id: int) -> int:
    """
    Match the user's unpaid invoices with their unmatched transactions.
    Returns the number of matches.
    """

    matches = 0

    invoices = (
        db.query(InvoiceDB)
        .filter(
            InvoiceDB.user_id == user_id,
            InvoiceDB.paid == False,
        )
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
        for transaction in transactions:

            if transaction.status != "unmatched":
                continue

            if abs(abs(transaction.amount) - invoice.total_amount) > 0.01:
                continue

            invoice.paid = True
            invoice.paid_date = transaction.date

            transaction.status = "matched"
            transaction.matched_invoice_id = invoice.id

            matches += 1
            break

    db.commit()

    return matches
