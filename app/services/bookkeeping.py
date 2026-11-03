from datetime import date, datetime

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import InvoiceDB, JournalEntryDB, JournalLineDB, UserDB
from app.services.matching import supplier_key
from app.services.usage import AiLimitReached
from app.services.vat import entry_date


def validate_lines(lines: list[dict]) -> str | None:
    """Returnerar ett felmeddelande om raderna inte utgör en giltig verifikation."""
    if len(lines) < 2:
        return "En verifikation måste ha minst två rader."

    for line in lines:
        account = str(line["account"]).strip()

        if not (account.isdigit() and len(account) == 4):
            return f"Ogiltigt BAS-konto: {account or '(tomt)'}."

        if line["debit"] < 0 or line["credit"] < 0:
            return "Belopp får inte vara negativa."

        if line["debit"] > 0 and line["credit"] > 0:
            return f"Konto {account} har både debet och kredit på samma rad."

        if line["debit"] == 0 and line["credit"] == 0:
            return f"Konto {account} saknar belopp."

    total_debit = sum(line["debit"] for line in lines)
    total_credit = sum(line["credit"] for line in lines)

    if abs(total_debit - total_credit) > 0.01:
        return "Verifikationen är inte balanserad (debet ≠ kredit)."

    return None


def next_verification_number(db: Session, user_id: int) -> int:
    # Nexvio numrerar i serie A; importerade serier (B, C, ...) lämnas orörda
    current = (
        db.query(func.max(JournalEntryDB.verification_number))
        .filter(
            JournalEntryDB.user_id == user_id,
            JournalEntryDB.series == "A",
        )
        .scalar()
    )

    return (current or 0) + 1


# Konton för underlaget vid omvänd moms på inköp från utlandet
REVERSE_CHARGE_ACCOUNTS = {
    "eu_services": "4535",
    "non_eu_services": "4531",
    "eu_goods": "4515",
}


class BookkeepingError(Exception):
    """Ett regelbrott som ska visas för användaren."""


def require_open_period(db: Session, user_id: int, booking_date: date | None) -> None:
    user = db.get(UserDB, user_id)

    if (
        user is not None
        and user.locked_through
        and booking_date is not None
        and booking_date.isoformat() <= user.locked_through
    ):
        raise BookkeepingError(
            f"Bokföringen är låst till och med {user.locked_through}. "
            "Lås upp under Inställningar eller använd ett senare datum."
        )


def cost_lines(entry: JournalEntryDB) -> list[JournalLineDB]:
    """Debetrader utom moms och lager, dvs. det som köpet konterades på."""
    return [
        line
        for line in entry.lines
        if line.debit > 0
        and not line.account.startswith(("26", "14"))
        and line.account not in REVERSE_CHARGE_ACCOUNTS.values()
    ]


def remembered_accounts(db: Session, user_id: int) -> dict:
    """
    Kontot som senast användes per leverantör, från bokförda inköp. Är senaste
    inköpet delat på flera konton är värdet None, och då minns vi inget.
    """
    entries = (
        db.query(JournalEntryDB)
        .filter(
            JournalEntryDB.user_id == user_id,
            JournalEntryDB.kind == "purchase",
            JournalEntryDB.status == "approved",
            JournalEntryDB.invoice_id.is_not(None),
        )
        .order_by(JournalEntryDB.approved_at.desc(), JournalEntryDB.id.desc())
        .all()
    )

    accounts: dict = {}

    for entry in entries:
        # Ett rättat konto ska inte föreslås igen
        if entry.corrections:
            continue

        key = supplier_key(entry.invoice.supplier)

        if key and key not in accounts:
            costs = {line.account for line in cost_lines(entry)}
            accounts[key] = costs.pop() if len(costs) == 1 else None

    return accounts


def remembered_lines(db: Session, invoice: InvoiceDB) -> list[JournalLineDB] | None:
    """Verifikationsrader utifrån leverantörens senaste konto, utan AI-anrop."""
    key = supplier_key(invoice.supplier)
    account = remembered_accounts(db, invoice.user_id).get(key) if key else None

    if account is None:
        return None

    total = round(invoice.total_amount, 2)
    vat = round(invoice.vat_amount, 2)

    lines = [
        JournalLineDB(
            account=account,
            description=invoice.supplier,
            debit=round(total - vat, 2),
            credit=0,
        )
    ]

    if vat:
        lines.append(
            JournalLineDB(account="2641", description="Ingående moms", debit=vat, credit=0)
        )

    # Kvitton är redan betalda från företagskontot; fakturor blir en skuld
    credit_account = "1930" if invoice.doc_type == "receipt" else "2440"

    lines.append(
        JournalLineDB(account=credit_account, description=invoice.supplier, debit=0, credit=total)
    )

    return lines


def create_purchase_journal(
    db: Session,
    invoice: InvoiceDB,
    require_approved: bool = True,
) -> JournalEntryDB:
    """
    Skapar ett AI-genererat bokföringsförslag för en godkänd faktura eller
    ett godkänt kvitto. Finns redan ett förslag returneras det.
    """
    # Importeras här så att modulen kan användas utan OpenAI-klienten
    from app.services.ai import suggest_journal_entry

    if invoice.source != "nexvio":
        raise BookkeepingError("Underlaget är redan bokfört i Fortnox och bokförs inte igen.")

    if require_approved and invoice.status != "approved":
        raise BookkeepingError("Underlaget måste godkännas först.")

    existing = (
        db.query(JournalEntryDB)
        .filter(
            JournalEntryDB.invoice_id == invoice.id,
            JournalEntryDB.kind == "purchase",
        )
        .first()
    )

    if existing:
        return existing

    remembered = remembered_lines(db, invoice)

    if remembered is not None:
        entry = JournalEntryDB(
            user_id=invoice.user_id,
            invoice_id=invoice.id,
            status="draft",
            lines=remembered,
        )

        db.add(entry)
        db.commit()
        db.refresh(entry)

        return entry

    try:
        ai_result = suggest_journal_entry(invoice)
    except AiLimitReached as error:
        raise BookkeepingError(str(error))

    if "lines" not in ai_result:
        raise BookkeepingError("AI:n returnerade inga verifikationsrader.")

    error = validate_lines(ai_result["lines"])

    if error:
        raise BookkeepingError(f"AI-förslaget är ogiltigt: {error}")

    entry = JournalEntryDB(
        user_id=invoice.user_id,
        invoice_id=invoice.id,
        status="draft",
        lines=[
            JournalLineDB(
                account=str(line["account"]).strip(),
                description=line.get("description"),
                debit=line["debit"],
                credit=line["credit"],
            )
            for line in ai_result["lines"]
        ],
    )

    db.add(entry)
    db.commit()
    db.refresh(entry)

    return entry


def add_reverse_charge(entry: JournalEntryDB, total: float, kind: str) -> None:
    """Köparen redovisar momsen själv: underlag och moms läggs till och tar ut varandra."""
    account = REVERSE_CHARGE_ACCOUNTS[kind]
    vat = round(total * 0.25, 2)
    text = "Omvänd moms"

    entry.lines += [
        JournalLineDB(account=account, description=text, debit=total, credit=0),
        JournalLineDB(account="4599", description=text, debit=0, credit=total),
        JournalLineDB(account="2645", description=text, debit=vat, credit=0),
        JournalLineDB(account="2614", description=text, debit=0, credit=vat),
    ]


def apply_reverse_charge(db: Session, invoice: InvoiceDB, kind: str) -> None:
    if invoice.currency != "SEK":
        raise BookkeepingError("Ange beloppet i kronor först.")

    if round(invoice.vat_amount, 2) != 0:
        raise BookkeepingError("Fakturan har svensk moms, så omvänd moms gäller inte.")

    drafts = [
        entry
        for entry in invoice.journal_entries
        if entry.kind == "purchase" and entry.status == "draft"
    ]

    if not drafts:
        raise BookkeepingError("Skapa ett bokföringsförslag först. Bokförda verifikationer ändras inte.")

    for entry in drafts:
        if any(line.account == "2645" for line in entry.lines):
            raise BookkeepingError("Förslaget har redan omvänd moms.")

        add_reverse_charge(entry, invoice.total_amount, kind)

    db.commit()


def convert_to_sek(db: Session, invoice: InvoiceDB, total_sek: float, reverse_charge: str = "none") -> None:
    """
    Sätter ett utländskt underlag till det belopp det kostade i kronor. Utländsk
    moms dras inte av i den svenska momsdeklarationen, så den blir en del av
    kostnaden. Originalbeloppet sparas i sammanfattningen.
    """
    if invoice.currency == "SEK":
        raise BookkeepingError("Underlaget är redan i kronor.")

    if any(entry.status == "approved" for entry in invoice.journal_entries):
        raise BookkeepingError("Bokförda verifikationer kan inte ändras.")

    original = f"Ursprungligt belopp {invoice.total_amount:.2f} {invoice.currency}."
    total = round(total_sek, 2)

    invoice.ai_summary = f"{invoice.ai_summary or ''} {original}".strip()
    invoice.total_amount = total
    invoice.vat_amount = 0
    invoice.currency = "SEK"

    credit_account = "1930" if invoice.doc_type == "receipt" else "2440"

    for entry in invoice.journal_entries:
        if entry.kind != "purchase":
            continue

        costs = cost_lines(entry)

        # Finns inget kostnadskonto får användaren välja det i förslaget
        account = costs[0].account if costs else "6991"

        entry.lines = [
            JournalLineDB(account=account, description=invoice.supplier, debit=total, credit=0),
            JournalLineDB(account=credit_account, description=invoice.supplier, debit=0, credit=total),
        ]

        if reverse_charge != "none":
            add_reverse_charge(entry, total, reverse_charge)

    db.commit()


def approve_journal_entry(db: Session, entry: JournalEntryDB, user_id: int) -> None:
    """Bokför ett utkast och ger det nästa löpnummer."""
    if entry.status != "draft":
        raise BookkeepingError("Bokförda verifikationer kan inte ändras.")

    # Bokföringen är i kronor, så utländska belopp måste räknas om först
    if entry.invoice is not None and entry.invoice.currency != "SEK":
        raise BookkeepingError(
            f"Underlaget är i {entry.invoice.currency}. Ange beloppet i kronor innan det bokförs."
        )

    error = validate_lines(
        [
            {"account": line.account, "debit": line.debit, "credit": line.credit}
            for line in entry.lines
        ]
    )

    if error:
        raise BookkeepingError(error)

    require_open_period(db, user_id, entry_date(entry))

    # Att bokföra ett inköp godkänner också underlaget
    if entry.kind == "purchase" and entry.invoice is not None:
        entry.invoice.status = "approved"

    entry.status = "approved"
    entry.approved_at = datetime.utcnow()
    entry.verification_number = next_verification_number(db, user_id)

    db.commit()


def parse_booking_date(value: str) -> str:
    try:
        return date.fromisoformat(value[:10]).isoformat()
    except ValueError:
        raise BookkeepingError("Ange ett giltigt bokföringsdatum.")


def checked_lines(lines: list[dict]) -> list[JournalLineDB]:
    error = validate_lines(lines)

    if error:
        raise BookkeepingError(error)

    return [
        JournalLineDB(
            account=str(line["account"]).strip(),
            description=line.get("description"),
            debit=line["debit"],
            credit=line["credit"],
        )
        for line in lines
    ]


def book_new_entry(
    db: Session,
    user_id: int,
    kind: str,
    booking_date: str,
    text: str,
    lines: list[JournalLineDB],
    corrects_id: int | None = None,
) -> JournalEntryDB:
    """Lägger till en bokförd verifikation. Anroparen sparar med commit."""
    require_open_period(db, user_id, date.fromisoformat(booking_date))

    entry = JournalEntryDB(
        user_id=user_id,
        status="approved",
        kind=kind,
        entry_date=booking_date,
        text=text,
        corrects_id=corrects_id,
        approved_at=datetime.utcnow(),
        verification_number=next_verification_number(db, user_id),
        lines=lines,
    )

    db.add(entry)
    db.flush()

    return entry


def create_manual_journal(
    db: Session,
    user_id: int,
    booking_date: str,
    text: str,
    lines: list[dict],
) -> JournalEntryDB:
    entry = book_new_entry(
        db,
        user_id,
        "manual",
        parse_booking_date(booking_date),
        text.strip(),
        checked_lines(lines),
    )

    db.commit()
    db.refresh(entry)

    return entry


def correct_journal_entry(
    db: Session,
    entry: JournalEntryDB,
    booking_date: str,
    lines: list[dict] | None = None,
) -> JournalEntryDB:
    """
    Bokförda verifikationer får inte ändras. En rättelse är en ny verifikation
    med omvända rader, och eventuellt en till med de rätta raderna.
    """
    if entry.status != "approved":
        raise BookkeepingError("Bara bokförda verifikationer kan rättas. Ett utkast ändrar du direkt.")

    if entry.kind == "correction":
        raise BookkeepingError("En rättelse kan inte rättas. Bokför en ny verifikation i stället.")

    if entry.corrections:
        raise BookkeepingError("Verifikationen är redan rättad.")

    day = parse_booking_date(booking_date)
    corrected_lines = checked_lines(lines) if lines is not None else None
    number = f"{entry.series}{entry.verification_number}"

    reversal = book_new_entry(
        db,
        entry.user_id,
        "correction",
        day,
        f"Rättelse av {number}: {entry.counterparty}",
        [
            JournalLineDB(
                account=line.account,
                description=line.description,
                debit=line.credit,
                credit=line.debit,
            )
            for line in entry.lines
        ],
        corrects_id=entry.id,
    )

    if corrected_lines is not None:
        book_new_entry(
            db,
            entry.user_id,
            "manual",
            day,
            f"Rättad {number}: {entry.counterparty}",
            corrected_lines,
        )

    db.commit()
    db.refresh(reversal)

    return reversal
