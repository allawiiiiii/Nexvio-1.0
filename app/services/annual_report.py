"""
Utkast till årsredovisning enligt K2 och underlag till inkomstdeklarationen.
Siffrorna kommer från bokföringen. Utkastet ska kontrolleras mot årsredovisnings-
lagen och BFNAR 2016:10 och är inte en inlämnad handling.
"""

from datetime import date

from sqlalchemy.orm import Session

from app.models import AnnualReportDB, CompanyDB
from app.services.bookkeeping import BookkeepingError
from app.services.reports import booked_entries, build_balance_sheet, build_income_statement, movements
from app.services.year_end import NON_DEDUCTIBLE_ACCOUNTS, STEPS, done_steps

ASSET_ACCOUNT = "1220"
ACCUMULATED_ACCOUNT = "1229"
TAX_ACCOUNT = "8910"

ACCOUNTING_PRINCIPLES = (
    "Årsredovisningen har upprättats enligt årsredovisningslagen och Bokföringsnämndens "
    "allmänna råd BFNAR 2016:10 Årsredovisning i mindre företag (K2). Fordringar har tagits "
    "upp till det belopp som de beräknas inflyta med, och övriga tillgångar och skulder till "
    "anskaffningsvärde om inget annat anges. Materiella anläggningstillgångar skrivs av "
    "linjärt över fem år."
)


def details_for(db: Session, user_id: int, year: int) -> AnnualReportDB | None:
    return (
        db.query(AnnualReportDB)
        .filter(AnnualReportDB.user_id == user_id, AnnualReportDB.year == year)
        .first()
    )


def save_details(db: Session, user_id: int, year: int, data: dict) -> None:
    if (data.get("dividend") or 0) < 0:
        raise BookkeepingError("Utdelningen kan inte vara negativ.")

    details = details_for(db, user_id, year)

    if details is None:
        details = AnnualReportDB(user_id=user_id, year=year)
        db.add(details)

    details.business = data.get("business")
    details.events = data.get("events")
    details.other_notes = data.get("other_notes")
    details.employees = data.get("employees")
    details.previous_employees = data.get("previous_employees")
    details.dividend = round(data.get("dividend") or 0, 2)

    db.commit()


def balance_of(sheet: dict, account: str) -> float:
    groups = sheet["assets"] + sheet["equity_and_liabilities"]

    return round(
        sum(row["amount"] for group in groups for row in group["rows"] if row["account"] == account),
        2,
    )


def group_total(groups: list[dict], key: str) -> float:
    return next((group["total"] for group in groups if group["key"] == key), 0.0)


def equity_split(sheet: dict, year_result: float) -> dict:
    """
    Fritt eget kapital räknas fram som allt på 209x plus resultat som inte är
    överfört, så att uppdelningen stämmer före och efter bokslutet.
    """
    equity_rows = next(
        (group["rows"] for group in sheet["equity_and_liabilities"] if group["key"] == "equity"),
        [],
    )

    restricted = round(sum(row["amount"] for row in equity_rows if row["account"] < "2090"), 2)
    free_accounts = round(sum(row["amount"] for row in equity_rows if row["account"] >= "2090"), 2)

    free = round(free_accounts + sheet["year_result"] + sheet["earlier_result"], 2)

    return {
        "restricted": restricted,
        "retained": round(free - year_result, 2),
        "year_result": year_result,
        "free": free,
        "total": round(restricted + free, 2),
    }


def year_figures(db: Session, user_id: int, year: int) -> dict:
    statement = build_income_statement(db, user_id, date(year, 1, 1), date(year, 12, 31))
    sheet = build_balance_sheet(db, user_id, date(year, 12, 31))
    equity = equity_split(sheet, statement["result"])

    groups = statement["groups"]
    liabilities = sheet["equity_and_liabilities"]
    untaxed = group_total(liabilities, "untaxed")

    return {
        "income": {
            "net_sales": group_total(groups, "net_sales"),
            "other_income": group_total(groups, "other_income"),
            "goods": group_total(groups, "goods"),
            "external": group_total(groups, "external"),
            "personnel": group_total(groups, "personnel"),
            "depreciation": group_total(groups, "depreciation"),
            "other_costs": group_total(groups, "other_costs"),
            "operating_result": statement["operating_result"],
            "financial": group_total(groups, "financial"),
            "result_after_financial": statement["result_after_financial"],
            "appropriations": group_total(groups, "appropriations"),
            "result_before_tax": statement["result_before_tax"],
            "tax": group_total(groups, "tax"),
            "result": statement["result"],
        },
        "balance": {
            "intangible": group_total(sheet["assets"], "intangible"),
            "tangible": group_total(sheet["assets"], "tangible"),
            "financial_assets": group_total(sheet["assets"], "financial_assets"),
            "inventory": group_total(sheet["assets"], "inventory"),
            "receivables": group_total(sheet["assets"], "receivables"),
            "short_investments": group_total(sheet["assets"], "short_investments"),
            "cash": group_total(sheet["assets"], "cash"),
            "total_assets": sheet["total_assets"],
            "equity": equity,
            "untaxed": untaxed,
            "provisions": group_total(liabilities, "provisions"),
            "long_term": group_total(liabilities, "long_term"),
            "short_term": group_total(liabilities, "short_term"),
            "total_equity_and_liabilities": sheet["total_equity_and_liabilities"],
            "difference": sheet["difference"],
        },
        "asset_values": {
            "cost": balance_of(sheet, ASSET_ACCOUNT),
            # Kontot är ett minuskonto och visas som positiv ackumulerad avskrivning
            "accumulated": -balance_of(sheet, ACCUMULATED_ACCOUNT),
        },
        # Eget kapital plus den del av obeskattade reserver som inte är skatt
        "solidity": (
            round((equity["total"] + untaxed * 0.794) / sheet["total_assets"] * 100, 1)
            if sheet["total_assets"] > 0
            else None
        ),
    }


def tax_basis(db: Session, user_id: int, year: int) -> dict:
    """Det som behövs för att fylla i INK2. Inte en färdig deklaration."""
    moved = movements(booked_entries(db, user_id), date(year, 1, 1), date(year, 12, 31))
    statement = build_income_statement(db, user_id, date(year, 1, 1), date(year, 12, 31))

    non_deductible = round(sum(moved.get(account, 0) for account in NON_DEDUCTIBLE_ACCOUNTS), 2)

    return {
        "result_before_tax": statement["result_before_tax"],
        "non_deductible": non_deductible,
        "before_other_adjustments": round(statement["result_before_tax"] + non_deductible, 2),
        "booked_tax": round(moved.get(TAX_ACCOUNT, 0), 2),
        "result": statement["result"],
    }


def build_annual_report(db: Session, user_id: int, year: int) -> dict:
    company = db.query(CompanyDB).filter(CompanyDB.user_id == user_id).first()
    details = details_for(db, user_id, year)
    current = year_figures(db, user_id, year)
    previous = year_figures(db, user_id, year - 1)

    dividend = details.dividend if details else 0
    free = current["balance"]["equity"]["free"]
    done = done_steps(db, user_id, year)

    warnings = []

    if "result" not in done:
        warnings.append("Bokslutet är inte klart. Siffrorna kan ändras.")

    if company is None or not company.org_number:
        warnings.append("Organisationsnummer saknas under Inställningar.")

    if abs(current["balance"]["difference"]) >= 0.01:
        warnings.append("Balansräkningen går inte ihop.")

    if dividend > free:
        warnings.append("Utdelningen är större än det fria egna kapitalet.")

    if details is None or not details.business:
        warnings.append("Beskriv verksamheten i förvaltningsberättelsen.")

    if details is None or details.employees is None:
        warnings.append("Ange medelantalet anställda.")

    return {
        "year": year,
        "company": {
            "name": company.name if company else None,
            "org_number": company.org_number if company else None,
            "registered_office": company.registered_office if company else None,
        },
        "details": {
            "business": details.business if details else None,
            "events": details.events if details else None,
            "other_notes": details.other_notes if details else None,
            "employees": details.employees if details else None,
            "previous_employees": details.previous_employees if details else None,
            "dividend": dividend,
        },
        "current": current,
        "previous": previous,
        "disposition": {
            "retained": current["balance"]["equity"]["retained"],
            "year_result": current["income"]["result"],
            "available": free,
            "dividend": dividend,
            "carried_forward": round(free - dividend, 2),
        },
        "principles": ACCOUNTING_PRINCIPLES,
        "tax_basis": tax_basis(db, user_id, year),
        "steps_done": [step for step in STEPS if step in done],
        "warnings": warnings,
    }
