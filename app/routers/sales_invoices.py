from datetime import date
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database import get_db
from app.models import CompanyDB, CustomerDB, InvoiceDB, SalesInvoiceLineDB, UserDB
from app.schemas import (
    CustomerResponse,
    SalesInvoiceCredit,
    SalesInvoiceInput,
    SalesInvoiceListItem,
    SalesInvoiceResponse,
    SalesLineResponse,
)
from app.services.bookkeeping import BookkeepingError
from app.services.sales import (
    book_sales_invoice,
    credit_sales_invoice,
    update_totals,
    vat_breakdown,
)

router = APIRouter(
    prefix="/sales-invoices",
    tags=["Sales invoices"],
)


def get_user_sales_invoice(db: Session, invoice_id: int, user_id: int) -> InvoiceDB:
    invoice = (
        db.query(InvoiceDB)
        .filter(
            InvoiceDB.id == invoice_id,
            InvoiceDB.user_id == user_id,
            InvoiceDB.doc_type == "sales_invoice",
        )
        .first()
    )

    if invoice is None:
        raise HTTPException(status_code=404, detail="Underlaget hittades inte.")

    return invoice


def to_response(invoice: InvoiceDB) -> SalesInvoiceResponse:
    # Vid vinstmarginalbeskattning får fakturan inte visa moms eller underlag
    breakdown = [] if invoice.vat_scheme == "vmb" else vat_breakdown(invoice)

    return SalesInvoiceResponse(
        id=invoice.id,
        status=invoice.status,
        invoice_number=invoice.invoice_number,
        invoice_date=invoice.invoice_date,
        due_date=invoice.due_date,
        your_reference=invoice.your_reference,
        customer=CustomerResponse.model_validate(invoice.customer) if invoice.customer else None,
        lines=[SalesLineResponse.model_validate(line) for line in invoice.sales_lines],
        vat_breakdown=breakdown,
        vat_scheme=invoice.vat_scheme,
        net_amount=(
            round(sum(row["net"] for row in breakdown), 2)
            if breakdown
            else round(invoice.total_amount - invoice.vat_amount, 2)
        ),
        vat_amount=invoice.vat_amount,
        total_amount=invoice.total_amount,
        paid=invoice.paid,
        paid_date=invoice.paid_date,
        source=invoice.source,
        has_file=invoice.has_file,
        credit_for_number=invoice.credit_for.invoice_number if invoice.credit_for else None,
        credited_by_id=invoice.credit_notes[0].id if invoice.credit_notes else None,
        is_credit=invoice.credit_for_id is not None,
    )


def apply_input(db: Session, invoice: InvoiceDB, data: SalesInvoiceInput, user_id: int) -> None:
    if data.customer_id is not None:
        customer = (
            db.query(CustomerDB)
            .filter(CustomerDB.id == data.customer_id, CustomerDB.user_id == user_id)
            .first()
        )

        if customer is None:
            raise HTTPException(status_code=404, detail="Kunden hittades inte.")

        invoice.customer = customer
        invoice.supplier = customer.name
    else:
        invoice.customer = None
        invoice.supplier = ""

    if data.invoice_date:
        try:
            date.fromisoformat(data.invoice_date)
        except ValueError:
            raise HTTPException(status_code=400, detail="Ogiltigt fakturadatum.")

    invoice.invoice_date = data.invoice_date or date.today().isoformat()
    invoice.your_reference = (data.your_reference or "").strip() or None

    invoice.sales_lines = [
        SalesInvoiceLineDB(
            description=line.description.strip(),
            quantity=line.quantity,
            unit=(line.unit or "").strip() or None,
            unit_price=line.unit_price,
            vat_rate=line.vat_rate,
        )
        for line in data.lines
    ]

    update_totals(invoice)


@router.get("/", response_model=List[SalesInvoiceListItem])
def read_sales_invoices(
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    invoices = (
        db.query(InvoiceDB)
        .filter(
            InvoiceDB.user_id == current_user.id,
            InvoiceDB.doc_type == "sales_invoice",
        )
        .order_by(InvoiceDB.created_at.desc())
        .all()
    )

    return [
        SalesInvoiceListItem(
            id=invoice.id,
            status=invoice.status,
            invoice_number=invoice.invoice_number,
            invoice_date=invoice.invoice_date,
            due_date=invoice.due_date,
            customer_name=invoice.customer.name if invoice.customer else None,
            total_amount=invoice.total_amount,
            paid=invoice.paid,
            is_credit=invoice.credit_for_id is not None,
            credited=bool(invoice.credit_notes),
        )
        for invoice in invoices
    ]


@router.get("/{invoice_id}", response_model=SalesInvoiceResponse)
def read_sales_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    return to_response(get_user_sales_invoice(db, invoice_id, current_user.id))


@router.post("/", response_model=SalesInvoiceResponse, status_code=201)
def create_sales_invoice(
    data: SalesInvoiceInput,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    invoice = InvoiceDB(
        user_id=current_user.id,
        doc_type="sales_invoice",
        status="draft",
        supplier="",
        total_amount=0,
        vat_amount=0,
    )

    apply_input(db, invoice, data, current_user.id)

    db.add(invoice)
    db.commit()
    db.refresh(invoice)

    return to_response(invoice)


@router.put("/{invoice_id}", response_model=SalesInvoiceResponse)
def update_sales_invoice(
    invoice_id: int,
    data: SalesInvoiceInput,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    invoice = get_user_sales_invoice(db, invoice_id, current_user.id)

    if invoice.status != "draft":
        raise HTTPException(
            status_code=400,
            detail="En skickad faktura kan inte ändras. Skapa en kreditfaktura istället.",
        )

    apply_input(db, invoice, data, current_user.id)

    db.commit()
    db.refresh(invoice)

    return to_response(invoice)


@router.delete("/{invoice_id}")
def delete_sales_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    invoice = get_user_sales_invoice(db, invoice_id, current_user.id)

    if invoice.status != "draft":
        raise HTTPException(
            status_code=400,
            detail="Bara utkast kan tas bort.",
        )

    db.delete(invoice)
    db.commit()

    return {"message": "Kundfakturan är borttagen."}


# --------- FINALIZE (NUMBER + BOOK) ---------
@router.post("/{invoice_id}/credit", response_model=SalesInvoiceResponse)
def credit_invoice(
    invoice_id: int,
    request: SalesInvoiceCredit,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    invoice = get_user_sales_invoice(db, invoice_id, current_user.id)

    company = db.query(CompanyDB).filter(CompanyDB.user_id == current_user.id).first()

    if company is None:
        raise HTTPException(status_code=400, detail="Företagsuppgifter saknas.")

    try:
        credit = credit_sales_invoice(db, invoice, company, current_user.id, request.date)
    except BookkeepingError as error:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(error))

    db.refresh(credit)

    return to_response(credit)


@router.post("/{invoice_id}/finalize", response_model=SalesInvoiceResponse)
def finalize_sales_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    invoice = get_user_sales_invoice(db, invoice_id, current_user.id)

    company = db.query(CompanyDB).filter(CompanyDB.user_id == current_user.id).first()

    try:
        book_sales_invoice(db, invoice, company, current_user.id)
    except BookkeepingError as error:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(error))

    db.refresh(invoice)

    return to_response(invoice)
