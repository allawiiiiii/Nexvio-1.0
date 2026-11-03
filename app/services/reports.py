"""
Resultat- och balansräkning, räknade från bokförda verifikationer och ingående
balanser. Grupperingen följer BAS-kontoplanen och uppställningen i K2.
"""

from collections import defaultdict
from datetime import date

from sqlalchemy.orm import Session

from app.models import AccountDB, JournalEntryDB, OpeningBalanceDB
from app.services.sie import BAS_ACCOUNT_NAMES
from app.services.vat import entry_date

INCOME_GROUPS = [
    ("net_sales", "Nettoomsättning", "3000", "3799"),
    ("other_income", "Övriga rörelseintäkter", "3800", "3999"),
    ("goods", "Varor och material", "4000", "4999"),
    ("external", "Övriga externa kostnader", "5000", "6999"),
    ("personnel", "Personalkostnader", "7000", "7699"),
    ("depreciation", "Avskrivningar", "7700", "7899"),
    ("other_costs", "Övriga rörelsekostnader", "7900", "7999"),
    ("financial", "Finansiella poster", "8000", "8799"),
    ("appropriations", "Bokslutsdispositioner", "8800", "8899"),
    ("tax", "Skatt", "8900", "8989"),
]

ASSET_GROUPS = [
    ("intangible", "Immateriella anläggningstillgångar", "1000", "1099"),
    ("tangible", "Materiella anläggningstillgångar", "1100", "1299"),
    ("financial_assets", "Finansiella anläggningstillgångar", "1300", "1399"),
    ("inventory", "Varulager", "1400", "1499"),
    ("receivables", "Kortfristiga fordringar", "1500", "1799"),
    ("short_investments", "Kortfristiga placeringar", "1800", "1899"),
    ("cash", "Kassa och bank", "1900", "1999"),
]

EQUITY_AND_LIABILITY_GROUPS = [
    ("equity", "Eget kapital", "2000", "2099"),
    ("untaxed", "Obeskattade reserver", "2100", "2199"),
    ("provisions", "Avsättningar", "2200", "2299"),
    ("long_term", "Långfristiga skulder", "2300", "2399"),
    ("short_term", "Kortfristiga skulder", "2400", "2999"),
]


def account_names(db: Session, user_id: int) -> dict[str, str]:
    names = dict(BAS_ACCOUNT_NAMES)

    for account in db.query(AccountDB).filter(AccountDB.user_id == user_id):
        names[account.number] = account.name

    return names


def booked_entries(db: Session, user_id: int) -> list[tuple[JournalEntryDB, date]]:
    entries = db.query(JournalEntryDB).filter(
        JournalEntryDB.user_id == user_id,
        JournalEntryDB.status == "approved",
    )

    dated = [(entry, entry_date(entry)) for entry in entries]

    return [(entry, d) for entry, d in dated if d is not None]


def movements(
    entries: list[tuple[JournalEntryDB, date]],
    start: date | None,
    end: date,
) -> dict[str, float]:
    """Debet minus kredit per konto under perioden."""
    totals: dict[str, float] = defaultdict(float)

    for entry, d in entries:
        if d > end or (start is not None and d < start):
            continue

        for line in entry.lines:
            totals[line.account] += line.debit - line.credit

    return totals


def drafts_in_period(db: Session, user_id: int, start: date | None, end: date) -> int:
    drafts = db.query(JournalEntryDB).filter(
        JournalEntryDB.user_id == user_id,
        JournalEntryDB.status == "draft",
    )

    count = 0

    for entry in drafts:
        d = entry_date(entry)

        if d is not None and d <= end and (start is None or d >= start):
            count += 1

    return count


def build_group(key, label, first, last, totals, names, sign) -> dict:
    rows = [
        {
            "account": account,
            "name": names.get(account, f"Konto {account}"),
            "amount": round(amount * sign, 2),
        }
        for account, amount in sorted(totals.items())
        if first <= account <= last and abs(amount) >= 0.005
    ]

    return {
        "key": key,
        "label": label,
        "rows": rows,
        "total": round(sum(row["amount"] for row in rows), 2),
    }


def build_income_statement(db: Session, user_id: int, start: date, end: date) -> dict:
    totals = movements(booked_entries(db, user_id), start, end)
    names = account_names(db, user_id)

    # Intäkter visas som plus och kostnader som minus, så att allt kan summeras
    groups = [
        build_group(key, label, first, last, totals, names, -1)
        for key, label, first, last in INCOME_GROUPS
    ]

    by_key = {group["key"]: group["total"] for group in groups}

    operating = sum(
        by_key[key]
        for key in ("net_sales", "other_income", "goods", "external", "personnel", "depreciation", "other_costs")
    )
    after_financial = operating + by_key["financial"]
    before_tax = after_financial + by_key["appropriations"]
    result = before_tax + by_key["tax"]

    return {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "groups": groups,
        "operating_result": round(operating, 2),
        "result_after_financial": round(after_financial, 2),
        "result_before_tax": round(before_tax, 2),
        "result": round(result, 2),
        "drafts_in_period": drafts_in_period(db, user_id, start, end),
    }


def fiscal_base(db: Session, user_id: int, as_of: date) -> tuple[date | None, dict[str, float], date]:
    """
    Senaste ingående balans på eller före datumet, och räkenskapsårets början.
    Bolag utan importerade balanser antas ha kalenderår.
    """
    balances = (
        db.query(OpeningBalanceDB)
        .filter(
            OpeningBalanceDB.user_id == user_id,
            OpeningBalanceDB.year_start <= as_of.isoformat(),
        )
        .all()
    )

    if not balances:
        return None, {}, date(as_of.year, 1, 1)

    latest = max(balance.year_start for balance in balances)
    rows = [balance for balance in balances if balance.year_start == latest]
    start = date.fromisoformat(latest)
    year_end = date.fromisoformat(rows[0].year_end)

    fiscal_start = start if as_of <= year_end else date(as_of.year, start.month, start.day)

    if fiscal_start > as_of:
        fiscal_start = date(as_of.year - 1, start.month, start.day)

    return start, {row.account: row.amount for row in rows}, fiscal_start


def build_balance_sheet(db: Session, user_id: int, as_of: date) -> dict:
    base_start, opening, fiscal_start = fiscal_base(db, user_id, as_of)
    entries = booked_entries(db, user_id)
    moved = movements(entries, base_start, as_of)
    names = account_names(db, user_id)

    balances: dict[str, float] = defaultdict(float)

    for account, amount in opening.items():
        if "1000" <= account <= "2999":
            balances[account] += amount

    for account, amount in moved.items():
        if "1000" <= account <= "2999":
            balances[account] += amount

    assets = [
        build_group(key, label, first, last, balances, names, 1)
        for key, label, first, last in ASSET_GROUPS
    ]

    # Eget kapital och skulder är kreditkonton och visas som plus
    equity_and_liabilities = [
        build_group(key, label, first, last, balances, names, -1)
        for key, label, first, last in EQUITY_AND_LIABILITY_GROUPS
    ]

    def result_since(start: date | None, end: date) -> float:
        period = movements(entries, start, end)
        return -sum(amount for account, amount in period.items() if "3000" <= account <= "8999")

    year_result = result_since(fiscal_start, as_of)
    earlier_result = result_since(base_start, as_of) - year_result

    total_assets = round(sum(group["total"] for group in assets), 2)
    total_equity_and_liabilities = round(
        sum(group["total"] for group in equity_and_liabilities) + year_result + earlier_result,
        2,
    )

    return {
        "as_of": as_of.isoformat(),
        "assets": assets,
        "total_assets": total_assets,
        "equity_and_liabilities": equity_and_liabilities,
        "year_result": round(year_result, 2),
        "earlier_result": round(earlier_result, 2),
        "total_equity_and_liabilities": total_equity_and_liabilities,
        "difference": round(total_assets - total_equity_and_liabilities, 2),
        "drafts_in_period": drafts_in_period(db, user_id, None, as_of),
    }
