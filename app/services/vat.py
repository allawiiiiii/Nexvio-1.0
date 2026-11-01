from datetime import date

from sqlalchemy.orm import Session

from app.models import JournalEntryDB

# Rutor i Skatteverkets momsdeklaration och BAS-kontointervallen som hör till dem.
# "sign" anger vilken sida som ökar beloppet: credit för försäljning och
# utgående moms, debit för ingående moms.
VAT_BOXES = [
    {"box": "05", "label": "Momspliktig försäljning", "accounts": ("3000", "3799"), "sign": "credit"},
    {"box": "10", "label": "Utgående moms 25 %", "accounts": ("2610", "2619"), "sign": "credit"},
    {"box": "11", "label": "Utgående moms 12 %", "accounts": ("2620", "2629"), "sign": "credit"},
    {"box": "12", "label": "Utgående moms 6 %", "accounts": ("2630", "2639"), "sign": "credit"},
    {"box": "42", "label": "Momsfri försäljning", "accounts": ("3004", "3004"), "sign": "credit"},
    {"box": "48", "label": "Ingående moms att dra av", "accounts": ("2640", "2649"), "sign": "debit"},
]

# Rutor med försäljning (beskattningsunderlag), inte moms
SALES_BOXES = {"05", "42"}


def entry_date(entry: JournalEntryDB) -> date | None:
    """
    Bokföringsdatum. Importerade verifikationer har ett eget datum; Nexvios
    egna använder fakturadatum för inköp och bankdatum för betalningar.
    """
    if entry.entry_date:
        return parse_date_or_none(entry.entry_date)

    if entry.invoice is None:
        return None

    value = entry.invoice.invoice_date

    if entry.kind == "payment" and entry.transaction_id is not None:
        transaction = next(
            (t for t in entry.invoice.transactions if t.id == entry.transaction_id),
            None,
        )

        if transaction is not None:
            value = transaction.date

    return parse_date_or_none(value)


def parse_date_or_none(value: str | None) -> date | None:
    if not value:
        return None

    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def box_for_account(account: str) -> dict | None:
    # Smalaste intervallet först, så att 3004 hamnar i ruta 42 och inte 05
    for box in sorted(VAT_BOXES, key=lambda b: int(b["accounts"][1]) - int(b["accounts"][0])):
        low, high = box["accounts"]

        if low <= account <= high:
            return box

    return None


def build_vat_report(db: Session, user_id: int, start: date, end: date) -> dict:
    entries = (
        db.query(JournalEntryDB)
        .filter(JournalEntryDB.user_id == user_id)
        .all()
    )

    in_period = [
        entry
        for entry in entries
        if (d := entry_date(entry)) is not None and start <= d <= end
    ]

    totals = {box["box"]: 0.0 for box in VAT_BOXES}
    included = []

    for entry in in_period:
        if entry.status != "approved":
            continue

        entry_vat = 0.0

        for line in entry.lines:
            box = box_for_account(line.account)

            if box is None:
                continue

            amount = (
                line.credit - line.debit
                if box["sign"] == "credit"
                else line.debit - line.credit
            )

            totals[box["box"]] += amount

            if box["box"] not in SALES_BOXES:
                entry_vat += amount

        if entry_vat:
            included.append(
                {
                    "journal_id": entry.id,
                    "invoice_id": entry.invoice_id,
                    "verification_number": entry.verification_number,
                    "date": entry_date(entry).isoformat(),
                    "supplier": entry.counterparty,
                    "doc_type": entry.doc_type,
                    "vat": round(entry_vat, 2),
                }
            )

    output_vat = totals["10"] + totals["11"] + totals["12"]
    input_vat = totals["48"]

    drafts = [entry for entry in in_period if entry.status == "draft"]

    # Verifikationer utan datum hamnar inte i någon period och måste rättas
    undated = [entry for entry in entries if entry_date(entry) is None]

    return {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "boxes": [
            {
                "box": box["box"],
                "label": box["label"],
                "amount": round(totals[box["box"]], 2),
            }
            for box in VAT_BOXES
        ],
        # Ruta 49: positivt = att betala, negativt = att få tillbaka
        "net_vat": round(output_vat - input_vat, 2),
        "entries": sorted(included, key=lambda e: e["date"]),
        "drafts_in_period": len(drafts),
        "undated_entries": len(undated),
    }
