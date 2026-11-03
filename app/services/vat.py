from datetime import date

from sqlalchemy.orm import Session

from app.models import JournalEntryDB

# Rutor i Skatteverkets momsdeklaration och BAS-kontointervallen som hör till dem.
# "sign" anger vilken sida som ökar beloppet: credit för försäljning och
# utgående moms, debit för ingående moms.
VAT_BOXES = [
    {"box": "05", "label": "Momspliktig försäljning", "accounts": ("3000", "3799"), "sign": "credit"},
    # Ruta 07 är vinstmarginalen minus momsen, och konto 3211 är redan utan moms.
    # Konton för negativ marginal (3212, 4212) ingår inte: de ger underlag 0.
    {"box": "07", "label": "Vinstmarginalbeskattning, underlag", "accounts": ("3211", "3211"), "sign": "credit"},
    {"box": "07", "label": "Vinstmarginalbeskattning, underlag", "accounts": ("4211", "4211"), "sign": "credit"},
    {"box": "10", "label": "Utgående moms 25 %", "accounts": ("2610", "2619"), "sign": "credit"},
    {"box": "11", "label": "Utgående moms 12 %", "accounts": ("2620", "2629"), "sign": "credit"},
    {"box": "12", "label": "Utgående moms 6 %", "accounts": ("2630", "2639"), "sign": "credit"},
    {"box": "20", "label": "Inköp av varor från annat EU-land", "accounts": ("4515", "4518"), "sign": "debit"},
    {"box": "21", "label": "Inköp av tjänster från annat EU-land", "accounts": ("4535", "4538"), "sign": "debit"},
    {"box": "22", "label": "Inköp av tjänster från land utanför EU", "accounts": ("4531", "4533"), "sign": "debit"},
    {"box": "30", "label": "Utgående moms 25 % på inköp", "accounts": ("2614", "2614"), "sign": "credit"},
    {"box": "31", "label": "Utgående moms 12 % på inköp", "accounts": ("2624", "2624"), "sign": "credit"},
    {"box": "32", "label": "Utgående moms 6 % på inköp", "accounts": ("2634", "2634"), "sign": "credit"},
    {"box": "35", "label": "Försäljning av varor till annat EU-land", "accounts": ("3108", "3108"), "sign": "credit"},
    {"box": "36", "label": "Försäljning av varor utanför EU", "accounts": ("3105", "3105"), "sign": "credit"},
    {"box": "39", "label": "Försäljning av tjänster till annat EU-land", "accounts": ("3308", "3308"), "sign": "credit"},
    {"box": "40", "label": "Övrig försäljning av tjänster utomlands", "accounts": ("3305", "3305"), "sign": "credit"},
    {"box": "42", "label": "Momsfri försäljning", "accounts": ("3004", "3004"), "sign": "credit"},
    {"box": "48", "label": "Ingående moms att dra av", "accounts": ("2640", "2649"), "sign": "debit"},
    {"box": "50", "label": "Beskattningsunderlag vid import", "accounts": ("4545", "4547"), "sign": "debit"},
    {"box": "60", "label": "Utgående moms 25 % på import", "accounts": ("2615", "2615"), "sign": "credit"},
    {"box": "61", "label": "Utgående moms 12 % på import", "accounts": ("2625", "2625"), "sign": "credit"},
    {"box": "62", "label": "Utgående moms 6 % på import", "accounts": ("2635", "2635"), "sign": "credit"},
]

# Konton som inte ingår i någon ruta trots att de ligger i ett intervall
EXCLUDED_ACCOUNTS = {"3212"}

# Rutor med underlag, inte moms
BASE_BOXES = {"05", "07", "20", "21", "22", "35", "36", "39", "40", "42", "50"}

# Rutor med moms att betala
OUTPUT_BOXES = ("10", "11", "12", "30", "31", "32", "60", "61", "62")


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
    if account in EXCLUDED_ACCOUNTS:
        return None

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

            if box["box"] not in BASE_BOXES:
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

    output_vat = sum(totals[box] for box in OUTPUT_BOXES)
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
            # En ruta kan hämta från flera kontointervall men visas en gång
            for box in {b["box"]: b for b in VAT_BOXES}.values()
        ],
        # Ruta 49: positivt = att betala, negativt = att få tillbaka
        "net_vat": round(output_vat - input_vat, 2),
        "entries": sorted(included, key=lambda e: e["date"]),
        "drafts_in_period": len(drafts),
        "undated_entries": len(undated),
    }
