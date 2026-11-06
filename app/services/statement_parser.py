import pdfplumber
import re
from collections import defaultdict
from sqlalchemy.orm import Session
from app.models import StatementDB, TransactionDB
from app.services.matching import fold


DATE = r"\d{4}-\d{2}-\d{2}"
AMOUNT = r"-?\d{1,3}(?: \d{3})*,\d{2}"

# Bokföringsdatum, ett eller två datum till, text, belopp och ibland saldo
ROW = re.compile(
    rf"^({DATE})\s+{DATE}(?:\s+{DATE})?\s+(.+?)\s+({AMOUNT})(?:\s+({AMOUNT}))?$"
)

HEADER = re.compile(r"datum.*belopp", re.IGNORECASE)
FOOTER = re.compile(r"^(sida\s+\d|summa\b|saldo\b)", re.IGNORECASE)


def to_float(value: str) -> float:
    return float(value.replace(" ", "").replace(",", "."))


def parse_page(text: str) -> list[dict]:
    """
    En lång text delas i PDF:en på raderna ovanför och under beloppet. Rader
    mellan två transaktioner delas därför lika mellan dem.
    """
    lines = [
        line.replace("\u00a0", " ").replace("\u2212", "-").strip()
        for line in text.splitlines()
    ]
    lines = [line for line in lines if line]

    header = next((i for i, line in enumerate(lines) if HEADER.search(line)), None)

    if header is not None:
        lines = lines[header + 1 :]

    rows, extra = [], []

    for line in lines:
        match = ROW.match(line)

        if match is None:
            if not FOOTER.match(line):
                extra.append(line)
            continue

        date, middle, amount, balance = match.groups()

        if rows:
            # Den tidigare raden får sin övre halva av mellanliggande text
            after = extra[: (len(extra) + 1) // 2]
            rows[-1]["after"] = after
            extra = extra[len(after) :]

        rows.append(
            {
                "date": date,
                "middle": middle,
                "amount": to_float(amount),
                "balance": to_float(balance) if balance else None,
                "before": extra if (header is not None or rows) else [],
                "after": [],
            }
        )
        extra = []

    # Texten delas lika ovanför och under, så bara en delad rad har text kvar efter sig
    if rows and rows[-1]["before"] and extra:
        rows[-1]["after"] = extra[:1]

    return [
        {
            "date": row["date"],
            "description": " ".join(row["before"] + row["after"] + [row["middle"]]),
            "amount": row["amount"],
            "balance": row["balance"],
        }
        for row in rows
    ]


def parse_transactions(text: str) -> list[dict]:
    transactions = []

    for page in text.split("\f"):
        transactions += parse_page(page)

    return transactions


def remove_known(db: Session, user_id: int, transactions: list[dict]) -> tuple[list[dict], int]:
    """
    Tar bort rader som redan finns från ett tidigare kontoutdrag, till exempel
    när två utdrag överlappar. Banker skriver samma köp olika i olika filer, så
    datum och belopp avgör. Två lika köp samma dag är vanligt, så det räknas:
    finns ett sedan tidigare och filen har två, läggs ett till.
    """
    known: dict[tuple, list[str]] = defaultdict(list)

    rows = (
        db.query(TransactionDB.date, TransactionDB.amount, TransactionDB.description)
        .join(StatementDB, TransactionDB.statement_id == StatementDB.id)
        .filter(StatementDB.user_id == user_id)
    )

    for date, amount, description in rows:
        known[(date, round(amount, 2))].append(fold(description))

    groups: dict[tuple, list[dict]] = defaultdict(list)

    for transaction in transactions:
        groups[(transaction["date"], round(transaction["amount"], 2))].append(transaction)

    new, skipped = [], 0

    for key, group in groups.items():
        existing = known.get(key, [])

        # Rader vars text liknar en befintlig hoppas över först
        def likeness(transaction: dict) -> int:
            words = set(fold(transaction["description"]).split())
            return max((len(words & set(old.split())) for old in existing), default=0)

        ordered = sorted(group, key=likeness, reverse=True)
        duplicates = min(len(existing), len(group))

        skipped += duplicates
        new += ordered[duplicates:]

    # Filens ordning behålls för de nya raderna
    order = {id(transaction): index for index, transaction in enumerate(transactions)}

    return sorted(new, key=lambda t: order[id(t)]), skipped


def save_transactions(
    db: Session,
    statement_id: int,
    transactions: list[dict],
) -> None:
    """
    Save parsed transactions to the database.
    """

    for transaction in transactions:
        db.add(
            TransactionDB(
                statement_id=statement_id,
                date=transaction["date"],
                description=transaction["description"],
                amount=transaction["amount"],
                balance=transaction["balance"],
                currency="SEK",
                status="unmatched",
            )
        )

    db.commit()


def extract_text(pdf_path: str) -> str:
    """
    Extract all text from a bank statement PDF.
    """
    pages = []

    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text()

            if text:
                pages.append(text)

    # Sidorna hålls isär, så att sidhuvuden inte hamnar i transaktionernas text
    return "\f".join(pages)


if __name__ == "__main__":
    text = extract_text("uploads/statements/Transaktioner_2026-07-22_00-39-28.pdf")

    print(text)
