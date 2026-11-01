from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import InvoiceDB, JournalEntryDB, TransactionDB, StatementDB, UserDB
from app.core.security import get_current_user
from app.schemas import ManualMatchRequest, TransactionResponse
from app.services.matching import amounts_match, link, match_transactions, unlink

router = APIRouter(
    prefix="/transactions",
    tags=["Transactions"],
)


def get_user_transaction(
    db: Session, transaction_id: int, user_id: int
) -> TransactionDB:
    transaction = (
        db.query(TransactionDB)
        .join(StatementDB)
        .filter(
            TransactionDB.id == transaction_id,
            StatementDB.user_id == user_id,
        )
        .first()
    )

    if transaction is None:
        raise HTTPException(status_code=404, detail="Transaction not found")

    return transaction


@router.get("/")
def read_transactions(
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    return (
        db.query(TransactionDB)
        .join(StatementDB)
        .filter(StatementDB.user_id == current_user.id)
        .order_by(TransactionDB.date.desc())
        .all()
    )


@router.post("/match")
def run_matching(
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    matches = match_transactions(db, current_user.id)

    return {"matches": matches}


# --------- MANUAL MATCH ---------
@router.post("/{transaction_id}/match", response_model=TransactionResponse)
def match_transaction(
    transaction_id: int,
    request: ManualMatchRequest,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    transaction = get_user_transaction(db, transaction_id, current_user.id)

    if transaction.status != "unmatched":
        raise HTTPException(
            status_code=400,
            detail="Transaktionen är redan matchad.",
        )

    invoice = (
        db.query(InvoiceDB)
        .filter(
            InvoiceDB.id == request.invoice_id,
            InvoiceDB.user_id == current_user.id,
        )
        .first()
    )

    if invoice is None:
        raise HTTPException(status_code=404, detail="Invoice not found")

    if invoice.doc_type == "receipt":
        if invoice.transactions:
            raise HTTPException(
                status_code=400,
                detail="Kvittot är redan kopplat till en transaktion.",
            )
    elif invoice.paid:
        raise HTTPException(
            status_code=400,
            detail="Fakturan är redan betald.",
        )

    if transaction.amount >= 0:
        raise HTTPException(
            status_code=400,
            detail="Endast utbetalningar kan matchas mot fakturor och kvitton.",
        )

    if not amounts_match(invoice, transaction):
        raise HTTPException(
            status_code=400,
            detail="Beloppet stämmer inte med fakturans totalbelopp.",
        )

    link(db, invoice, transaction)

    db.commit()
    db.refresh(transaction)

    return transaction


# --------- UNMATCH ---------
@router.post("/{transaction_id}/unmatch", response_model=TransactionResponse)
def unmatch_transaction(
    transaction_id: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    transaction = get_user_transaction(db, transaction_id, current_user.id)

    if transaction.status != "matched":
        raise HTTPException(
            status_code=400,
            detail="Transaktionen är inte matchad.",
        )

    booked = (
        db.query(JournalEntryDB)
        .filter(
            JournalEntryDB.transaction_id == transaction.id,
            JournalEntryDB.status == "approved",
        )
        .first()
    )

    if booked:
        raise HTTPException(
            status_code=400,
            detail="Betalningen är redan bokförd och kan inte kopplas bort.",
        )

    unlink(db, transaction)

    db.commit()
    db.refresh(transaction)

    return transaction
