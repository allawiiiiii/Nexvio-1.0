from datetime import date

from sqlalchemy.orm import Session

from app.models import InvoiceDB, JournalEntryDB, UserDB
from app.services.vat import entry_date

# Namn på de BAS-konton Nexvio oftast använder. Övriga konton får ett
# generiskt namn; mottagande program använder ändå sin egen kontoplan.
BAS_ACCOUNT_NAMES = {
    "1220": "Inventarier, verktyg och installationer",
    "1229": "Ackumulerade avskrivningar på inventarier, verktyg och installationer",
    "1460": "Lager av handelsvaror",
    "1465": "Lager av varor VMB",
    "1510": "Kundfordringar",
    "1790": "Övriga förutbetalda kostnader och upplupna intäkter",
    "2099": "Årets resultat",
    "2512": "Beräknad inkomstskatt",
    "2990": "Övriga upplupna kostnader och förutbetalda intäkter",
    "1930": "Företagskonto",
    "2440": "Leverantörsskulder",
    "2611": "Utgående moms 25 %",
    "2621": "Utgående moms 12 %",
    "2614": "Utgående moms omvänd betalskyldighet, 25 %",
    "2615": "Utgående moms import av varor, 25 %",
    "2631": "Utgående moms 6 %",
    "2645": "Beräknad ingående moms på förvärv från utlandet",
    "2641": "Debiterad ingående moms",
    "2650": "Redovisningskonto för moms",
    "3001": "Försäljning inom Sverige, 25 % moms",
    "3002": "Försäljning inom Sverige, 12 % moms",
    "3003": "Försäljning inom Sverige, 6 % moms",
    "3004": "Försäljning inom Sverige, momsfri",
    "3211": "Försäljning positiv VMB 25 %",
    "3212": "Försäljning negativ VMB 25 %",
    "4010": "Inköp av handelsvaror i Sverige",
    "4211": "Sålda handelsvaror positiv VMB 25 %",
    "4212": "Sålda handelsvaror negativ VMB 25 %",
    "4515": "Inköp från annat EU-land, 25 %",
    "4531": "Inköp av tjänster från land utanför EU, 25 %",
    "4535": "Inköp av tjänster från annat EU-land, 25 %",
    "4545": "Import, 25 %",
    "4599": "Justering, omvänd moms",
    "5010": "Lokalhyra",
    "5410": "Förbrukningsinventarier",
    "5460": "Förbrukningsmaterial",
    "5800": "Resekostnader",
    "4960": "Förändring av lager av handelsvaror",
    "6110": "Kontorsmateriel",
    "6212": "Mobiltelefon",
    "6230": "Datakommunikation",
    "6540": "IT-tjänster",
    "6570": "Bankkostnader",
    "7832": "Avskrivningar på inventarier, verktyg och installationer",
    "8910": "Skatt som belastar årets resultat",
    "8999": "Årets resultat",
}


def quote(text: str) -> str:
    """SIE-strängar omges av citattecken; citattecken i texten escapas."""
    cleaned = text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")
    return f'"{cleaned}"'


def amount(value: float) -> str:
    return f"{value:.2f}"


def build_sie(db: Session, user: UserDB, year: int) -> tuple[bytes, int]:
    """
    Bygger en SIE 4I-fil (verifikationer för import) med alla bokförda
    verifikationer under kalenderåret. Returnerar filinnehållet i PC8
    (CP437) och antalet verifikationer.
    """
    start = date(year, 1, 1)
    end = date(year, 12, 31)

    entries = (
        db.query(JournalEntryDB)
        .filter(
            JournalEntryDB.user_id == user.id,
            JournalEntryDB.status == "approved",
        )
        .order_by(JournalEntryDB.series, JournalEntryDB.verification_number)
        .all()
    )

    dated = [
        (entry, d)
        for entry in entries
        if (d := entry_date(entry)) is not None and start <= d <= end
    ]

    accounts = sorted({line.account for entry, _ in dated for line in entry.lines})

    rows = [
        "#FLAGGA 0",
        '#PROGRAM "Nexvio" 1.0',
        "#FORMAT PC8",
        f"#GEN {date.today():%Y%m%d}",
        "#SIETYP 4",
        f"#FNAMN {quote(user.name)}",
        f"#RAR 0 {start:%Y%m%d} {end:%Y%m%d}",
        "#KPTYP BAS2014",
    ]

    for account in accounts:
        name = BAS_ACCOUNT_NAMES.get(account, f"Konto {account}")
        rows.append(f"#KONTO {account} {quote(name)}")

    for entry, d in dated:
        if entry.invoice is None:
            text = entry.text or ""
        else:
            if entry.kind == "payment":
                kind = "Betalning"
            elif entry.invoice.doc_type == "receipt":
                kind = "Kvitto"
            elif entry.invoice.doc_type == "sales_invoice":
                kind = "Kundfaktura"
            else:
                kind = "Leverantörsfaktura"

            text = f"{kind} {entry.invoice.supplier}"

            if entry.invoice.invoice_number:
                text += f" {entry.invoice.invoice_number}"

        rows.append("")
        rows.append(f"#VER {entry.series} {entry.verification_number} {d:%Y%m%d} {quote(text)}")
        rows.append("{")

        for line in entry.lines:
            # Debet är positivt och kredit negativt i SIE
            value = line.debit - line.credit
            rows.append(f"   #TRANS {line.account} {{}} {amount(value)}")

        rows.append("}")

    content = "\r\n".join(rows) + "\r\n"

    return content.encode("cp437", errors="replace"), len(dated)
