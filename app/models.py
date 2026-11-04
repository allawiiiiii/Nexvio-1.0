from sqlalchemy import (
    Integer,
    String,
    Float,
    Text,
    ForeignKey,
    Boolean,
    DateTime,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship, Mapped, mapped_column
from .database import Base
from datetime import datetime


class InvoiceDB(Base):
    __tablename__ = "invoices"

    # "normal" eller "vmb". Vid VMB visas ingen moms på kundfakturan.
    vat_scheme: Mapped[str] = mapped_column(
        String,
        default="normal",
        server_default="normal",
    )

    # Kundfakturan som den här kreditfakturan krediterar
    credit_for_id: Mapped[int | None] = mapped_column(
        ForeignKey("invoices.id"),
        nullable=True,
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True,
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
    )

    # File information
    filename: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
    )

    # Var originalfilen ligger, relativt uploads-mappen
    file_path: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
    )

    # "nexvio" eller "fortnox". Importerade underlag är redan bokförda i
    # källsystemet och får inget nytt bokföringsförslag.
    source: Mapped[str] = mapped_column(
        String,
        default="nexvio",
    )

    external_id: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
        index=True,
    )

    status: Mapped[str] = mapped_column(
        String,
        default="uploaded",
    )

    # Filens innehåll som hash, så att samma foto inte läses in två gånger
    file_hash: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
        index=True,
    )

    # Valutan på underlaget. Allt utom SEK granskas manuellt.
    currency: Mapped[str] = mapped_column(
        String,
        default="SEK",
    )

    # Varför inläsningen misslyckades (status "failed")
    processing_error: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
    )

    # "invoice" (leverantörsfaktura, betalas senare),
    # "receipt" (kvitto, redan betalt från företagskontot) eller
    # "sales_invoice" (kundfaktura som företaget skickar).
    # För kundfakturor innehåller supplier kundens namn, dvs. motparten.
    doc_type: Mapped[str] = mapped_column(
        String,
        default="invoice",
    )

    customer_id: Mapped[int | None] = mapped_column(
        ForeignKey("customers.id"),
        nullable=True,
    )

    due_date: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
    )

    your_reference: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
    )

    supplier: Mapped[str] = mapped_column(
        String,
    )

    category: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
    )

    confidence: Mapped[float] = mapped_column(
        Float,
        default=0.0,
    )

    raw_text: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    ai_summary: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    paid: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
    )

    paid_date: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
    )

    invoice_number: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
    )

    invoice_date: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
    )

    total_amount: Mapped[float] = mapped_column(
        Float,
    )

    vat_amount: Mapped[float] = mapped_column(
        Float,
    )

    journal_entries: Mapped[list["JournalEntryDB"]] = relationship(
        back_populates="invoice",
    )

    transactions: Mapped[list["TransactionDB"]] = relationship(
        back_populates="invoice",
    )

    user: Mapped["UserDB"] = relationship(
        back_populates="invoices",
    )

    customer: Mapped["CustomerDB | None"] = relationship()

    credit_for: Mapped["InvoiceDB | None"] = relationship(
        remote_side="InvoiceDB.id",
        back_populates="credit_notes",
    )

    credit_notes: Mapped[list["InvoiceDB"]] = relationship(
        back_populates="credit_for",
    )

    @property
    def has_file(self) -> bool:
        return bool(self.file_path)

    sales_lines: Mapped[list["SalesInvoiceLineDB"]] = relationship(
        back_populates="invoice",
        cascade="all, delete-orphan",
        order_by="SalesInvoiceLineDB.id",
    )


class SalesInvoiceLineDB(Base):
    __tablename__ = "sales_invoice_lines"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    invoice_id: Mapped[int] = mapped_column(
        ForeignKey("invoices.id"),
        nullable=False,
    )

    description: Mapped[str] = mapped_column(String, nullable=False)

    quantity: Mapped[float] = mapped_column(Float, default=1)

    unit: Mapped[str | None] = mapped_column(String, nullable=True)

    # Pris per enhet exklusive moms
    unit_price: Mapped[float] = mapped_column(Float, nullable=False)

    # Momssats i procent: 25, 12, 6 eller 0
    vat_rate: Mapped[float] = mapped_column(Float, default=25)

    invoice: Mapped["InvoiceDB"] = relationship(
        back_populates="sales_lines",
    )


class CompanyDB(Base):
    """Företagsuppgifter. En användare har ett företag."""

    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        unique=True,
        nullable=False,
    )

    # "ab" (aktiebolag) eller "ef" (enskild firma); bara AB stöds fullt ut än
    company_form: Mapped[str] = mapped_column(String, default="ab")

    name: Mapped[str] = mapped_column(String, nullable=False)

    org_number: Mapped[str | None] = mapped_column(String, nullable=True)

    vat_number: Mapped[str | None] = mapped_column(String, nullable=True)

    # Säte (kommun), krävs på aktiebolags affärshandlingar
    registered_office: Mapped[str | None] = mapped_column(String, nullable=True)

    address: Mapped[str | None] = mapped_column(String, nullable=True)
    postal_code: Mapped[str | None] = mapped_column(String, nullable=True)
    city: Mapped[str | None] = mapped_column(String, nullable=True)

    email: Mapped[str | None] = mapped_column(String, nullable=True)
    phone: Mapped[str | None] = mapped_column(String, nullable=True)

    bankgiro: Mapped[str | None] = mapped_column(String, nullable=True)
    iban: Mapped[str | None] = mapped_column(String, nullable=True)

    f_tax: Mapped[bool] = mapped_column(Boolean, default=True)

    payment_terms_days: Mapped[int] = mapped_column(Integer, default=30)

    next_invoice_number: Mapped[int] = mapped_column(Integer, default=1)


class CustomerDB(Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
    )

    name: Mapped[str] = mapped_column(String, nullable=False)

    org_number: Mapped[str | None] = mapped_column(String, nullable=True)

    email: Mapped[str | None] = mapped_column(String, nullable=True)

    address: Mapped[str | None] = mapped_column(String, nullable=True)
    postal_code: Mapped[str | None] = mapped_column(String, nullable=True)
    city: Mapped[str | None] = mapped_column(String, nullable=True)

    # Kundnummer i källsystemet, t.ex. "fortnox:1001"
    external_id: Mapped[str | None] = mapped_column(String, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
    )


class FortnoxConnectionDB(Base):
    """Koppling till ett Fortnox-konto. Nycklarna lagras krypterade."""

    __tablename__ = "fortnox_connections"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        unique=True,
        nullable=False,
    )

    access_token: Mapped[str] = mapped_column(Text, nullable=False)
    refresh_token: Mapped[str] = mapped_column(Text, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    scope: Mapped[str | None] = mapped_column(String, nullable=True)

    company_name: Mapped[str | None] = mapped_column(String, nullable=True)

    connected_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Status för senaste importen: "idle", "running", "done" eller "failed"
    import_status: Mapped[str] = mapped_column(String, default="idle")
    import_step: Mapped[str | None] = mapped_column(String, nullable=True)
    import_result: Mapped[str | None] = mapped_column(Text, nullable=True)
    import_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_import_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class JournalEntryDB(Base):
    __tablename__ = "journal_entries"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    # Underlaget verifikationen hör till. Saknas för importerad bokföring.
    invoice_id: Mapped[int | None] = mapped_column(
        ForeignKey("invoices.id"),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String,
        default="draft",
    )

    # "purchase", "payment", "sale", "imported", "manual", "correction" eller "closing"
    kind: Mapped[str] = mapped_column(
        String,
        default="purchase",
    )

    # Bokföringsdatum och verifikationstext. Sätts alltid för importerade
    # verifikationer; för Nexvios egna härleds de annars från underlaget.
    entry_date: Mapped[str | None] = mapped_column(String, nullable=True)

    text: Mapped[str | None] = mapped_column(String, nullable=True)

    series: Mapped[str] = mapped_column(String, default="A")

    # "nexvio" eller varifrån verifikationen importerades ("sie", "fortnox")
    source: Mapped[str] = mapped_column(String, default="nexvio")

    # Identitet i källsystemet, så att samma import inte läses in två gånger
    external_id: Mapped[str | None] = mapped_column(String, nullable=True, index=True)

    # Bifogat underlag (t.ex. kvittobild från Fortnox), relativt uploads-mappen
    file_path: Mapped[str | None] = mapped_column(String, nullable=True)

    transaction_id: Mapped[int | None] = mapped_column(
        ForeignKey("transactions.id"),
        nullable=True,
    )

    # Bokförd av Nexvio utan att användaren godkände just den
    auto_booked: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="false",
        nullable=False,
    )

    # Bokslutsår och steg för verifikationer från bokslutet
    closing_year: Mapped[int | None] = mapped_column(Integer, nullable=True)

    closing_step: Mapped[str | None] = mapped_column(String, nullable=True)

    # Verifikationen som den här rättelsen tar ut
    corrects_id: Mapped[int | None] = mapped_column(
        ForeignKey("journal_entries.id"),
        nullable=True,
    )

    # Löpnummer, tilldelas när verifikationen bokförs
    verification_number: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
    )

    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
    )

    invoice: Mapped["InvoiceDB | None"] = relationship(
        back_populates="journal_entries",
    )

    lines: Mapped[list["JournalLineDB"]] = relationship(
        back_populates="entry",
        cascade="all, delete-orphan",
    )

    corrects: Mapped["JournalEntryDB | None"] = relationship(
        remote_side="JournalEntryDB.id",
        back_populates="corrections",
    )

    corrections: Mapped[list["JournalEntryDB"]] = relationship(
        back_populates="corrects",
    )

    @property
    def has_file(self) -> bool:
        return bool(self.file_path)

    @property
    def corrected_by_id(self) -> int | None:
        return self.corrections[0].id if self.corrections else None

    @property
    def counterparty(self) -> str:
        """Leverantör eller kund, eller verifikationstexten om underlag saknas."""
        if self.invoice is not None:
            return self.invoice.supplier

        return self.text or ""

    @property
    def doc_type(self) -> str | None:
        return self.invoice.doc_type if self.invoice is not None else None


class AccountDB(Base):
    """Kontoplan per användare, t.ex. inläst från en SIE-fil."""

    __tablename__ = "accounts"
    __table_args__ = (
        UniqueConstraint("user_id", "number", name="uq_accounts_user_number"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)

    number: Mapped[str] = mapped_column(String, nullable=False)

    name: Mapped[str] = mapped_column(String, nullable=False)


class OpeningBalanceDB(Base):
    """Ingående balans per konto och räkenskapsår."""

    __tablename__ = "opening_balances"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "year_start", "account", name="uq_opening_balances_user_year_account"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)

    # Räkenskapsårets första dag, YYYY-MM-DD
    year_start: Mapped[str] = mapped_column(String, nullable=False)

    year_end: Mapped[str] = mapped_column(String, nullable=False)

    account: Mapped[str] = mapped_column(String, nullable=False)

    # Debet positivt, kredit negativt (som i SIE)
    amount: Mapped[float] = mapped_column(Float, nullable=False)


class JournalLineDB(Base):
    __tablename__ = "journal_lines"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True,
    )

    journal_entry_id: Mapped[int] = mapped_column(
        ForeignKey("journal_entries.id"),
        nullable=False,
    )

    account: Mapped[str] = mapped_column(
        String,
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
    )

    debit: Mapped[float] = mapped_column(
        Float,
        default=0,
    )

    credit: Mapped[float] = mapped_column(
        Float,
        default=0,
    )

    entry: Mapped["JournalEntryDB"] = relationship(
        back_populates="lines",
    )


class StatementDB(Base):
    __tablename__ = "statements"
    __table_args__ = (
        UniqueConstraint("user_id", "file_hash", name="uq_statements_user_file_hash"),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
    )

    filename: Mapped[str] = mapped_column(
        String,
        nullable=False,
    )

    file_hash: Mapped[str] = mapped_column(
        String,
        nullable=False,
    )

    bank_name: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
    )

    period_start: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
    )

    period_end: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
    )

    transactions: Mapped[list["TransactionDB"]] = relationship(
        back_populates="statement",
        cascade="all, delete-orphan",
    )

    user: Mapped["UserDB"] = relationship(
        back_populates="statements",
    )


class TransactionDB(Base):
    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True,
    )

    statement_id: Mapped[int] = mapped_column(
        ForeignKey("statements.id"),
        nullable=False,
    )

    date: Mapped[str] = mapped_column(
        String,
        nullable=False,
    )

    description: Mapped[str] = mapped_column(
        String,
        nullable=False,
    )

    amount: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    balance: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    currency: Mapped[str] = mapped_column(
        String,
        default="SEK",
    )

    status: Mapped[str] = mapped_column(
        String,
        default="unmatched",
    )

    matched_invoice_id: Mapped[int | None] = mapped_column(
        ForeignKey("invoices.id"),
        nullable=True,
    )

    statement: Mapped["StatementDB"] = relationship(
        back_populates="transactions",
    )

    invoice: Mapped["InvoiceDB"] = relationship(
        back_populates="transactions",
    )


class VehicleDB(Base):
    """En bil i lagret. Knyter inköp och försäljning till samma bil."""

    __tablename__ = "vehicles"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)

    reg_number: Mapped[str] = mapped_column(String, nullable=False)

    make_model: Mapped[str] = mapped_column(String, nullable=False)

    vin: Mapped[str | None] = mapped_column(String, nullable=True)

    # Se app.services.vehicles
    purchase_type: Mapped[str] = mapped_column(String, nullable=False)

    seller_name: Mapped[str] = mapped_column(String, nullable=False)

    purchase_date: Mapped[str] = mapped_column(String, nullable=False)

    # Det som betalades till säljaren, i kronor och inklusive eventuell moms
    purchase_price: Mapped[float] = mapped_column(Float, nullable=False)

    purchase_vat: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Beskattningsunderlag från tulldeklarationen
    import_base: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Fanns i lagret vid övergången. Köpet är bokfört tidigare och värdet kommer
    # med i de ingående balanserna, så Nexvio bokför inget inköp.
    opening_stock: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="false",
        nullable=False,
    )

    # Köpeavtal för en bil utan inköpsfaktura i Nexvio
    file_path: Mapped[str | None] = mapped_column(String, nullable=True)

    # "in_stock", "sold" eller "cancelled"
    status: Mapped[str] = mapped_column(String, default="in_stock", server_default="in_stock")

    sale_date: Mapped[str | None] = mapped_column(String, nullable=True)

    sale_price: Mapped[float | None] = mapped_column(Float, nullable=True)

    purchase_invoice_id: Mapped[int | None] = mapped_column(ForeignKey("invoices.id"), nullable=True)

    sales_invoice_id: Mapped[int | None] = mapped_column(ForeignKey("invoices.id"), nullable=True)

    purchase_invoice: Mapped["InvoiceDB | None"] = relationship(
        foreign_keys=[purchase_invoice_id],
    )


class FixedAssetDB(Base):
    """Anläggningstillgång som skrivs av linjärt i bokslutet."""

    __tablename__ = "fixed_assets"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)

    name: Mapped[str] = mapped_column(String, nullable=False)

    acquired_on: Mapped[str] = mapped_column(String, nullable=False)

    cost: Mapped[float] = mapped_column(Float, nullable=False)

    useful_years: Mapped[int] = mapped_column(Integer, default=5, server_default="5", nullable=False)


class AnnualReportDB(Base):
    """Uppgifter till årsredovisningen som inte finns i bokföringen."""

    __tablename__ = "annual_reports"
    __table_args__ = (
        UniqueConstraint("user_id", "year", name="uq_annual_reports_user_year"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)

    year: Mapped[int] = mapped_column(Integer, nullable=False)

    business: Mapped[str | None] = mapped_column(Text, nullable=True)

    events: Mapped[str | None] = mapped_column(Text, nullable=True)

    other_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    employees: Mapped[float | None] = mapped_column(Float, nullable=True)

    previous_employees: Mapped[float | None] = mapped_column(Float, nullable=True)

    dividend: Mapped[float] = mapped_column(Float, default=0, server_default="0", nullable=False)


class AiUsageDB(Base):
    """Använda AI-tokens per konto och månad."""

    __tablename__ = "ai_usage"
    __table_args__ = (
        UniqueConstraint("user_id", "month", name="uq_ai_usage_user_month"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)

    # Till exempel "2026-11"
    month: Mapped[str] = mapped_column(String, nullable=False)

    tokens: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default="0",
        nullable=False,
    )


class UserDB(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    name: Mapped[str] = mapped_column(nullable=False)

    email: Mapped[str] = mapped_column(
        unique=True,
        index=True,
        nullable=False,
    )

    password_hash: Mapped[str] = mapped_column(nullable=False)

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )

    # Bokför säkra underlag utan att fråga. Avstängt tills användaren väljer det.
    auto_book: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="false",
        nullable=False,
    )

    # Inget får bokföras till och med det här datumet
    locked_through: Mapped[str | None] = mapped_column(String, nullable=True)

    # "none" eller "paid"; utan paket är AI-funktionerna låsta
    plan: Mapped[str] = mapped_column(
        String,
        default="none",
        server_default="none",
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        nullable=False,
    )

    invoices: Mapped[list["InvoiceDB"]] = relationship(
        back_populates="user",
    )

    statements: Mapped[list["StatementDB"]] = relationship(
        back_populates="user",
    )
