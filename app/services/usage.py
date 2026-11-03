"""
Räknar hur många AI-tokens varje konto använder per månad och stoppar nya
AI-anrop när paketets gräns är nådd.

Räkningen sker i ett eget databaspass, så att den sparas oavsett vad anroparen
sedan gör med sina egna ändringar.
"""

from datetime import datetime

from sqlalchemy.exc import IntegrityError

from app.config import FREE_MONTHLY_AI_TOKENS, PAID_MONTHLY_AI_TOKENS
from app.database import SessionLocal
from app.models import AiUsageDB, UserDB

PLAN_LIMITS = {
    "free": FREE_MONTHLY_AI_TOKENS,
    "paid": PAID_MONTHLY_AI_TOKENS,
}


class AiLimitReached(Exception):
    pass


def current_month() -> str:
    return datetime.utcnow().strftime("%Y-%m")


def usage_for(user_id: int) -> dict:
    db = SessionLocal()

    try:
        user = db.get(UserDB, user_id)
        plan = user.plan if user is not None else "free"

        row = (
            db.query(AiUsageDB)
            .filter(AiUsageDB.user_id == user_id, AiUsageDB.month == current_month())
            .first()
        )

        return {
            "plan": plan,
            "used": row.tokens if row is not None else 0,
            "limit": PLAN_LIMITS.get(plan, FREE_MONTHLY_AI_TOKENS),
        }
    finally:
        db.close()


def check_ai_quota(user_id: int) -> None:
    usage = usage_for(user_id)

    if usage["used"] >= usage["limit"]:
        package = "Gratispaketets AI-gräns" if usage["plan"] == "free" else "Månadens AI-gräns"

        raise AiLimitReached(
            f"{package} är nådd. Den återställs den 1:a nästa månad."
        )


def record_usage(user_id: int, response) -> None:
    """Ett fel i räkningen ska inte kasta bort ett svar som redan är betalt."""
    usage = getattr(response, "usage", None)
    tokens = getattr(usage, "total_tokens", 0) or 0

    if tokens <= 0:
        return

    db = SessionLocal()

    try:
        if not _add_tokens(db, user_id, tokens):
            db.add(AiUsageDB(user_id=user_id, month=current_month(), tokens=tokens))

            try:
                db.commit()
            except IntegrityError:
                # Ett annat jobb hann skapa månadens rad först
                db.rollback()
                _add_tokens(db, user_id, tokens)
    except Exception as error:
        db.rollback()
        print("AI usage could not be recorded:", error)
    finally:
        db.close()


def _add_tokens(db, user_id: int, tokens: int) -> bool:
    updated = (
        db.query(AiUsageDB)
        .filter(AiUsageDB.user_id == user_id, AiUsageDB.month == current_month())
        .update({AiUsageDB.tokens: AiUsageDB.tokens + tokens}, synchronize_session=False)
    )
    db.commit()

    return updated > 0
