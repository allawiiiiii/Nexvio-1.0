"""
Bilregister för begagnathandel. Varje bil identifieras med registreringsnummer,
så att inköps- och försäljningspris kan knytas till rätt bil, vilket krävs vid
vinstmarginalbeskattning (VMB).

Inköpssätt:
    vmb_private  Privatperson, ingen moms. Får säljas med VMB.
    vmb_dealer   Handlare som själv sålde med VMB. Får säljas med VMB.
    se_vat       Svensk handlare med moms på fakturan. Vanlig moms vid försäljning.
    eu_vat       Handlare i annat EU-land, köpt med vårt VAT-nummer. Omvänd moms.
    import       Köpt utanför EU. Importmoms, och får inte säljas med VMB.
"""

from datetime import date

from sqlalchemy.orm import Session

from app.models import CompanyDB, CustomerDB, InvoiceDB, JournalEntryDB, JournalLineDB, SalesInvoiceLineDB, VehicleDB
from app.services.bookkeeping import (
    BookkeepingError,
    approve_journal_entry,
    correct_journal_entry,
    parse_booking_date,
)
from app.services.reports import build_balance_sheet
from app.services.sales import ACCOUNTS_RECEIVABLE, book_sales_invoice

PURCHASE_TYPES = ("vmb_private", "vmb_dealer", "se_vat", "eu_vat", "import")
VMB_TYPES = ("vmb_private", "vmb_dealer")

STOCK_VMB = "1465"
STOCK_NORMAL = "1460"
SUPPLIER_DEBT = "2440"
REVERSE_CHARGE_OFFSET = "4599"


def stock_account(vehicle: VehicleDB) -> str:
    return STOCK_VMB if vehicle.purchase_type in VMB_TYPES else STOCK_NORMAL


def stock_value(vehicle: VehicleDB) -> float:
    return round(vehicle.purchase_price - (vehicle.purchase_vat or 0), 2)


def line(account: str, description: str, debit: float = 0, credit: float = 0) -> JournalLineDB:
    return JournalLineDB(account=account, description=description, debit=debit, credit=credit)


def purchase_lines(vehicle: VehicleDB) -> list[JournalLineDB]:
    text = f"{vehicle.reg_number} {vehicle.seller_name}"
    price = vehicle.purchase_price

    lines = [
        line(stock_account(vehicle), text, debit=stock_value(vehicle)),
        line(SUPPLIER_DEBT, text, credit=price),
    ]

    if vehicle.purchase_type == "se_vat":
        lines.insert(1, line("2641", f"Ingående moms {vehicle.reg_number}", debit=vehicle.purchase_vat))

    if vehicle.purchase_type == "eu_vat":
        vat = round(price * 0.25, 2)
        lines += [
            line("4515", f"EU-inköp {vehicle.reg_number}", debit=price),
            line(REVERSE_CHARGE_OFFSET, f"Omvänd moms {vehicle.reg_number}", credit=price),
            line("2645", f"Beräknad ingående moms {vehicle.reg_number}", debit=vat),
            line("2614", f"Utgående moms omvänd {vehicle.reg_number}", credit=vat),
        ]

    if vehicle.purchase_type == "import":
        base = vehicle.import_base
        vat = round(base * 0.25, 2)
        lines += [
            line("4545", f"Import {vehicle.reg_number}", debit=base),
            line(REVERSE_CHARGE_OFFSET, f"Importmoms {vehicle.reg_number}", credit=base),
            line("2645", f"Beräknad ingående moms {vehicle.reg_number}", debit=vat),
            line("2615", f"Utgående moms import {vehicle.reg_number}", credit=vat),
        ]

    return lines


def create_vehicle(db: Session, user_id: int, data: dict) -> VehicleDB:
    purchase_type = data["purchase_type"]

    if purchase_type not in PURCHASE_TYPES:
        raise BookkeepingError("Välj hur bilen köptes.")

    reg_number = data["reg_number"].replace(" ", "").upper()

    if not reg_number:
        raise BookkeepingError("Ange registreringsnummer.")

    in_stock = (
        db.query(VehicleDB)
        .filter(
            VehicleDB.user_id == user_id,
            VehicleDB.reg_number == reg_number,
            VehicleDB.status == "in_stock",
        )
        .first()
    )

    if in_stock is not None:
        raise BookkeepingError(f"{reg_number} finns redan i lagret.")

    price = round(data["purchase_price"], 2)

    if price <= 0:
        raise BookkeepingError("Inköpspriset måste vara större än noll.")

    purchase_vat = round(data.get("purchase_vat") or 0, 2)
    import_base = round(data.get("import_base") or 0, 2)

    if purchase_type == "se_vat" and not 0 < purchase_vat < price:
        raise BookkeepingError("Ange momsen på inköpsfakturan.")

    opening_stock = bool(data.get("opening_stock"))

    # Importmomsen för en bil i ingående lager är redan redovisad
    if purchase_type == "import" and import_base <= 0 and not opening_stock:
        raise BookkeepingError("Ange beskattningsunderlaget från tulldeklarationen.")

    purchase_date = parse_booking_date(data["purchase_date"])
    seller = data["seller_name"].strip()

    if not seller:
        raise BookkeepingError("Ange vem bilen köptes av. Säljaren måste kunna visas vid VMB.")

    vehicle = VehicleDB(
        user_id=user_id,
        reg_number=reg_number,
        make_model=data["make_model"].strip(),
        vin=(data.get("vin") or "").strip() or None,
        purchase_type=purchase_type,
        seller_name=seller,
        purchase_date=purchase_date,
        purchase_price=price,
        purchase_vat=purchase_vat if purchase_type == "se_vat" else None,
        import_base=import_base if purchase_type == "import" else None,
        opening_stock=opening_stock,
    )

    if opening_stock:
        db.add(vehicle)
        db.commit()
        db.refresh(vehicle)

        return vehicle

    invoice = InvoiceDB(
        user_id=user_id,
        doc_type="invoice",
        status="approved",
        source="nexvio",
        supplier=seller,
        invoice_number=reg_number,
        invoice_date=purchase_date,
        total_amount=price,
        vat_amount=vehicle.purchase_vat or 0,
        ai_summary=f"Inköp av {vehicle.make_model}, reg.nr {reg_number}.",
        confidence=1,
        paid=False,
    )

    db.add(invoice)
    db.flush()

    vehicle.purchase_invoice_id = invoice.id
    db.add(vehicle)

    entry = JournalEntryDB(
        user_id=user_id,
        invoice_id=invoice.id,
        kind="purchase",
        status="draft",
        lines=purchase_lines(vehicle),
    )

    db.add(entry)
    db.flush()

    approve_journal_entry(db, entry, user_id)
    db.refresh(vehicle)

    return vehicle


def vmb_figures(price: float, purchase: float) -> dict:
    """Marginalen räknas per bil. En negativ marginal ger ingen moms och kvittas inte."""
    margin = round(price - purchase, 2)
    vat = round(margin * 0.2, 2) if margin > 0 else 0.0

    return {
        "margin": margin,
        "vat": vat,
        "base": round(margin - vat, 2) if margin > 0 else 0.0,
    }


def vmb_sale_lines(vehicle: VehicleDB, price: float, text: str) -> list[JournalLineDB]:
    purchase = vehicle.purchase_price
    figures = vmb_figures(price, purchase)

    lines = [line(ACCOUNTS_RECEIVABLE, text, debit=price)]

    if figures["margin"] > 0:
        lines += [
            line("3211", text, credit=round(price - figures["vat"], 2)),
            line("2611", f"Utgående moms VMB {vehicle.reg_number}", credit=figures["vat"]),
            line("4211", text, debit=purchase),
        ]
    else:
        lines += [
            line("3212", text, credit=price),
            line("4212", text, debit=purchase),
        ]

    lines.append(line(STOCK_VMB, text, credit=purchase))

    return lines


def normal_sale_lines(vehicle: VehicleDB, net: float, vat: float, text: str) -> list[JournalLineDB]:
    stock = stock_value(vehicle)

    return [
        line(ACCOUNTS_RECEIVABLE, text, debit=round(net + vat, 2)),
        line("3001", text, credit=net),
        line("2611", f"Utgående moms {vehicle.reg_number}", credit=vat),
        line("4010", text, debit=stock),
        line(STOCK_NORMAL, text, credit=stock),
    ]


def sell_vehicle(
    db: Session,
    vehicle: VehicleDB,
    company: CompanyDB | None,
    user_id: int,
    sale_date: str,
    price: float,
    customer_id: int,
) -> VehicleDB:
    if vehicle.status != "in_stock":
        raise BookkeepingError("Bilen finns inte i lagret.")

    price = round(price, 2)

    if price <= 0:
        raise BookkeepingError("Försäljningspriset måste vara större än noll.")

    day = parse_booking_date(sale_date)

    if day < vehicle.purchase_date:
        raise BookkeepingError("Försäljningen kan inte ske före inköpet.")

    customer = db.get(CustomerDB, customer_id)

    if customer is None or customer.user_id != user_id:
        raise BookkeepingError("Välj en kund.")

    uses_vmb = vehicle.purchase_type in VMB_TYPES
    net = price if uses_vmb else round(price / 1.25, 2)
    description = f"{vehicle.make_model}, reg.nr {vehicle.reg_number}"

    if vehicle.vin:
        description += f", chassinr {vehicle.vin}"

    invoice = InvoiceDB(
        user_id=user_id,
        doc_type="sales_invoice",
        status="draft",
        source="nexvio",
        supplier=customer.name,
        customer_id=customer.id,
        invoice_date=day,
        total_amount=0,
        vat_amount=0,
        vat_scheme="vmb" if uses_vmb else "normal",
        confidence=1,
        paid=False,
        sales_lines=[
            SalesInvoiceLineDB(
                description=description,
                quantity=1,
                unit="st",
                unit_price=net,
                vat_rate=0 if uses_vmb else 25,
            )
        ],
    )

    db.add(invoice)
    db.flush()

    text = f"Försäljning {vehicle.reg_number}"

    lines = (
        vmb_sale_lines(vehicle, price, text)
        if uses_vmb
        else normal_sale_lines(vehicle, net, round(price - net, 2), text)
    )

    book_sales_invoice(db, invoice, company, user_id, override_lines=lines)

    vehicle.status = "sold"
    vehicle.sale_date = day
    vehicle.sale_price = invoice.total_amount
    vehicle.sales_invoice_id = invoice.id

    db.commit()
    db.refresh(vehicle)

    return vehicle


def cancel_vehicle(db: Session, vehicle: VehicleDB) -> None:
    """Inköpet var fel: bokför en rättelse och ta bort bilen ur lagret."""
    if vehicle.status != "in_stock":
        raise BookkeepingError("Bara bilar i lagret kan tas bort. En såld bil krediteras i stället.")

    # Inget är bokfört för en bil i ingående lager, så det finns inget att rätta
    if vehicle.opening_stock:
        vehicle.status = "cancelled"
        db.commit()
        return

    invoice = db.get(InvoiceDB, vehicle.purchase_invoice_id)

    if invoice.paid or invoice.transactions:
        raise BookkeepingError("Inköpet är betalt. Koppla bort banktransaktionen först.")

    entry = next(
        (
            e
            for e in invoice.journal_entries
            if e.kind == "purchase" and e.status == "approved"
        ),
        None,
    )

    if entry is None:
        raise BookkeepingError("Inköpets verifikation hittades inte.")

    # Fakturan räknas som reglerad av rättelsen, så att den inte matchas mot banken
    today = date.today().isoformat()
    invoice.paid = True
    invoice.paid_date = today
    invoice.ai_summary = f"{invoice.ai_summary or ''} Inköpet är makulerat.".strip()
    vehicle.status = "cancelled"

    correct_journal_entry(db, entry, today)


def stock_check(db: Session, user_id: int, as_of: date) -> dict:
    """Jämför bilarna i registret med lagerkontona i bokföringen."""
    in_stock = (
        db.query(VehicleDB)
        .filter(VehicleDB.user_id == user_id, VehicleDB.status == "in_stock")
        .all()
    )

    register = round(sum(stock_value(vehicle) for vehicle in in_stock), 2)

    sheet = build_balance_sheet(db, user_id, as_of)
    booked = round(
        sum(
            row["amount"]
            for group in sheet["assets"]
            for row in group["rows"]
            if row["account"] in (STOCK_VMB, STOCK_NORMAL)
        ),
        2,
    )

    return {
        "register": register,
        "booked": booked,
        "difference": round(register - booked, 2),
        "has_opening_stock": any(vehicle.opening_stock for vehicle in in_stock),
    }


def to_row(vehicle: VehicleDB) -> dict:
    uses_vmb = vehicle.purchase_type in VMB_TYPES
    figures = (
        vmb_figures(vehicle.sale_price, vehicle.purchase_price)
        if vehicle.sale_price is not None and uses_vmb
        else None
    )

    return {
        "id": vehicle.id,
        "reg_number": vehicle.reg_number,
        "make_model": vehicle.make_model,
        "vin": vehicle.vin,
        "purchase_type": vehicle.purchase_type,
        "vat_scheme": "vmb" if uses_vmb else "normal",
        "seller_name": vehicle.seller_name,
        "purchase_date": vehicle.purchase_date,
        "purchase_price": vehicle.purchase_price,
        "purchase_vat": vehicle.purchase_vat,
        "import_base": vehicle.import_base,
        "stock_value": stock_value(vehicle),
        "opening_stock": vehicle.opening_stock,
        "has_file": bool(vehicle.file_path or (vehicle.purchase_invoice and vehicle.purchase_invoice.file_path)),
        "status": vehicle.status,
        "sale_date": vehicle.sale_date,
        "sale_price": vehicle.sale_price,
        "purchase_invoice_id": vehicle.purchase_invoice_id,
        "sales_invoice_id": vehicle.sales_invoice_id,
        "margin": figures["margin"] if figures else None,
        "vmb_vat": figures["vat"] if figures else None,
    }
