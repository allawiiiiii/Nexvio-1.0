"""
Skapar påhittade testkvitton för Nexvio samt en facit-fil.

Butikerna finns inte på riktigt och varje kvitto är märkt TESTKVITTO.
De ska bara användas på ett testkonto, aldrig i riktig bokföring.

Kör i backend-containern, där PyMuPDF finns:
    docker compose exec backend python test_data/generate_kvitton.py
"""

import csv
import shutil
from pathlib import Path

import fitz  # PyMuPDF

OUTPUT = Path(__file__).parent / "kvitton"

WIDTH = 300
LINE = 14
MARGIN = 20


def item(name, gross, rate):
    return {"name": name, "gross": gross, "rate": rate}


# file: filnamn utan ändelse
# fmt: jpg, png, pdf (med text) eller scan (PDF med bara en bild)
# rotate/dim/dpi: efterliknar sämre mobilfoton
# expect: vad Nexvio bör göra med kvittot första gången
RECEIPTS = [
    dict(file="k01_stadsbutiken", store="Stadsbutiken", date="2026-07-03", items=[item("Kaffe", 64.90, 12), item("Kopieringspapper", 89.00, 25)], expect="Ny leverantör. Två momssatser"),
    dict(file="k02_stadsbutiken_ab", store="Stadsbutiken AB", date="2026-07-17", items=[item("Städmaterial", 249.00, 25)], expect="Samma leverantör som k01"),
    dict(file="k03_stadsbutiken_sned", store="Stadsbutiken", date="2026-08-07", items=[item("Städmaterial", 199.00, 25)], rotate=3, expect="Sned bild, samma leverantör"),
    dict(file="k04_stadsbutiken_mork", store="Stadsbutiken", date="2026-09-04", items=[item("Kopieringspapper", 129.00, 25)], dim=True, expect="Mörk bild, samma leverantör"),
    dict(file="k05_kontorshornan", store="Kontorshörnan", date="2026-07-08", items=[item("Pärmar 10 st", 345.00, 25)], expect="Ny leverantör"),
    dict(file="k06_kontorshornan_pdf", store="Kontorshörnan", date="2026-08-19", items=[item("Toner", 899.00, 25)], fmt="pdf", expect="PDF med text"),
    dict(file="k07_bensinmacken", store="Bensinmacken Norr", date="2026-07-11", items=[item("Bensin 95 41,25 l", 742.50, 25)], expect="Ny leverantör"),
    dict(file="k08_bensinmacken_sned", store="Bensinmacken Norr", date="2026-08-22", items=[item("Bensin 95 33,10 l", 612.30, 25)], rotate=-4, expect="Sned bild, samma leverantör"),
    dict(file="k09_cafe_lindgarden", store="Café Lindgården", date="2026-07-15", items=[item("Lunch 2 st", 278.00, 12)], expect="12 % moms"),
    dict(file="k10_ekan_kundlunch", store="Lunchrestaurang Ekan", date="2026-09-10", items=[item("Kundlunch 3 st", 540.00, 12)], expect="12 % moms. Representation, kontot måste väljas med omsorg"),
    dict(file="k11_bokhandeln", store="Bokhandeln Pennan", date="2026-08-02", items=[item("Fackbok bokföring", 389.00, 6)], expect="6 % moms"),
    dict(file="k12_parkering", store="Parkering Centrum", date="2026-07-22", items=[item("Parkering 2 tim", 60.00, 0)], expect="Ingen moms: ska flaggas"),
    dict(file="k13_taxi", store="Taxi Väst", date="2026-08-14", items=[item("Resa Centrum-Flygplatsen", 312.00, 6)], expect="6 % moms"),
    dict(file="k14_hotell_skannad", store="Hotell Strandvik", date="2026-09-16", items=[item("Logi 1 natt", 1290.00, 12)], fmt="scan", expect="Skannad PDF utan text"),
    dict(file="k15_teknikhallen_lagupplost", store="Teknikhallen", date="2026-09-01", items=[item("USB-hubb", 499.00, 25)], dpi=60, expect="Låg upplösning: kan bli svår att läsa"),
    dict(file="k16_jarnboden_utan_datum", store="Järnboden", date=None, items=[item("Skruv och plugg", 158.00, 25)], expect="Datum saknas: ska flaggas"),
    dict(file="k17_berlin_eur", store="Berlin Bürobedarf", date="2026-08-27", items=[item("Notizbücher", 24.90, 19)], currency="EUR", expect="Annan valuta: ska flaggas"),
    dict(file="k18_kontorshornan_omfotad", store="Kontorshörnan", date="2026-07-08", items=[item("Pärmar 10 st", 345.00, 25)], rotate=2, dim=True, expect="Samma kvitto som k05, nytt foto: möjlig dubblett"),
    dict(file="k19_cafe_mork_sned", store="Café Lindgården", date="2026-09-12", items=[item("Fika 4 st", 96.00, 12)], rotate=-2, dim=True, expect="Mörk och sned bild, samma leverantör som k09"),
]

# Exakt samma fil som k01 under ett annat namn: ska nekas som redan uppladdad
EXACT_COPY = ("k01_stadsbutiken.jpg", "k20_samma_fil_som_k01.jpg")


def money(value):
    return f"{value:.2f}".replace(".", ",")


def totals(receipt):
    gross = round(sum(i["gross"] for i in receipt["items"]), 2)
    vat_rows = {}

    for i in receipt["items"]:
        vat_rows[i["rate"]] = vat_rows.get(i["rate"], 0) + i["gross"] * i["rate"] / (100 + i["rate"])

    vat_rows = {rate: round(vat, 2) for rate, vat in vat_rows.items()}

    return gross, vat_rows, round(sum(vat_rows.values()), 2)


def draw(receipt):
    gross, vat_rows, _ = totals(receipt)
    currency = receipt.get("currency", "SEK")
    number = "".join(ch for ch in receipt["file"] if ch.isdigit())[:2]

    lines = [
        ("TESTKVITTO - EJ GILTIGT", 9),
        ("", 6),
        (receipt["store"], 14),
        ("Testgatan 1, 000 00 Testorten", 8),
        ("Org.nr 000000-00" + number, 8),
        ("", 6),
    ]

    if receipt["date"]:
        lines.append((f"Datum: {receipt['date']}  Kl 12:{number}", 9))

    lines += [(f"Kvitto nr: T{number}{number}", 9), ("-" * 40, 9)]

    for i in receipt["items"]:
        lines.append((f"{i['name'][:26]:<27}{money(i['gross']):>12}", 9))

    lines += [("-" * 40, 9), (f"{'TOTALT ' + currency:<27}{money(gross):>12}", 11), ("", 6)]

    for rate, vat in sorted(vat_rows.items(), reverse=True):
        if rate:
            lines.append((f"{'Varav moms ' + str(rate) + ' %':<27}{money(vat):>12}", 9))

    lines += [("", 6), ("Kort ************0000", 9), ("Tack för besöket!", 9), ("TESTKVITTO - EJ GILTIGT", 9)]

    height = sum(size + 5 for _, size in lines) + 2 * MARGIN

    document = fitz.open()
    page = document.new_page(width=WIDTH, height=height)
    y = MARGIN

    for text, size in lines:
        y += size + 5

        if text:
            page.insert_text((MARGIN, y), text, fontname="cour", fontsize=size * 0.95)

    return document, page


def photo(page, receipt):
    """Renderar kvittot som en bild, med de brister ett mobilfoto kan ha."""
    zoom = receipt.get("dpi", 170) / 72
    matrix = fitz.Matrix(zoom, zoom)

    if receipt.get("rotate"):
        matrix.prerotate(receipt["rotate"])

    pixmap = page.get_pixmap(matrix=matrix, colorspace=fitz.csRGB, alpha=False)

    if receipt.get("dim"):
        pixmap.gamma_with(1.8)
        pixmap.tint_with(0x201810, 0xB8AE98)

    return pixmap


def write(receipt):
    document, page = draw(receipt)
    fmt = receipt.get("fmt", "jpg")

    if fmt == "pdf":
        path = OUTPUT / f"{receipt['file']}.pdf"
        document.save(path)
    elif fmt == "scan":
        image = photo(page, receipt)
        scanned = fitz.open()
        scanned_page = scanned.new_page(width=page.rect.width, height=page.rect.height)
        scanned_page.insert_image(scanned_page.rect, pixmap=image)
        path = OUTPUT / f"{receipt['file']}.pdf"
        scanned.save(path)
    else:
        path = OUTPUT / f"{receipt['file']}.{fmt}"
        photo(page, receipt).save(path, jpg_quality=75) if fmt == "jpg" else photo(page, receipt).save(path)

    return path.name


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)

    with open(OUTPUT / "facit.csv", "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file, delimiter=";")
        writer.writerow(["fil", "leverantör", "datum", "totalt", "moms", "valuta", "förväntat"])

        for receipt in RECEIPTS:
            name = write(receipt)
            gross, _, vat = totals(receipt)

            writer.writerow([
                name,
                receipt["store"],
                receipt["date"] or "",
                money(gross),
                money(vat),
                receipt.get("currency", "SEK"),
                receipt["expect"],
            ])

        shutil.copyfile(OUTPUT / EXACT_COPY[0], OUTPUT / EXACT_COPY[1])
        writer.writerow([EXACT_COPY[1], "", "", "", "", "", "Exakt samma fil som k01: ska inte läsas in igen"])

    print(f"Klart: {len(list(OUTPUT.glob('k*')))} kvitton i {OUTPUT}")


if __name__ == "__main__":
    main()
