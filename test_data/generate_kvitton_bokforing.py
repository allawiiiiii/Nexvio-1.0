"""
Skapar realistiska testkvitton för att prova bokföring och momsberäkning,
samt facit med rimligt konto och förväntad moms per kvartal.

Butikerna är påhittade, organisationsnumren ogiltiga och varje kvitto har
en rad som märker det som testkvitto. Bara för testkonton.

Kör i backend-containern, där PyMuPDF finns:
    docker compose exec backend python test_data/generate_kvitton_bokforing.py
"""

import csv
from pathlib import Path

import fitz  # PyMuPDF

OUTPUT = Path(__file__).parent / "kvitton_bokforing"

WIDTH = 300
MARGIN = 18


def row(name, gross, rate, detail=None):
    return {"name": name, "gross": gross, "rate": rate, "detail": detail}


STORMARKNAD = ("Stormarknad Hagaberg", "Hagabergsvägen 14", "Handla lokalt!")
KONTOR = ("Kontorshuset Norden", "Industrigatan 8", "Öppet köp 30 dagar")
BENSIN = ("Drivkraft Bensin", "Motorvägen 2", "Kör försiktigt!")
TAXI = ("Taxi Stadsresan", "Centralplan 1", "Tack för resan")
PENSIONAT = ("Pensionat Sjöliden", "Sjövägen 22", "Välkommen åter")
RESTAURANG = ("Restaurang Vinkällaren", "Gamla torget 5", "Tack för besöket")
BOKHANDEL = ("Bokhandel Läslyckan", "Kyrkogatan 3", "Läs mer!")
ELEKTRONIK = ("Elektronikbolaget Max", "Handelsvägen 40", "Spara kvittot som garanti")
PARKERING = ("Citypark Parkering", "Parkgatan 1", "Automat 12")
FORSAKRING = ("Trygghet Försäkringsbyrå", "Bankgatan 9", "Försäkring är momsfri")
HOTELL_DE = ("Hotel Am Spree", "Uferstrasse 3, Berlin", "Danke!")

# account: ett rimligt konto. deductible: avdragsgill moms om den skiljer sig
# från kvittots moms. note: vad som är svårt med kvittot.
RECEIPTS = [
    dict(n=1, shop=STORMARKNAD, date="2026-08-04", account="5460", items=[row("Kaffe mörkrost", 89.90, 12), row("Fikabröd", 45.00, 12), row("Diskmedel", 39.90, 25), row("Hushållspapper", 64.00, 25)], note="Två momssatser på samma kvitto"),
    dict(n=2, shop=KONTOR, date="2026-08-06", account="6110", items=[row("Kopieringspapper A4", 499.00, 25, "5 fp x 99,80"), row("Pärmar 10-pack", 129.00, 25)]),
    dict(n=3, shop=BENSIN, date="2026-08-11", account="5611", items=[row("Bensin 95", 824.37, 25, "45,32 l x 18,19")], rotate=2),
    dict(n=4, shop=TAXI, date="2026-08-13", account="5800", items=[row("Resa flygplatsen", 286.00, 6)], note="6 % moms"),
    dict(n=5, shop=PENSIONAT, date="2026-08-19", account="5831", items=[row("Logi 1 natt", 1450.00, 12)], note="12 % moms"),
    dict(n=6, shop=RESTAURANG, date="2026-08-19", account="5831", items=[row("Dagens lunch", 165.00, 12)], dim=True, note="Måltid på tjänsteresa. AI:n kan inte veta det och kan föreslå representation"),
    dict(n=7, shop=BOKHANDEL, date="2026-08-25", account="6970", items=[row("Handbok i redovisning", 459.00, 6)], note="6 % moms"),
    dict(n=8, shop=STORMARKNAD, date="2026-09-02", account="5460", items=[row("Kaffe mörkrost", 89.90, 12), row("Toalettpapper", 79.00, 25)], rotate=-3, note="Känd leverantör"),
    dict(n=9, shop=ELEKTRONIK, date="2026-09-08", account="5410", items=[row("Bildskärm 27 tum", 2490.00, 25), row("HDMI-kabel", 149.00, 25)], note="Inventarie under gränsen för avskrivning"),
    dict(n=10, shop=RESTAURANG, date="2026-09-15", account="6072", deductible=92.00, items=[row("Kundmiddag mat", 790.00, 12, "2 x 395,00"), row("Vin glas", 258.00, 25, "2 x 129,00")], note="SVÅR: representation för 2 personer. Ska alltid flaggas. Avdraget är begränsat, här schablon 46 kr per person. Kontrollera med revisorn"),
    dict(n=11, shop=PARKERING, date="2026-09-22", account="5800", items=[row("Parkering 3 tim", 72.00, 25)], note="5619 är också rimligt"),
    dict(n=12, shop=STORMARKNAD, date="2026-09-30", account="5460", items=[row("Rengöringsmedel", 58.00, 25), row("Mjölk", 19.90, 12)], note="Sista dagen i Q3"),
    dict(n=13, shop=KONTOR, date="2026-10-01", account="6110", items=[row("Toner svart", 1295.00, 25)], note="Första dagen i Q4"),
    dict(n=14, shop=BENSIN, date="2026-10-07", account="5611", items=[row("Bensin 95", 712.90, 25, "38,75 l x 18,40")], dim=True, rotate=-2),
    dict(n=15, shop=TAXI, date="2026-10-14", account="5800", items=[row("Resa stationen", 198.00, 6)]),
    dict(n=16, shop=HOTELL_DE, date="2026-10-20", account="5832", currency="EUR", deductible=0.0, items=[row("Zimmer 1 Nacht", 129.00, 7)], note="SVÅR: euro och tysk moms. Går inte att bokföra förrän beloppet är angivet i kronor (1 468,35 på bankraden). Ingen moms dras av"),
    dict(n=17, shop=FORSAKRING, date="2026-10-22", account="6310", items=[row("Företagsförsäkring", 1200.00, 0)], note="Momsfritt: ska flaggas som ingen moms, men är rätt"),
    dict(n=18, shop=PENSIONAT, date="2026-10-27", account="5831", items=[row("Logi 1 natt", 1180.00, 12)], note="Känd leverantör"),
    dict(n=19, shop=BOKHANDEL, date="2026-10-29", account="6970", items=[row("Tidskrift Ekonomi", 149.00, 6)], note="Känd leverantör"),
    dict(n=20, shop=KONTOR, date="2026-10-30", account="6110", items=[row("RETUR Pärmar 10-pack", -129.00, 25)], note="SVÅR: retur med negativt belopp. Minskar momsen. Rätt bokning: debet 1930, kredit 6110 och 2641"),
]


def money(value):
    return f"{value:,.2f}".replace(",", " ").replace(".", ",")


def vat_table(receipt):
    rows = {}

    for i in receipt["items"]:
        vat = i["gross"] * i["rate"] / (100 + i["rate"])
        current = rows.setdefault(i["rate"], {"gross": 0.0, "vat": 0.0})
        current["gross"] += i["gross"]
        current["vat"] += vat

    return {
        rate: {"gross": round(r["gross"], 2), "vat": round(r["vat"], 2), "net": round(r["gross"] - round(r["vat"], 2), 2)}
        for rate, r in rows.items()
    }


def totals(receipt):
    table = vat_table(receipt)
    gross = round(sum(r["gross"] for r in table.values()), 2)
    vat = round(sum(r["vat"] for r in table.values()), 2)

    return gross, vat


def draw(receipt):
    name, street, slogan = receipt["shop"]
    number = receipt["n"]
    gross, _ = totals(receipt)
    currency = receipt.get("currency", "SEK")

    lines = [
        (name.center(30), 12),
        (street.center(38), 8),
        (f"Org.nr 000000-{number:04}".center(38), 8),
        ("", 4),
        (f"{receipt['date']}  {10 + number % 9}:{number * 2 + 11}   Kassa {number % 4 + 1}", 8),
        (f"Kvitto {4000 + number * 37}", 8),
        ("-" * 42, 8),
    ]

    for i in receipt["items"]:
        if i["detail"]:
            lines.append((f"  {i['detail']}", 7))

        lines.append((f"{i['name'][:27]:<28}{money(i['gross']):>11}", 8.5))

    lines += [
        ("-" * 42, 8),
        (f"{'ATT BETALA ' + currency:<22}{money(gross):>12}", 11),
        ("", 4),
        (f"{'Moms %':<9}{'Moms':>10}{'Netto':>11}{'Brutto':>11}", 8),
    ]

    for rate, r in sorted(vat_table(receipt).items(), reverse=True):
        lines.append((f"{str(rate) + ' %':<9}{money(r['vat']):>10}{money(r['net']):>11}{money(r['gross']):>11}", 8))

    lines += [
        ("", 4),
        ("Kort     ************0000", 8),
        (f"Ref {100000 + number * 913}  Godkänt", 8),
        ("", 4),
        (slogan.center(38), 8),
        ("Testkvitto - ej giltigt underlag".center(42), 7),
    ]

    height = sum(size + 5 for _, size in lines) + 2 * MARGIN

    document = fitz.open()
    page = document.new_page(width=WIDTH, height=height)

    # Kvittopapper är sällan helt vitt
    page.draw_rect(page.rect, fill=(0.97, 0.96, 0.93), width=0)

    y = MARGIN

    for text, size in lines:
        y += size + 5

        if text:
            page.insert_text((MARGIN, y), text, fontname="cour", fontsize=size)

    return page


def write(receipt):
    page = draw(receipt)
    matrix = fitz.Matrix(170 / 72, 170 / 72)

    if receipt.get("rotate"):
        matrix.prerotate(receipt["rotate"])

    pixmap = page.get_pixmap(matrix=matrix, colorspace=fitz.csRGB, alpha=False)

    if receipt.get("dim"):
        pixmap.gamma_with(1.5)
        pixmap.tint_with(0x282018, 0xCFC6B0)

    name = f"r{receipt['n']:02}_{receipt['shop'][0].split()[0].lower()}.jpg"
    name = name.translate(str.maketrans("åäö", "aao"))

    pixmap.save(OUTPUT / name, jpg_quality=78)

    return name


def quarter(date_text):
    return "Q3" if date_text < "2026-10-01" else "Q4"


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)

    box48 = {"Q3": 0.0, "Q4": 0.0}
    receipt_vat = {"Q3": 0.0, "Q4": 0.0}

    with open(OUTPUT / "facit.csv", "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file, delimiter=";")
        writer.writerow(["fil", "butik", "datum", "kvartal", "totalt", "moms på kvittot", "avdragsgill moms", "valuta", "rimligt konto", "notering"])

        for receipt in RECEIPTS:
            gross, vat = totals(receipt)
            deductible = receipt.get("deductible", vat)
            q = quarter(receipt["date"])

            box48[q] += deductible
            receipt_vat[q] += vat if receipt.get("currency") is None else 0

            writer.writerow([
                write(receipt),
                receipt["shop"][0],
                receipt["date"],
                q,
                money(gross),
                money(vat),
                money(deductible),
                receipt.get("currency", "SEK"),
                receipt["account"],
                receipt.get("note", ""),
            ])

    with open(OUTPUT / "facit_moms.csv", "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file, delimiter=";")
        writer.writerow(["kvartal", "ruta 48 rätt avdragen moms", "ruta 48 om all svensk kvittomoms dras av"])

        for q in ("Q3", "Q4"):
            writer.writerow([q, money(round(box48[q], 2)), money(round(receipt_vat[q], 2))])

    print("Klart:", len(RECEIPTS), "kvitton")
    print("Ruta 48 rätt:", {q: round(v, 2) for q, v in box48.items()})
    print("Ruta 48 all svensk kvittomoms:", {q: round(v, 2) for q, v in receipt_vat.items()})


if __name__ == "__main__":
    main()
