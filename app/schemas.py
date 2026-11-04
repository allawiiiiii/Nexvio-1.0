from pydantic import BaseModel, ConfigDict, EmailStr, Field
from typing import Literal, Optional
from datetime import datetime


class InvoiceResponse(BaseModel):

    id: int
    filename: str | None
    status: str
    doc_type: str

    supplier: str
    invoice_number: str | None
    invoice_date: str | None

    total_amount: float
    vat_amount: float

    category: str | None
    confidence: float

    paid: bool
    paid_date: str | None

    source: str
    currency: str
    has_file: bool = False

    class Config:
        from_attributes = True


class InvoiceDetailResponse(InvoiceResponse):
    raw_text: str | None
    ai_summary: str | None


class InvoiceUpdate(BaseModel):
    supplier: Optional[str] = None
    invoice_number: Optional[str] = None
    invoice_date: Optional[str] = None

    total_amount: Optional[float] = None
    vat_amount: Optional[float] = None

    category: Optional[str] = None
    ai_summary: Optional[str] = None


class JournalLineResponse(BaseModel):
    id: int
    account: str
    description: str | None

    debit: float
    credit: float

    class Config:
        from_attributes = True


class JournalEntryResponse(BaseModel):
    id: int

    invoice_id: int | None
    status: str
    has_file: bool = False

    kind: str
    transaction_id: int | None
    corrects_id: int | None = None
    corrected_by_id: int | None = None

    series: str
    entry_date: str | None
    text: str | None
    source: str

    verification_number: int | None
    created_at: datetime | None
    approved_at: datetime | None

    lines: list[JournalLineResponse]

    class Config:
        from_attributes = True


class JournalEntryListItem(BaseModel):
    id: int

    invoice_id: int | None
    status: str

    kind: str
    transaction_id: int | None
    corrected_by_id: int | None = None
    auto_booked: bool = False

    series: str
    verification_number: int | None
    created_at: datetime | None
    approved_at: datetime | None

    date: str | None
    supplier: str
    text: str | None
    source: str
    invoice_number: str | None
    invoice_date: str | None
    doc_type: str | None

    total: float


class JournalLineInput(BaseModel):
    account: str
    description: str | None = None

    debit: float = 0
    credit: float = 0


class JournalLinesUpdate(BaseModel):
    lines: list[JournalLineInput]


class ManualJournalCreate(BaseModel):
    date: str
    text: str = Field(min_length=1, max_length=200)
    lines: list[JournalLineInput]


class JournalCorrection(BaseModel):
    date: str
    # Utan rader tas den gamla verifikationen bara ut
    lines: list[JournalLineInput] | None = None


class CurrencyConversion(BaseModel):
    total_sek: float = Field(gt=0)
    reverse_charge: Literal["none", "eu_services", "non_eu_services", "eu_goods"] = "none"


class ReverseChargeRequest(BaseModel):
    kind: Literal["eu_services", "non_eu_services", "eu_goods"]


class ManualMatchRequest(BaseModel):
    invoice_id: int


class VatBox(BaseModel):
    box: str
    label: str
    amount: float


class VatReportEntry(BaseModel):
    journal_id: int
    invoice_id: int | None
    verification_number: int | None
    date: str
    supplier: str
    doc_type: str | None
    vat: float


class VatReportResponse(BaseModel):
    start: str
    end: str

    boxes: list[VatBox]
    net_vat: float

    entries: list[VatReportEntry]

    drafts_in_period: int
    undated_entries: int


class TransactionResponse(BaseModel):
    id: int

    date: str
    description: str

    amount: float
    balance: float | None

    currency: str

    status: str

    matched_invoice_id: int | None

    class Config:
        from_attributes = True


class StatementResponse(BaseModel):
    id: int

    filename: str

    bank_name: str | None

    period_start: str | None

    period_end: str | None

    transactions: list[TransactionResponse] = []

    class Config:
        from_attributes = True


class StatementUploadResponse(BaseModel):
    id: int
    filename: str
    message: str


class DashboardResponse(BaseModel):
    invoices_total: int
    invoices_paid: int
    invoices_unpaid: int

    transactions_total: int
    transactions_matched: int
    transactions_unmatched: int

    journal_entries_total: int

    invoices_review_required: int
    invoices_without_journal: int
    receipts_review_required: int
    receipts_without_journal: int
    unpaid_amount: float
    receivables_amount: float

    journal_drafts: int
    transactions_unmatched_outgoing: int
    statements_total: int

    vat_quarter_start: str
    vat_quarter_end: str
    vat_quarter_net: float
    vat_quarter_due: str = ""

    booked_this_month: int = 0
    booked_last_month: int = 0
    costs_this_month: float = 0
    costs_last_month: float = 0
    cost_breakdown: list[dict] = []


class UserCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: EmailStr
    is_active: bool


class AssistantMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=8000)


class AssistantChatRequest(BaseModel):
    messages: list[AssistantMessage]


class AssistantPendingAction(BaseModel):
    id: str
    tool: str
    arguments: dict
    summary: str


class AssistantChatResponse(BaseModel):
    reply: str
    pending_actions: list[AssistantPendingAction]


class AssistantActionRequest(BaseModel):
    tool: str
    arguments: dict


class AssistantActionResponse(BaseModel):
    message: str


class CompanyBase(BaseModel):
    company_form: Literal["ab", "ef"] = "ab"
    name: str = Field(min_length=1, max_length=200)
    org_number: str | None = None
    vat_number: str | None = None
    registered_office: str | None = None
    address: str | None = None
    postal_code: str | None = None
    city: str | None = None
    email: str | None = None
    phone: str | None = None
    bankgiro: str | None = None
    iban: str | None = None
    f_tax: bool = True
    payment_terms_days: int = Field(default=30, ge=0, le=120)


class CompanyResponse(CompanyBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    next_invoice_number: int
    missing_fields: list[str] = []


class CustomerBase(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    org_number: str | None = None
    email: str | None = None
    address: str | None = None
    postal_code: str | None = None
    city: str | None = None


class CustomerResponse(CustomerBase):
    model_config = ConfigDict(from_attributes=True)

    id: int


class SalesLineInput(BaseModel):
    description: str = Field(min_length=1, max_length=500)
    quantity: float = Field(gt=0)
    unit: str | None = None
    unit_price: float
    vat_rate: Literal[25, 12, 6, 0] = 25


class SalesLineResponse(SalesLineInput):
    # Kreditfakturor har negativt antal
    quantity: float
    model_config = ConfigDict(from_attributes=True)

    id: int
    vat_rate: float


class SalesInvoiceInput(BaseModel):
    customer_id: int | None = None
    invoice_date: str | None = None
    your_reference: str | None = None
    lines: list[SalesLineInput] = []


class VatBreakdownRow(BaseModel):
    rate: int
    net: float
    vat: float


class SalesInvoiceResponse(BaseModel):
    id: int
    status: str
    invoice_number: str | None
    invoice_date: str | None
    due_date: str | None
    your_reference: str | None

    customer: CustomerResponse | None
    lines: list[SalesLineResponse]

    vat_breakdown: list[VatBreakdownRow]
    vat_scheme: str = "normal"
    net_amount: float
    vat_amount: float
    total_amount: float

    paid: bool
    paid_date: str | None

    source: str
    has_file: bool

    credit_for_number: str | None = None
    credited_by_id: int | None = None
    is_credit: bool = False


class SalesInvoiceCredit(BaseModel):
    date: str


class Automation(BaseModel):
    auto_book: bool


class PeriodLock(BaseModel):
    through: str | None = None


class SalesInvoiceListItem(BaseModel):
    id: int
    status: str
    invoice_number: str | None
    invoice_date: str | None
    due_date: str | None
    customer_name: str | None
    total_amount: float
    paid: bool
    is_credit: bool = False
    credited: bool = False
