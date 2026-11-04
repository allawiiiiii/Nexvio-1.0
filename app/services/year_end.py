"""
Bokslut för ett aktiebolag med kalenderår. Stegen bokförs i ordning och kan
ångras baklänges med rättelser, så att inget raderas.

    inventory     Lagrets värde på balansdagen
    depreciation  Avskrivningar enligt anläggningsregistret
    accruals      Förutbetalda och upplupna poster, återförs nästa år
    tax           Beräknad bolagsskatt
    result        Årets resultat förs till eget kapital

Beräkningen är ett förslag. Skattemässiga justeringar utöver ej avdragsgill
representation och kostnader anges av användaren.
"""

import math
from datetime import date

from sqlalchemy.orm import Session

from app.models import FixedAssetDB, JournalEntryDB, JournalLineDB
from app.services.bookkeeping import (
    BookkeepingError,
    book_new_entry,
    correct_journal_entry,
    parse_booking_date,
)
from app.services.closing import build_period_check
from app.services.reports import booked_entries, build_balance_sheet, build_income_statement, movements

CORPORATE_TAX_RATE = 0.206

STEPS = ("inventory", "depreciation", "accruals", "tax", "result")

STOCK_ACCOUNT = "1460"
STOCK_CHANGE_ACCOUNT = "4960"
ASSET_ACCUMULATED_ACCOUNT = "1229"
DEPRECIATION_ACCOUNT = "7832"
PREPAID_ACCOUNT = "1790"
ACCRUED_ACCOUNT = "2990"
TAX_ACCOUNT = "8910"
TAX_DEBT_ACCOUNT = "2512"
RESULT_ACCOUNT = "8999"
EQUITY_RESULT_ACCOUNT = "2099"

# Kostnader som bokförs på egna konton för att de inte är avdragsgilla
NON_DEDUCTIBLE_ACCOUNTS = ("6072", "6992")


def closing_entries(db: Session, user_id: int, year: int, step: str | None = None) -> list[JournalEntryDB]:
    """Bokslutsverifikationer som inte är ångrade."""
    query = db.query(JournalEntryDB).filter(
        JournalEntryDB.user_id == user_id,
        JournalEntryDB.closing_year == year,
    )

    if step is not None:
        query = query.filter(JournalEntryDB.closing_step == step)

    return [entry for entry in query if not entry.corrections]


def done_steps(db: Session, user_id: int, year: int) -> set[str]:
    return {entry.closing_step for entry in closing_entries(db, user_id, year)}


def require_next(db: Session, user_id: int, year: int, step: str) -> None:
    """Senare steg bygger på tidigare, så ett steg kan inte göras om efter dem."""
    done = done_steps(db, user_id, year)

    if step in done:
        raise BookkeepingError("Steget är redan bokfört. Ångra det för att göra om det.")

    later = STEPS[STEPS.index(step) + 1 :]

    if any(name in done for name in later):
        raise BookkeepingError("Ett senare steg är redan bokfört. Ångra det först.")


def book_step(
    db: Session,
    user_id: int,
    year: int,
    step: str,
    booking_date: str,
    text: str,
    lines: list[JournalLineDB],
) -> JournalEntryDB:
    entry = book_new_entry(db, user_id, "closing", booking_date, text, lines)
    entry.closing_year = year
    entry.closing_step = step

    return entry


def line(account: str, description: str, debit: float = 0, credit: float = 0) -> JournalLineDB:
    return JournalLineDB(account=account, description=description, debit=debit, credit=credit)


def year_end_date(year: int) -> str:
    return date(year, 12, 31).isoformat()


# --------- Lager ---------


def book_inventory(db: Session, user_id: int, year: int, value: float) -> None:
    require_next(db, user_id, year, "inventory")

    if value < 0:
        raise BookkeepingError("Lagrets värde kan inte vara negativt.")

    sheet = build_balance_sheet(db, user_id, date(year, 12, 31))
    booked = sum(
        row["amount"]
        for group in sheet["assets"]
        for row in group["rows"]
        if row["account"] == STOCK_ACCOUNT
    )
    change = round(value - booked, 2)

    if change == 0:
        raise BookkeepingError("Lagret i bokföringen har redan det värdet.")

    text = f"Lagerförändring {year}"

    lines = (
        [line(STOCK_ACCOUNT, text, debit=change), line(STOCK_CHANGE_ACCOUNT, text, credit=change)]
        if change > 0
        else [line(STOCK_CHANGE_ACCOUNT, text, debit=-change), line(STOCK_ACCOUNT, text, credit=-change)]
    )

    book_step(db, user_id, year, "inventory", year_end_date(year), text, lines)
    db.commit()


# --------- Avskrivningar ---------


def months_owned_before(asset: FixedAssetDB, year: int) -> int:
    acquired = date.fromisoformat(asset.acquired_on)

    return max(0, (year - acquired.year) * 12 - (acquired.month - 1))


def depreciation_for_year(asset: FixedAssetDB, year: int) -> float:
    """Linjärt per månad, från och med anskaffningsmånaden."""
    acquired = date.fromisoformat(asset.acquired_on)

    if acquired.year > year:
        return 0.0

    total_months = asset.useful_years * 12
    before = min(months_owned_before(asset, year), total_months)
    after = min(months_owned_before(asset, year + 1), total_months)

    per_month = asset.cost / total_months

    # Räknas som skillnad i ackumulerat, så att öresavrundning inte växer
    return round(round(after * per_month, 2) - round(before * per_month, 2), 2)


def book_depreciation(db: Session, user_id: int, year: int) -> None:
    require_next(db, user_id, year, "depreciation")

    assets = db.query(FixedAssetDB).filter(FixedAssetDB.user_id == user_id).all()
    rows = [(asset, depreciation_for_year(asset, year)) for asset in assets]
    rows = [(asset, amount) for asset, amount in rows if amount > 0]

    if not rows:
        raise BookkeepingError("Det finns inget att skriva av för året.")

    lines = []

    for asset, amount in rows:
        lines += [
            line(DEPRECIATION_ACCOUNT, asset.name, debit=amount),
            line(ASSET_ACCUMULATED_ACCOUNT, asset.name, credit=amount),
        ]

    book_step(db, user_id, year, "depreciation", year_end_date(year), f"Avskrivningar {year}", lines)
    db.commit()


# --------- Periodiseringar ---------


def book_accruals(db: Session, user_id: int, year: int, items: list[dict]) -> None:
    """
    prepaid: betalt i år men hör till nästa år.
    accrued: hör till i år men betalas eller faktureras nästa år.
    Allt återförs första dagen nästa år, så att kostnaden hamnar rätt då.
    """
    require_next(db, user_id, year, "accruals")

    if not items:
        raise BookkeepingError("Lägg till minst en post.")

    closing_lines, reversal_lines = [], []

    for item in items:
        account = str(item["account"]).strip()
        amount = round(float(item["amount"]), 2)
        text = str(item["description"]).strip()

        if amount <= 0:
            raise BookkeepingError("Beloppen måste vara större än noll.")

        if not (account.isdigit() and len(account) == 4 and account[0] in "345678"):
            raise BookkeepingError(f"Ogiltigt resultatkonto: {account or '(tomt)'}.")

        if not text:
            raise BookkeepingError("Beskriv varje post.")

        if item["kind"] == "prepaid":
            closing_lines += [line(PREPAID_ACCOUNT, text, debit=amount), line(account, text, credit=amount)]
            reversal_lines += [line(account, text, debit=amount), line(PREPAID_ACCOUNT, text, credit=amount)]
        elif item["kind"] == "accrued":
            closing_lines += [line(account, text, debit=amount), line(ACCRUED_ACCOUNT, text, credit=amount)]
            reversal_lines += [line(ACCRUED_ACCOUNT, text, debit=amount), line(account, text, credit=amount)]
        else:
            raise BookkeepingError("Välj typ av periodisering.")

    book_step(db, user_id, year, "accruals", year_end_date(year), f"Periodiseringar {year}", closing_lines)
    book_step(
        db,
        user_id,
        year,
        "accruals",
        date(year + 1, 1, 1).isoformat(),
        f"Återföring av periodiseringar {year}",
        reversal_lines,
    )
    db.commit()


# --------- Skatt ---------


def tax_calculation(db: Session, user_id: int, year: int, adjustment: float = 0) -> dict:
    start, end = date(year, 1, 1), date(year, 12, 31)

    statement = build_income_statement(db, user_id, start, end)
    moved = movements(booked_entries(db, user_id), start, end)

    non_deductible = round(sum(moved.get(account, 0) for account in NON_DEDUCTIBLE_ACCOUNTS), 2)
    taxable = round(statement["result_before_tax"] + non_deductible + adjustment, 2)

    # Överskottet avrundas nedåt till helt hundratal
    rounded = max(0, math.floor(taxable / 100) * 100)

    return {
        "result_before_tax": statement["result_before_tax"],
        "non_deductible": non_deductible,
        "adjustment": round(adjustment, 2),
        "taxable": taxable,
        "rounded": rounded,
        "rate": CORPORATE_TAX_RATE,
        "tax": round(rounded * CORPORATE_TAX_RATE, 0),
    }


def book_tax(db: Session, user_id: int, year: int, adjustment: float) -> None:
    require_next(db, user_id, year, "tax")

    tax = tax_calculation(db, user_id, year, adjustment)["tax"]

    if tax <= 0:
        raise BookkeepingError("Ingen skatt att bokföra. Gå vidare till nästa steg.")

    text = f"Beräknad bolagsskatt {year}"

    book_step(
        db,
        user_id,
        year,
        "tax",
        year_end_date(year),
        text,
        [line(TAX_ACCOUNT, text, debit=tax), line(TAX_DEBT_ACCOUNT, text, credit=tax)],
    )
    db.commit()


# --------- Årets resultat ---------


def book_result(db: Session, user_id: int, year: int) -> None:
    require_next(db, user_id, year, "result")

    result = build_income_statement(db, user_id, date(year, 1, 1), date(year, 12, 31))["result"]

    if result == 0:
        raise BookkeepingError("Årets resultat är noll.")

    text = f"Årets resultat {year}"
    amount = abs(result)

    lines = (
        [line(RESULT_ACCOUNT, text, debit=amount), line(EQUITY_RESULT_ACCOUNT, text, credit=amount)]
        if result > 0
        else [line(EQUITY_RESULT_ACCOUNT, text, debit=amount), line(RESULT_ACCOUNT, text, credit=amount)]
    )

    book_step(db, user_id, year, "result", year_end_date(year), text, lines)
    db.commit()


# --------- Ångra ---------


def undo_step(db: Session, user_id: int, year: int, step: str, booking_date: str) -> None:
    if step not in STEPS:
        raise BookkeepingError("Okänt steg.")

    done = done_steps(db, user_id, year)

    if any(name in done for name in STEPS[STEPS.index(step) + 1 :]):
        raise BookkeepingError("Ett senare steg är bokfört. Ångra det först.")

    entries = closing_entries(db, user_id, year, step)

    if not entries:
        raise BookkeepingError("Steget är inte bokfört.")

    day = parse_booking_date(booking_date)

    for entry in entries:
        correct_journal_entry(db, entry, max(day, entry.entry_date))


# --------- Läget ---------


def build_status(db: Session, user_id: int, year: int) -> dict:
    start, end = date(year, 1, 1), date(year, 12, 31)
    assets = db.query(FixedAssetDB).filter(FixedAssetDB.user_id == user_id).all()
    statement = build_income_statement(db, user_id, start, end)
    sheet = build_balance_sheet(db, user_id, end)

    stock = sum(
        row["amount"]
        for group in sheet["assets"]
        for row in group["rows"]
        if row["account"] == STOCK_ACCOUNT
    )

    return {
        "year": year,
        "done": sorted(done_steps(db, user_id, year), key=STEPS.index),
        "check": build_period_check(db, user_id, start, end),
        "stock": round(stock, 2),
        "assets": [
            {
                "id": asset.id,
                "name": asset.name,
                "acquired_on": asset.acquired_on,
                "cost": asset.cost,
                "useful_years": asset.useful_years,
                "depreciation": depreciation_for_year(asset, year),
            }
            for asset in assets
        ],
        "tax": tax_calculation(db, user_id, year),
        "result": statement["result"],
        "difference": sheet["difference"],
    }
