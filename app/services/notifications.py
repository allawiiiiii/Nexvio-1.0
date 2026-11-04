"""
Det användaren behöver göra just nu. Listan räknas fram varje gång, så att en
påminnelse försvinner av sig själv när saken är löst.
"""

from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.models import JournalEntryDB, StatementDB, TransactionDB
from app.services.closing import deadline_notifications
from app.services.documents import build_inbox
from app.services.vat import parse_date_or_none

# Ett kvitto kan komma några dagar efter betalningen
MISSING_RECEIPT_AFTER_DAYS = 3

# Så länge sedan senaste bankraden innan vi påminner om kontoutdrag
STATEMENT_AFTER_DAYS = 35

MAX_MISSING_SHOWN = 5


def kr(amount: float) -> str:
    return f"{abs(amount):,.2f}".replace(",", " ").replace(".", ",") + " kr"


def build_notifications(db: Session, user_id: int, today=None) -> list[dict]:
    today = today or datetime.utcnow().date()
    inbox = build_inbox(db, user_id)
    items = []

    if inbox["failed"]:
        items.append(
            {
                "key": "failed",
                "title": f"{len(inbox['failed'])} underlag kunde inte läsas",
                "link": "/review",
            }
        )

    if inbox["needs_review"]:
        items.append(
            {
                "key": "review",
                "title": f"{len(inbox['needs_review'])} underlag behöver granskas",
                "link": "/review",
            }
        )

    if inbox["ready"]:
        items.append(
            {
                "key": "ready",
                "title": f"{len(inbox['ready'])} säkra köp är redo att bokföras",
                "link": "/review",
            }
        )

    limit = today - timedelta(days=MISSING_RECEIPT_AFTER_DAYS)

    missing = [
        row
        for row in inbox["bank_without_document"]
        if (d := parse_date_or_none(row["date"])) is not None and d <= limit
    ]

    # Äldst först, så att det som riskerar att glömmas syns
    for row in missing[:MAX_MISSING_SHOWN]:
        items.append(
            {
                "key": f"missing-{row['id']}",
                "title": f"Inget kvitto för {kr(row['amount'])} hos {row['description']} den {row['date']}",
                "link": "/review",
            }
        )

    if len(missing) > MAX_MISSING_SHOWN:
        items.append(
            {
                "key": "missing-more",
                "title": f"Ytterligare {len(missing) - MAX_MISSING_SHOWN} köp saknar kvitto",
                "link": "/review",
            }
        )

    latest = (
        db.query(TransactionDB.date)
        .join(StatementDB, TransactionDB.statement_id == StatementDB.id)
        .filter(StatementDB.user_id == user_id)
        .order_by(TransactionDB.date.desc())
        .first()
    )

    latest_date = parse_date_or_none(latest[0]) if latest else None

    if latest_date is not None and today - latest_date > timedelta(days=STATEMENT_AFTER_DAYS):
        items.append(
            {
                "key": "statement",
                "title": f"Ladda upp ett nytt kontoutdrag. Senaste bankraden är från {latest_date}",
                "link": "/transactions",
            }
        )

    items += deadline_notifications(db, user_id, today)

    since = datetime.combine(today - timedelta(days=7), datetime.min.time())

    auto_booked = (
        db.query(JournalEntryDB)
        .filter(
            JournalEntryDB.user_id == user_id,
            JournalEntryDB.auto_booked.is_(True),
            JournalEntryDB.approved_at >= since,
        )
        .count()
    )

    if auto_booked:
        items.append(
            {
                "key": "auto-booked",
                "title": f"Nexvio har bokfört {auto_booked} köp automatiskt den senaste veckan",
                "link": "/journals",
            }
        )

    return items
