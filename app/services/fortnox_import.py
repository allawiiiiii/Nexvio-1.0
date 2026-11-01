"""
Hämtar ett företags data från Fortnox och lägger in det i Nexvio.

Bokföringen läses via Fortnox SIE-export, så att samma importlogik som för
SIE-filer används och inget bokförs två gånger. Fakturor och kvitton som
redan är bokförda i Fortnox sparas som importerade underlag (source
"fortnox") och får inga nya verifikationer.
"""

import json
import mimetypes
import traceback
from datetime import date, datetime
from pathlib import Path

from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import (
    CompanyDB,
    CustomerDB,
    FortnoxConnectionDB,
    InvoiceDB,
    JournalEntryDB,
)
from app.services.files import save_file
from app.services.fortnox import FortnoxClient, FortnoxError
from app.services.sie_import import import_sie


def number(value) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def extension_for(content_type: str, name: str | None = None) -> str:
    if name and Path(name).suffix:
        return Path(name).suffix.lower()

    return mimetypes.guess_extension(content_type.split(";")[0].strip()) or ".pdf"


class FortnoxImporter:
    def __init__(self, db: Session, connection: FortnoxConnectionDB, transport=None):
        self.db = db
        self.connection = connection
        self.user_id = connection.user_id
        self.client = FortnoxClient(db, connection, transport)
        self.result: dict = {}
        self.years: dict[int, tuple[date, date]] = {}

    def step(self, text: str):
        self.connection.import_step = text
        self.db.commit()

    def existing_ids(self, model) -> set[str]:
        return {
            row[0]
            for row in self.db.query(model.external_id).filter(
                model.user_id == self.user_id,
                model.external_id.is_not(None),
            )
        }

    # --------- Steg ---------

    def import_company(self):
        self.step("Hämtar företagsuppgifter")

        info = self.client.get("companyinformation").get("CompanyInformation", {})

        company = self.db.query(CompanyDB).filter(CompanyDB.user_id == self.user_id).first()

        if company is None:
            company = CompanyDB(user_id=self.user_id, name=info.get("CompanyName") or "Mitt företag")
            self.db.add(company)

        # Fyll bara i det som saknas; användarens egna uppgifter vinner
        for field, value in {
            "name": info.get("CompanyName"),
            "org_number": info.get("OrganizationNumber"),
            "address": info.get("Address"),
            "postal_code": info.get("ZipCode"),
            "city": info.get("City"),
            "email": info.get("Email"),
            "phone": info.get("Phone1"),
        }.items():
            if value and not getattr(company, field):
                setattr(company, field, value)

        self.connection.company_name = info.get("CompanyName")
        self.db.commit()

        self.result["company"] = info.get("CompanyName")

    def import_bookkeeping(self):
        self.step("Hämtar räkenskapsår")

        years = self.client.get("financialyears").get("FinancialYears", [])

        for year in years:
            self.years[int(year["Id"])] = (
                date.fromisoformat(year["FromDate"]),
                date.fromisoformat(year["ToDate"]),
            )

        imported = 0

        for year_id, (start, end) in sorted(self.years.items(), key=lambda item: item[1][0]):
            self.step(f"Hämtar bokföringen {start.year}")

            data, _ = self.client.get_bytes("sie/4", {"financialyear": year_id})

            summary = import_sie(self.db, self.user_id, data, dry_run=False, source="fortnox")
            imported += summary["vouchers_new"]

        self.result["financial_years"] = len(self.years)
        self.result["vouchers"] = imported

    def import_customers(self) -> dict[str, CustomerDB]:
        self.step("Hämtar kunder")

        customers = {
            c.external_id: c
            for c in self.db.query(CustomerDB).filter(
                CustomerDB.user_id == self.user_id,
                CustomerDB.external_id.is_not(None),
            )
        }

        created = 0

        for item in self.client.paginate("customers", "Customers"):
            external_id = f"fortnox:{item['CustomerNumber']}"

            if external_id in customers:
                continue

            customer = CustomerDB(
                user_id=self.user_id,
                external_id=external_id,
                name=item.get("Name") or f"Kund {item['CustomerNumber']}",
                org_number=item.get("OrganisationNumber") or None,
                email=item.get("Email") or None,
                address=item.get("Address1") or None,
                postal_code=item.get("ZipCode") or None,
                city=item.get("City") or None,
            )

            self.db.add(customer)
            customers[external_id] = customer
            created += 1

        self.db.commit()
        self.result["customers"] = created

        return customers

    def import_supplier_invoices(self):
        self.step("Hämtar leverantörsfakturor")

        existing = self.existing_ids(InvoiceDB)
        created = {}

        for item in self.client.paginate("supplierinvoices", "SupplierInvoices"):
            if item.get("Cancelled"):
                continue

            given = str(item["GivenNumber"])
            external_id = f"fortnox:supplierinvoice:{given}"

            if external_id in existing:
                continue

            vat = item.get("VAT")

            # Listan innehåller inte alltid momsen; hämta i så fall hela fakturan
            if vat is None:
                vat = self.client.get(f"supplierinvoices/{given}").get("SupplierInvoice", {}).get("VAT")

            balance = number(item.get("Balance"))

            invoice = InvoiceDB(
                user_id=self.user_id,
                doc_type="invoice",
                source="fortnox",
                external_id=external_id,
                status="approved",
                supplier=item.get("SupplierName") or "Okänd leverantör",
                invoice_number=item.get("InvoiceNumber") or None,
                invoice_date=item.get("InvoiceDate") or None,
                due_date=item.get("DueDate") or None,
                total_amount=number(item.get("Total")),
                vat_amount=number(vat),
                paid=balance == 0,
                paid_date=item.get("FinalPayDate") or None,
                ai_summary="Importerad från Fortnox.",
            )

            self.db.add(invoice)
            created[given] = invoice

        self.db.commit()
        self.result["supplier_invoices"] = len(created)

        if created:
            self.step("Hämtar PDF:er för leverantörsfakturor")
            files = 0

            for connection in self.client.get("supplierinvoicefileconnections").get(
                "SupplierInvoiceFileConnections", []
            ):
                invoice = created.get(str(connection.get("SupplierInvoiceNumber")))

                if invoice is None or invoice.file_path:
                    continue

                data, content_type = self.client.get_bytes(f"archive/{connection['FileId']}")
                name = connection.get("Name")

                invoice.file_path = save_file("fortnox", data, extension_for(content_type, name))
                invoice.filename = name or f"{invoice.supplier}{extension_for(content_type)}"
                files += 1

            self.db.commit()
            self.result["supplier_invoice_files"] = files

    def import_sales_invoices(self, customers: dict[str, CustomerDB]):
        self.step("Hämtar kundfakturor")

        existing = self.existing_ids(InvoiceDB)
        created, skipped = 0, 0

        for item in self.client.paginate("invoices", "Invoices"):
            if item.get("Cancelled"):
                continue

            # Ej bokförda fakturor i Fortnox saknar verifikation; de får göras om i Nexvio
            if not item.get("Booked"):
                skipped += 1
                continue

            document = str(item["DocumentNumber"])
            external_id = f"fortnox:invoice:{document}"

            if external_id in existing:
                continue

            vat = item.get("TotalVAT")

            if vat is None:
                vat = self.client.get(f"invoices/{document}").get("Invoice", {}).get("TotalVAT")

            customer = customers.get(f"fortnox:{item.get('CustomerNumber')}")

            invoice = InvoiceDB(
                user_id=self.user_id,
                doc_type="sales_invoice",
                source="fortnox",
                external_id=external_id,
                status="booked",
                customer=customer,
                supplier=item.get("CustomerName") or (customer.name if customer else ""),
                invoice_number=document,
                invoice_date=item.get("InvoiceDate") or None,
                due_date=item.get("DueDate") or None,
                total_amount=number(item.get("Total")),
                vat_amount=number(vat),
                paid=number(item.get("Balance")) == 0,
                ai_summary="Importerad från Fortnox.",
            )

            data, content_type = self.client.get_bytes(f"invoices/{document}/preview")
            invoice.file_path = save_file("fortnox", data, extension_for(content_type) or ".pdf")
            invoice.filename = f"Faktura {document}.pdf"

            self.db.add(invoice)
            created += 1

        self.db.commit()
        self.result["sales_invoices"] = created
        self.result["sales_invoices_not_booked"] = skipped

    def import_voucher_files(self):
        self.step("Hämtar kvitton och underlag till verifikationer")

        attached = 0

        for connection in self.client.get("voucherfileconnections").get("VoucherFileConnections", []):
            year = self.years.get(int(connection.get("VoucherYear") or 0))

            if year is None:
                continue

            start, end = year

            candidates = (
                self.db.query(JournalEntryDB)
                .filter(
                    JournalEntryDB.user_id == self.user_id,
                    JournalEntryDB.series == connection.get("VoucherSeries"),
                    JournalEntryDB.verification_number == int(connection.get("VoucherNumber") or 0),
                    JournalEntryDB.source != "nexvio",
                )
                .all()
            )

            entry = next(
                (
                    c
                    for c in candidates
                    if c.entry_date and start.isoformat() <= c.entry_date <= end.isoformat()
                ),
                None,
            )

            if entry is None or entry.file_path:
                continue

            data, content_type = self.client.get_bytes(f"archive/{connection['FileId']}")
            entry.file_path = save_file("fortnox", data, extension_for(content_type))
            attached += 1

        self.db.commit()
        self.result["voucher_files"] = attached

    def run(self) -> dict:
        try:
            self.import_company()
            self.import_bookkeeping()
            customers = self.import_customers()
            self.import_supplier_invoices()
            self.import_sales_invoices(customers)
            self.import_voucher_files()
        finally:
            self.client.close()

        return self.result


def run_import(user_id: int, transport=None) -> None:
    """Körs i bakgrunden. Skriver status och resultat på kopplingen."""
    db = SessionLocal()

    try:
        connection = (
            db.query(FortnoxConnectionDB).filter(FortnoxConnectionDB.user_id == user_id).first()
        )

        if connection is None:
            return

        importer = FortnoxImporter(db, connection, transport)

        try:
            result = importer.run()

            connection.import_status = "done"
            connection.import_step = None
            connection.import_result = json.dumps(result, ensure_ascii=False)
            connection.import_error = None
        except Exception as error:
            db.rollback()
            print("Fortnox import failed:", traceback.format_exc())

            connection.import_status = "failed"
            connection.import_error = (
                str(error) if isinstance(error, FortnoxError) else "Importen avbröts av ett oväntat fel."
            )

        connection.last_import_at = datetime.utcnow()
        db.commit()
    finally:
        db.close()
