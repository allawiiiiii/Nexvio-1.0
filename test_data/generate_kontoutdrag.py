"""
Skapar ett påhittat kontoutdrag som hör ihop med testkvittona i test_data/kvitton.

Layouten följer det format Nexvios inläsning förstår idag. Den är inte en kopia
av någon riktig banks utdrag, så den visar inte att Swedbanks utdrag fungerar.

Kör i backend-containern, där PyMuPDF finns:
    docker compose exec backend python test_data/generate_kontoutdrag.py
"""

from pathlib import Path

import fitz  # PyMuPDF

OUTPUT = Path(__file__).parent / "kontoutdrag_test_q3_2026.pdf"

OPENING_BALANCE = 50000.00

# (datum, text, belopp). Kommentaren visar vilket testkvitto raden hör till.
ROWS = [
    ("2026-07-01", "BG INBET ALFA TEST AB", 25000.00),
    ("2026-07-03", "KORTKOP STADSBUTIKEN", -153.90),  # k01
    ("2026-07-08", "KORTKOP KONTORSHORNAN", -345.00),  # k05 eller k18, inte båda
    ("2026-07-11", "KORTKOP BENSINMACKEN NORR", -742.50),  # k07
    ("2026-07-15", "KORTKOP CAFE LINDGARDEN", -278.00),  # k09
    ("2026-07-17", "KORTKOP STADSBUTIKEN", -249.00),  # k02
    ("2026-07-22", "KORTKOP PARKERING CENTRUM", -60.00),  # k12
    ("2026-07-25", "BG HYRA LOKAL", -8000.00),  # inget kvitto
    ("2026-07-30", "KORTKOP JARNBODEN", -158.00),  # k16
    ("2026-08-02", "KORTKOP BOKHANDELN PENNAN", -389.00),  # k11
    ("2026-08-07", "KORTKOP STADSBUTIKEN", -199.00),  # k03
    ("2026-08-14", "KORTKOP TAXI VAST", -312.00),  # k13
    ("2026-08-19", "KORTKOP KONTORSHORNAN", -899.00),  # k06
    ("2026-08-22", "KORTKOP BENSINMACKEN NORR", -612.30),  # k08
    ("2026-08-25", "BG HYRA LOKAL", -8000.00),  # inget kvitto
    ("2026-08-27", "KORTKOP BERLIN BUROBEDARF EUR", -276.40),  # k17: 24,90 EUR växlat, matchar inte
    ("2026-09-01", "KORTKOP TEKNIKHALLEN", -499.00),  # k15
    ("2026-09-02", "SWISH OKAND MOTTAGARE", -333.00),  # inget kvitto
    ("2026-09-04", "KORTKOP STADSBUTIKEN", -129.00),  # k04
    ("2026-09-10", "KORTKOP LUNCHRESTAURANG EKAN", -540.00),  # k10
    ("2026-09-12", "KORTKOP CAFE LINDGARDEN", -96.00),  # k19
    ("2026-09-16", "KORTKOP HOTELL STRANDVIK", -1290.00),  # k14
    ("2026-09-25", "BG HYRA LOKAL", -8000.00),  # inget kvitto
    ("2026-09-30", "BANKAVGIFT KVARTAL", -95.00),  # inget kvitto
]


def money(value: float) -> str:
    text = f"{abs(value):,.2f}".replace(",", " ").replace(".", ",")
    return f"-{text}" if value < 0 else text


def main():
    document = fitz.open()
    page = document.new_page(width=595, height=842)

    def write(y, text, size=9):
        page.insert_text((36, y), text, fontname="cour", fontsize=size)

    write(50, "TESTKONTOUTDRAG - EJ GILTIGT", 12)
    write(70, "Testbanken  Foretagskonto 0000-0000000  Exempel AB")
    write(84, "Period 2026-07-01 - 2026-09-30")
    write(112, f"{'Bokf.datum':<11}{'Tran.datum':<11}{'Valutadatum':<12}{'Beskrivning':<31}{'Belopp':>10}{'Saldo':>12}", 8)

    balance = OPENING_BALANCE
    y = 130

    for date, text, amount in ROWS:
        balance = round(balance + amount, 2)
        write(y, f"{date:<11}{date:<11}{date:<12}{text:<31}{money(amount):>10}{money(balance):>12}", 8)
        y += 15

    write(y + 15, f"Ingaende saldo {money(OPENING_BALANCE)}   Utgaende saldo {money(balance)}")
    write(y + 30, "TESTKONTOUTDRAG - EJ GILTIGT", 12)

    document.save(OUTPUT)
    print(f"Klart: {OUTPUT.name}, {len(ROWS)} rader, utgående saldo {money(balance)}")


if __name__ == "__main__":
    main()
