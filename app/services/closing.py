"""
Kontroll av en period före momsdeklaration eller bokslut, och de datum som
företaget har att passa. Kontrollerna hittar sådant som ser fel ut; de ersätter
inte företagarens egen granskning.
"""

from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.models import InvoiceDB, JournalEntryDB, StatementDB, TransactionDB, UserDB
from app.services.documents import build_inbox
from app.services.reports import build_balance_sheet
from app.services.vat import build_vat_report, entry_date, parse_date_or_none

BANK_ACCOUNT = "1930"
RECEIVABLES_ACCOUNT = "1510"
SUPPLIER_DEBT_ACCOUNT = "2440"

# Ett öre kan skilja på grund av avrundning
TOLERANCE = 0.01


def kr(amount: float) -> str:
    return f"{amount:,.2f}".replace(",", " ").replace(".", ",") + " kr"


def in_period(value: str | None, start: date, end: date) -> bool:
    d = parse_date_or_none(value)

    return d is not None and start <= d <= end


def account_balance(sheet: dict, account: str) -> float:
    groups = sheet["assets"] + sheet["equity_and_liabilities"]

    return round(
        sum(row["amount"] for group in groups for row in group["rows"] if row["account"] == account),
        2,
    )


def check(key: str, status: str, title: str, detail: str | None = None, link: str | None = None) -> dict:
    return {"key": key, "status": status, "title": title, "detail": detail, "link": link}


def bank_check(db: Session, user_id: int, sheet: dict, start: date, end: date) -> dict:
    """Jämför saldot i bokföringen med sista saldot i kontoutdragen."""
    latest = (
        db.query(TransactionDB)
        .join(StatementDB, TransactionDB.statement_id == StatementDB.id)
        .filter(
            StatementDB.user_id == user_id,
            TransactionDB.date <= end.isoformat(),
        )
        .order_by(TransactionDB.date.desc(), TransactionDB.id.desc())
        .first()
    )

    if latest is None:
        return check(
            "bank",
            "warn",
            "Banken kan inte stämmas av",
            "Ladda upp kontoutdrag för perioden.",
            "/transactions",
        )

    latest_date = parse_date_or_none(latest.date)

    if latest_date is not None and latest_date < start:
        return check(
            "bank",
            "warn",
            "Kontoutdrag saknas för perioden",
            f"Senaste bankraden är från {latest.date}.",
            "/transactions",
        )

    booked = account_balance(sheet, BANK_ACCOUNT)

    # Ett utdrag utan saldokolumn kan inte stämmas av automatiskt
    if latest.balance is None:
        return check(
            "bank",
            "warn",
            "Jämför saldot med din bank",
            f"Kontoutdraget visar inget saldo. Bokföringen visar {kr(booked)} på konto "
            f"{BANK_ACCOUNT} den {end}, och det ska stämma med banken.",
            "/transactions",
        )

    difference = round(booked - latest.balance, 2)

    if abs(difference) <= TOLERANCE:
        return check("bank", "ok", f"Banken stämmer: {kr(booked)}")

    return check(
        "bank",
        "fail",
        f"Banken skiljer {kr(abs(difference))}",
        f"Bokföringen visar {kr(booked)} och banken {kr(latest.balance)} den {latest.date}. "
        "Kontrollera bankrader utan underlag och ingående balanser.",
        "/review",
    )


def open_invoices_check(db: Session, user_id: int, sheet: dict, end: date) -> list[dict]:
    """Jämför obetalda fakturor från Nexvio med kund- och leverantörskontona."""
    invoices = db.query(InvoiceDB).filter(
        InvoiceDB.user_id == user_id,
        InvoiceDB.paid.is_(False),
        InvoiceDB.source == "nexvio",
        InvoiceDB.invoice_date <= end.isoformat(),
    )

    def booked(invoice: InvoiceDB, kind: str) -> bool:
        return any(e.kind == kind and e.status == "approved" for e in invoice.journal_entries)

    open_sales = round(
        sum(i.total_amount for i in invoices if i.doc_type == "sales_invoice" and booked(i, "sale")),
        2,
    )
    open_purchases = round(
        sum(i.total_amount for i in invoices if i.doc_type == "invoice" and booked(i, "purchase")),
        2,
    )

    rows = []

    for key, title, account, expected, link in (
        ("receivables", "Kundfordringar", RECEIVABLES_ACCOUNT, open_sales, "/sales-invoices"),
        ("payables", "Leverantörsskulder", SUPPLIER_DEBT_ACCOUNT, open_purchases, "/invoices"),
    ):
        balance = account_balance(sheet, account)

        if abs(balance - expected) <= TOLERANCE:
            rows.append(check(key, "ok", f"{title} stämmer: {kr(balance)}"))
        else:
            rows.append(
                check(
                    key,
                    "warn",
                    f"{title} skiljer {kr(abs(balance - expected))}",
                    f"Kontot {account} visar {kr(balance)} och obetalda fakturor i Nexvio {kr(expected)}. "
                    "Det kan bero på ingående balanser eller betalningar som saknas.",
                    link,
                )
            )

    return rows


def build_period_check(db: Session, user_id: int, start: date, end: date) -> dict:
    inbox = build_inbox(db, user_id)
    sheet = build_balance_sheet(db, user_id, end)
    vat = build_vat_report(db, user_id, start, end)
    checks = []

    if vat["drafts_in_period"]:
        checks.append(
            check(
                "drafts",
                "fail",
                f"{vat['drafts_in_period']} förslag är inte bokförda",
                "De ingår inte i momsen eller rapporterna.",
                "/review",
            )
        )
    else:
        checks.append(check("drafts", "ok", "Alla förslag i perioden är bokförda"))

    pending = [
        row
        for row in inbox["processing"] + inbox["failed"] + inbox["needs_review"] + inbox["ready"]
        if row["date"] is None or in_period(row["date"], start, end)
    ]

    if pending:
        checks.append(
            check(
                "documents",
                "fail",
                f"{len(pending)} underlag väntar på dig",
                "Underlag utan datum räknas med, eftersom de kan höra till perioden.",
                "/review",
            )
        )
    else:
        checks.append(check("documents", "ok", "Inga underlag väntar"))

    if vat["undated_entries"]:
        checks.append(
            check(
                "undated",
                "fail",
                f"{vat['undated_entries']} verifikationer saknar datum",
                "De hamnar inte i någon period.",
                "/journals",
            )
        )

    missing = [row for row in inbox["bank_without_document"] if in_period(row["date"], start, end)]

    if missing:
        total = sum(abs(row["amount"]) for row in missing)
        checks.append(
            check(
                "missing",
                "fail",
                f"{len(missing)} betalningar saknar underlag, {kr(total)}",
                "Varje affärshändelse ska ha ett underlag.",
                "/review",
            )
        )
    else:
        checks.append(check("missing", "ok", "Alla betalningar i perioden har underlag"))

    unmatched_in = (
        db.query(TransactionDB)
        .join(StatementDB, TransactionDB.statement_id == StatementDB.id)
        .filter(
            StatementDB.user_id == user_id,
            TransactionDB.status == "unmatched",
            TransactionDB.amount > 0,
            TransactionDB.date >= start.isoformat(),
            TransactionDB.date <= end.isoformat(),
        )
        .count()
    )

    if unmatched_in:
        checks.append(
            check(
                "incoming",
                "warn",
                f"{unmatched_in} inbetalningar är inte kopplade",
                "Koppla dem till kundfakturor eller bokför dem manuellt.",
                "/transactions",
            )
        )

    checks.append(bank_check(db, user_id, sheet, start, end))
    checks += open_invoices_check(db, user_id, sheet, end)

    if abs(sheet["difference"]) > TOLERANCE:
        checks.append(
            check(
                "balance",
                "fail",
                f"Balansräkningen skiljer {kr(abs(sheet['difference']))}",
                "Kontrollera de ingående balanserna.",
                "/reports",
            )
        )
    else:
        checks.append(check("balance", "ok", "Balansräkningen går ihop"))

    user = db.get(UserDB, user_id)

    return {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "checks": checks,
        "problems": sum(row["status"] == "fail" for row in checks),
        "warnings": sum(row["status"] == "warn" for row in checks),
        "net_vat": vat["net_vat"],
        "locked": bool(user and user.locked_through and user.locked_through >= end.isoformat()),
    }


# --------- Skattekalender ---------


def next_workday(day: date) -> date:
    """Infaller datumet på en helg flyttas det till måndag. Helgdagar räknas inte in."""
    while day.weekday() >= 5:
        day += timedelta(days=1)

    return day


def vat_deadline(year: int, quarter: int) -> date:
    """Kvartalsmoms: den 12:e andra månaden efter kvartalet, i augusti den 17:e."""
    month = quarter * 3 + 2
    due_year = year

    if month > 12:
        month -= 12
        due_year += 1

    return next_workday(date(due_year, month, 17 if month == 8 else 12))


def preliminary_tax_deadline(year: int, month: int) -> date:
    return next_workday(date(year, month, 17 if month in (1, 8) else 12))


def build_calendar(today: date, months: int = 12) -> list[dict]:
    """
    Datum för ett aktiebolag med kalenderår och kvartalsmoms, enligt
    huvudreglerna. Företagets besked från Skatteverket gäller före detta.
    """
    until = today + timedelta(days=months * 31)
    rows = []

    for year in range(today.year - 1, until.year + 1):
        for quarter in (1, 2, 3, 4):
            rows.append(
                {
                    "date": vat_deadline(year, quarter),
                    "title": f"Moms för kvartal {quarter} {year}",
                    "detail": "Lämna momsdeklarationen och betala.",
                    "link": "/closing",
                }
            )

        rows.append(
            {
                "date": next_workday(date(year + 1, 6, 30)),
                "title": f"Bolagsstämma för {year}",
                "detail": "Ägarna ska godkänna årsredovisningen.",
                "link": None,
            }
        )
        rows.append(
            {
                "date": next_workday(date(year + 1, 7, 31)),
                "title": f"Årsredovisning för {year}",
                "detail": "Skickas till Bolagsverket.",
                "link": None,
            }
        )
        rows.append(
            {
                "date": next_workday(date(year + 1, 8, 1)),
                "title": f"Inkomstdeklaration (INK2) för {year}",
                "detail": "Lämnas till Skatteverket.",
                "link": None,
            }
        )

        for month in range(1, 13):
            rows.append(
                {
                    "date": preliminary_tax_deadline(year, month),
                    "title": "Preliminärskatt",
                    "detail": "Betala till skattekontot, om bolaget har debiterad preliminärskatt.",
                    "link": None,
                }
            )

    upcoming = [row for row in rows if today <= row["date"] <= until]

    return [
        {**row, "date": row["date"].isoformat(), "days_left": (row["date"] - today).days}
        for row in sorted(upcoming, key=lambda r: (r["date"], r["title"]))
    ]


def deadline_notifications(db: Session, user_id: int, today: date) -> list[dict]:
    """Påminner bara företag som använder bokföringen, och bara om det stora."""
    has_entries = (
        db.query(JournalEntryDB.id).filter(JournalEntryDB.user_id == user_id).first() is not None
    )

    if not has_entries:
        return []

    return [
        {
            "key": f"deadline-{row['date']}-{row['title']}",
            "title": f"{row['title']}: senast {row['date']}",
            "link": row["link"] or "/closing",
        }
        for row in build_calendar(today, months=1)
        if row["days_left"] <= 14 and row["title"] != "Preliminärskatt"
    ]
