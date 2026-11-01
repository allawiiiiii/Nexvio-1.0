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

    invoice_id: int
    status: str

    kind: str
    transaction_id: int | None

    verification_number: int | None
    created_at: datetime | None
    approved_at: datetime | None

    lines: list[JournalLineResponse]

    class Config:
        from_attributes = True


class JournalEntryListItem(BaseModel):
    id: int

    invoice_id: int
    status: str

    kind: str
    transaction_id: int | None

    verification_number: int | None
    created_at: datetime | None
    approved_at: datetime | None

    supplier: str
    invoice_number: str | None
    invoice_date: str | None

    total: float


class JournalLineInput(BaseModel):
    account: str
    description: str | None = None

    debit: float = 0
    credit: float = 0


class JournalLinesUpdate(BaseModel):
    lines: list[JournalLineInput]


class ManualMatchRequest(BaseModel):
    invoice_id: int


class VatBox(BaseModel):
    box: str
    label: str
    amount: float


class VatReportEntry(BaseModel):
    journal_id: int
    invoice_id: int
    verification_number: int | None
    date: str
    supplier: str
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

    journal_drafts: int
    transactions_unmatched_outgoing: int
    statements_total: int

    vat_quarter_start: str
    vat_quarter_end: str
    vat_quarter_net: float


class UserCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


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
