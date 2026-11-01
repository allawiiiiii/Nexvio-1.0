"""
Inläsning av SIE 4-filer (typ 4E och 4I), t.ex. exporterade från Fortnox,
Visma eda, Bokio eller Björn Lundén.

Läser företagsnamn, räkenskapsår, kontoplan, ingående balanser och alla
verifikationer. Importen är idempotent: samma verifikation läses aldrig in
två gånger.
"""

from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime

from sqlalchemy.orm import Session

from app.models import (
    AccountDB,
    CompanyDB,
    JournalEntryDB,
    JournalLineDB,
    OpeningBalanceDB,
)
from app.services.vat import entry_date


class SieError(Exception):
    """Filen kan inte läsas som SIE."""


@dataclass
class SieTransaction:
    account: str
    amount: float
    text: str | None


@dataclass
class SieVoucher:
    series: str
    number: str
    date: date
    text: str
    transactions: list[SieTransaction] = field(default_factory=list)


@dataclass
class SieFile:
    company_name: str | None = None
    org_number: str | None = None
    sie_type: str | None = None
    program: str | None = None
    years: dict[int, tuple[date, date]] = field(default_factory=dict)
    accounts: dict[str, str] = field(default_factory=dict)
    opening_balances: dict[tuple[int, str], float] = field(default_factory=dict)
    vouchers: list[SieVoucher] = field(default_factory=list)


def decode(data: bytes) -> str:
    """
    SIE ska vara PC8 (CP437), men en del program skriver UTF-8 eller Latin-1.
    UTF-8 känns igen på att den avkodas utan fel och innehåller tecken utanför ASCII.
    """
    try:
        text = data.decode("utf-8")

        if any(ord(ch) > 127 for ch in text):
            return text.lstrip("﻿")
    except UnicodeDecodeError:
        pass

    return data.decode("cp437")


def tokenize(line: str) -> list[str]:
    """Delar en rad i fält: ord, "citerade strängar" och {objektlistor}."""
    tokens = []
    i = 0

    while i < len(line):
        ch = line[i]

        if ch.isspace():
            i += 1
        elif ch == '"':
            i += 1
            value = []

            while i < len(line) and line[i] != '"':
                if line[i] == "\\" and i + 1 < len(line):
                    i += 1
                value.append(line[i])
                i += 1

            tokens.append("".join(value))
            i += 1
        elif ch == "{":
            end = line.find("}", i)
            end = len(line) if end == -1 else end
            tokens.append(line[i : end + 1])
            i = end + 1
        else:
            start = i

            while i < len(line) and not line[i].isspace():
                i += 1

            tokens.append(line[start:i])

    return tokens


def parse_date(value: str) -> date:
    return datetime.strptime(value, "%Y%m%d").date()


def parse_amount(value: str) -> float:
    return float(value.replace(",", "."))


def parse_sie(data: bytes) -> SieFile:
    text = decode(data)
    sie = SieFile()
    current: SieVoucher | None = None

    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()

        if not line:
            continue

        try:
            if line == "{":
                continue

            if line == "}":
                if current is not None:
                    sie.vouchers.append(current)
                    current = None
                continue

            tokens = tokenize(line)
            tag = tokens[0].upper()

            if current is not None:
                # Bara #TRANS räknas; #RTRANS följs alltid av en #TRANS och
                # #BTRANS är en borttagen rad
                if tag == "#TRANS":
                    current.transactions.append(
                        SieTransaction(
                            account=tokens[1],
                            amount=parse_amount(tokens[3]),
                            text=tokens[5] if len(tokens) > 5 and tokens[5] else None,
                        )
                    )
                continue

            if tag == "#FNAMN":
                sie.company_name = tokens[1]
            elif tag == "#ORGNR":
                sie.org_number = tokens[1]
            elif tag == "#SIETYP":
                sie.sie_type = tokens[1]
            elif tag == "#PROGRAM":
                sie.program = tokens[1]
            elif tag == "#RAR":
                sie.years[int(tokens[1])] = (parse_date(tokens[2]), parse_date(tokens[3]))
            elif tag == "#KONTO":
                sie.accounts[tokens[1]] = tokens[2] if len(tokens) > 2 else ""
            elif tag == "#IB":
                sie.opening_balances[(int(tokens[1]), tokens[2])] = parse_amount(tokens[3])
            elif tag == "#VER":
                current = SieVoucher(
                    series=tokens[1] or "A",
                    number=tokens[2],
                    date=parse_date(tokens[3]),
                    text=tokens[4] if len(tokens) > 4 else "",
                )
        except (IndexError, ValueError) as error:
            raise SieError(f"Rad {number} kunde inte läsas: {raw.strip()[:80]}") from error

    if current is not None:
        raise SieError("Filen tar slut mitt i en verifikation.")

    if not sie.years and not sie.vouchers:
        raise SieError("Filen innehåller varken räkenskapsår eller verifikationer. Är det en SIE-fil?")

    return sie


def voucher_id(sie: SieFile, voucher: SieVoucher) -> str:
    company = sie.org_number or sie.company_name or "okänt"
    return f"sie:{company}:{voucher.series}:{voucher.number}:{voucher.date.isoformat()}"


def is_balanced(voucher: SieVoucher) -> bool:
    return abs(sum(t.amount for t in voucher.transactions)) <= 0.01


def import_sie(
    db: Session,
    user_id: int,
    data: bytes,
    dry_run: bool = True,
    source: str = "sie",
) -> dict:
    """
    Läser filen och returnerar en sammanfattning. Med dry_run=False sparas
    kontoplan, ingående balanser och verifikationer.
    """
    sie = parse_sie(data)

    existing_ids = {
        row[0]
        for row in db.query(JournalEntryDB.external_id).filter(
            JournalEntryDB.user_id == user_id,
            JournalEntryDB.external_id.is_not(None),
        )
    }

    new, already, unbalanced = [], 0, []

    for voucher in sie.vouchers:
        if not voucher.transactions:
            continue

        if voucher_id(sie, voucher) in existing_ids:
            already += 1
        elif not is_balanced(voucher):
            unbalanced.append(f"{voucher.series}{voucher.number} {voucher.date.isoformat()}")
        else:
            new.append(voucher)

    # Varning om importen överlappar år där användaren redan bokför i Nexvio
    own_years = Counter()

    for entry in db.query(JournalEntryDB).filter(
        JournalEntryDB.user_id == user_id,
        JournalEntryDB.source == "nexvio",
    ):
        d = entry_date(entry)

        if d:
            own_years[d.year] += 1

    import_years = Counter(v.date.year for v in new)
    overlapping = sorted(year for year in import_years if own_years.get(year))

    summary = {
        "company_name": sie.company_name,
        "org_number": sie.org_number,
        "program": sie.program,
        "sie_type": sie.sie_type,
        "financial_years": [
            {"index": index, "start": start.isoformat(), "end": end.isoformat()}
            for index, (start, end) in sorted(sie.years.items(), reverse=True)
        ],
        "accounts": len(sie.accounts),
        "opening_balances": len(sie.opening_balances),
        "vouchers_total": len(sie.vouchers),
        "vouchers_new": len(new),
        "vouchers_already_imported": already,
        "vouchers_per_year": dict(sorted(import_years.items())),
        "unbalanced": unbalanced[:20],
        "overlapping_years": overlapping,
        "imported": False,
    }

    if dry_run:
        return summary

    # Kontoplan: lägg till nya konton, uppdatera namn på befintliga
    accounts = {
        a.number: a for a in db.query(AccountDB).filter(AccountDB.user_id == user_id)
    }

    for number, name in sie.accounts.items():
        if number in accounts:
            accounts[number].name = name or accounts[number].name
        else:
            db.add(AccountDB(user_id=user_id, number=number, name=name or f"Konto {number}"))

    # Ingående balanser per räkenskapsår
    balances = {
        (b.year_start, b.account): b
        for b in db.query(OpeningBalanceDB).filter(OpeningBalanceDB.user_id == user_id)
    }

    for (index, account), amount in sie.opening_balances.items():
        if index not in sie.years:
            continue

        start, end = sie.years[index]
        key = (start.isoformat(), account)

        if key in balances:
            balances[key].amount = amount
        else:
            db.add(
                OpeningBalanceDB(
                    user_id=user_id,
                    year_start=start.isoformat(),
                    year_end=end.isoformat(),
                    account=account,
                    amount=amount,
                )
            )

    now = datetime.utcnow()

    for voucher in new:
        db.add(
            JournalEntryDB(
                user_id=user_id,
                kind="imported",
                status="approved",
                series=voucher.series,
                verification_number=int(voucher.number) if voucher.number.isdigit() else None,
                entry_date=voucher.date.isoformat(),
                text=voucher.text,
                source=source,
                external_id=voucher_id(sie, voucher),
                approved_at=now,
                lines=[
                    JournalLineDB(
                        account=t.account,
                        description=t.text or voucher.text,
                        debit=round(t.amount, 2) if t.amount > 0 else 0,
                        credit=round(-t.amount, 2) if t.amount < 0 else 0,
                    )
                    for t in voucher.transactions
                    if t.amount != 0
                ],
            )
        )

    # Företagsuppgifter från filen om de saknas i Nexvio
    company = db.query(CompanyDB).filter(CompanyDB.user_id == user_id).first()

    if company is None and sie.company_name:
        db.add(CompanyDB(user_id=user_id, name=sie.company_name, org_number=sie.org_number))
    elif company is not None and not company.org_number and sie.org_number:
        company.org_number = sie.org_number

    db.commit()

    summary["imported"] = True

    return summary
