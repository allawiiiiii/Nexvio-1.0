from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.models import (
    CompanyDB,
    InvoiceDB,
    JournalEntryDB,
    JournalLineDB,
    SalesInvoiceLineDB,
    VehicleDB,
)
from app.services.bookkeeping import (
    BookkeepingError,
    approve_journal_entry,
    parse_booking_date,
)

ACCOUNTS_RECEIVABLE = "1510"

# Momssats -> (försäljningskonto, momskonto) enligt BAS
SALES_ACCOUNTS = {
    25: ("3001", "2611"),
    12: ("3002", "2621"),
    6: ("3003", "2631"),
    0: ("3004", None),
}

VAT_RATES = tuple(SALES_ACCOUNTS)


def line_net(line) -> float:
    return round(line.quantity * line.unit_price, 2)


def vat_breakdown(invoice: InvoiceDB) -> list[dict]:
    """Beskattningsunderlag och moms per momssats, som fakturan måste visa."""
    rows: dict[int, float] = {}

    for line in invoice.sales_lines:
        rate = int(line.vat_rate)
        rows[rate] = rows.get(rate, 0) + line_net(line)

    return [
        {
            "rate": rate,
            "net": round(net, 2),
            "vat": round(net * rate / 100, 2),
        }
        for rate, net in sorted(rows.items(), reverse=True)
    ]


def update_totals(invoice: InvoiceDB) -> None:
    breakdown = vat_breakdown(invoice)

    net = round(sum(row["net"] for row in breakdown), 2)
    vat = round(sum(row["vat"] for row in breakdown), 2)

    invoice.vat_amount = vat
    invoice.total_amount = round(net + vat, 2)


def missing_company_fields(company: CompanyDB | None) -> list[str]:
    """Uppgifter som enligt lag måste finnas på en faktura från ett aktiebolag."""
    if company is None:
        return ["företagsuppgifter"]

    required = {
        "name": "företagsnamn",
        "org_number": "organisationsnummer",
        "vat_number": "momsregistreringsnummer",
        "registered_office": "säte",
        "address": "adress",
        "postal_code": "postnummer",
        "city": "ort",
    }

    return [label for field, label in required.items() if not getattr(company, field)]


def book_sales_invoice(
    db: Session,
    invoice: InvoiceDB,
    company: CompanyDB,
    user_id: int,
    override_lines: list[JournalLineDB] | None = None,
) -> JournalEntryDB:
    """
    Gör ett utkast till en slutgiltig faktura: ger den nästa fakturanummer,
    sätter förfallodag och bokför den direkt (1510 mot 30xx och 26xx).
    """
    if invoice.status != "draft":
        raise BookkeepingError("Fakturan är redan bokförd.")

    missing = missing_company_fields(company)

    if missing:
        raise BookkeepingError(
            "Fyll i " + ", ".join(missing) + " under Inställningar innan du skickar fakturor."
        )

    if invoice.customer is None:
        raise BookkeepingError("Välj en kund.")

    if not invoice.sales_lines:
        raise BookkeepingError("Fakturan har inga rader.")

    for line in invoice.sales_lines:
        if int(line.vat_rate) not in SALES_ACCOUNTS:
            raise BookkeepingError(f"Ogiltig momssats: {line.vat_rate} %.")

    invoice_date = date.fromisoformat(invoice.invoice_date or date.today().isoformat())

    update_totals(invoice)

    if invoice.total_amount <= 0:
        raise BookkeepingError("Fakturans belopp måste vara större än noll.")

    invoice.invoice_date = invoice_date.isoformat()
    invoice.due_date = (invoice_date + timedelta(days=company.payment_terms_days)).isoformat()
    invoice.invoice_number = str(company.next_invoice_number)
    invoice.supplier = invoice.customer.name
    invoice.status = "booked"

    company.next_invoice_number += 1

    lines = [
        JournalLineDB(
            account=ACCOUNTS_RECEIVABLE,
            description=f"Kundfaktura {invoice.invoice_number} {invoice.customer.name}",
            debit=invoice.total_amount,
            credit=0,
        )
    ]

    for row in vat_breakdown(invoice):
        sales_account, vat_account = SALES_ACCOUNTS[row["rate"]]

        lines.append(
            JournalLineDB(
                account=sales_account,
                description=f"Försäljning {row['rate']} % moms",
                debit=0,
                credit=row["net"],
            )
        )

        if vat_account and row["vat"]:
            lines.append(
                JournalLineDB(
                    account=vat_account,
                    description=f"Utgående moms {row['rate']} %",
                    debit=0,
                    credit=row["vat"],
                )
            )

    # Avrundning per rad kan ge ett öre fel; justera mot försäljningskontot
    difference = round(
        sum(l.debit for l in lines) - sum(l.credit for l in lines), 2
    )

    if difference:
        lines[1].credit = round(lines[1].credit + difference, 2)

    # Bilförsäljning har egna konton för marginal och sålda varor
    if override_lines is not None:
        lines = override_lines

    entry = JournalEntryDB(
        user_id=invoice.user_id,
        invoice_id=invoice.id,
        kind="sale",
        status="draft",
        lines=lines,
    )

    db.add(entry)
    db.flush()

    approve_journal_entry(db, entry, user_id)

    return entry


def credit_sales_invoice(
    db: Session,
    invoice: InvoiceDB,
    company: CompanyDB,
    user_id: int,
    credit_date: str,
) -> InvoiceDB:
    """
    Skapar en kreditfaktura för hela beloppet och bokför omvända rader. En obetald
    faktura är därmed reglerad. Är den betald ska kunden få pengarna tillbaka, så
    kreditfakturan står kvar som obetald tills återbetalningen är bokförd.
    """
    if invoice.status != "booked":
        raise BookkeepingError("Bara skickade fakturor kan krediteras.")

    if invoice.source != "nexvio":
        raise BookkeepingError("Fakturan är bokförd i Fortnox och krediteras där.")

    if invoice.credit_for_id is not None:
        raise BookkeepingError("En kreditfaktura kan inte krediteras.")

    if invoice.credit_notes:
        raise BookkeepingError("Fakturan är redan krediterad.")

    original = next(
        (
            entry
            for entry in invoice.journal_entries
            if entry.kind == "sale" and entry.status == "approved"
        ),
        None,
    )

    if original is None:
        raise BookkeepingError("Fakturans verifikation hittades inte.")

    day = parse_booking_date(credit_date)
    was_paid = invoice.paid

    credit = InvoiceDB(
        user_id=invoice.user_id,
        doc_type="sales_invoice",
        status="booked",
        source="nexvio",
        supplier=invoice.supplier,
        customer_id=invoice.customer_id,
        your_reference=invoice.your_reference,
        invoice_date=day,
        due_date=day,
        invoice_number=str(company.next_invoice_number),
        total_amount=-invoice.total_amount,
        vat_amount=-invoice.vat_amount,
        credit_for_id=invoice.id,
        vat_scheme=invoice.vat_scheme,
        paid=not was_paid,
        paid_date=day if not was_paid else None,
        confidence=1,
        sales_lines=[
            SalesInvoiceLineDB(
                description=line.description,
                quantity=-line.quantity,
                unit=line.unit,
                unit_price=line.unit_price,
                vat_rate=line.vat_rate,
            )
            for line in invoice.sales_lines
        ],
    )

    company.next_invoice_number += 1

    if not was_paid:
        invoice.paid = True
        invoice.paid_date = day

    db.add(credit)
    db.flush()

    entry = JournalEntryDB(
        user_id=invoice.user_id,
        invoice_id=credit.id,
        kind="sale",
        status="draft",
        lines=[
            JournalLineDB(
                account=line.account,
                description=f"Kreditfaktura {credit.invoice_number}, krediterar {invoice.invoice_number}",
                debit=line.credit,
                credit=line.debit,
            )
            for line in original.lines
        ],
    )

    db.add(entry)
    db.flush()

    approve_journal_entry(db, entry, user_id)

    # En krediterad bil är tillbaka i lagret
    vehicle = db.query(VehicleDB).filter(VehicleDB.sales_invoice_id == invoice.id).first()

    if vehicle is not None:
        vehicle.status = "in_stock"
        vehicle.sale_date = None
        vehicle.sale_price = None
        vehicle.sales_invoice_id = None
        db.commit()

    return credit
