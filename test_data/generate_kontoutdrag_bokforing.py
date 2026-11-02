"""
Skapar ett påhittat kontoutdrag för augusti-oktober 2026 som hör ihop med
testkvittona i test_data/kvitton_bokforing.

Kör i backend-containern, där PyMuPDF finns:
    docker compose exec backend python test_data/generate_kontoutdrag_bokforing.py
"""

from pathlib import Path

from generate_kontoutdrag import write_statement

OUTPUT = Path(__file__).parent / "kontoutdrag_aug_okt_2026.pdf"

# (köpdatum, dagar tills banken bokför, text, belopp).
# Kommentaren visar vilket testkvitto raden hör till.
ROWS = [
    ("2026-08-03", 0, "BG INBET KUND ALFA AB", 30000.00),  # inbetalning, inget kvitto
    ("2026-08-04", 2, "KORTKOP STORMARKNAD HAGABERG", -238.80),  # r01
    ("2026-08-06", 1, "KORTKOP KONTORSHUSET NORDEN", -628.00),  # r02
    ("2026-08-11", 2, "KORTKOP DRIVKRAFT BENSIN", -824.37),  # r03
    ("2026-08-13", 3, "KORTKOP TAXI STADSRESAN", -286.00),  # r04
    ("2026-08-19", 1, "KORTKOP PENSIONAT SJOLIDEN", -1450.00),  # r05
    # r06 saknar bankrad: lunchen är tänkt som betald privat
    ("2026-08-25", 2, "KORTKOP BOKHANDEL LASLYCKAN", -459.00),  # r07
    ("2026-08-25", 0, "BG HYRA LOKAL", -8000.00),  # inget kvitto
    ("2026-09-02", 4, "KORTKOP STORMARKNAD HAGABERG", -168.90),  # r08
    ("2026-09-08", 1, "KORTKOP ELEKTRONIKBOLAGET MAX", -2639.00),  # r09
    ("2026-09-15", 2, "KORTKOP REST VINKALLAREN", -1048.00),  # r10
    ("2026-09-18", 0, "SWISH OKAND MOTTAGARE", -450.00),  # inget kvitto
    ("2026-09-22", 1, "KORTKOP CITYPARK PARKERING", -72.00),  # r11
    ("2026-09-25", 0, "BG HYRA LOKAL", -8000.00),  # inget kvitto
    ("2026-09-30", 2, "KORTKOP STORMARKNAD HAGABERG", -77.90),  # r12: bokförs av banken i Q4, kvittot hör till Q3
    ("2026-10-01", 3, "KORTKOP KONTORSHUSET NORDEN", -1295.00),  # r13
    ("2026-10-07", 1, "KORTKOP DRIVKRAFT BENSIN", -712.90),  # r14
    ("2026-10-14", 2, "KORTKOP TAXI STADSRESAN", -198.00),  # r15
    ("2026-10-20", 5, "KORTKOP HOTEL AM SPREE EUR", -1468.35),  # r16: 129 EUR växlat, matchar inte
    ("2026-10-22", 0, "BG TRYGGHET FORSAKRINGSBYRA", -1200.00),  # r17
    ("2026-10-25", 0, "BG HYRA LOKAL", -8000.00),  # inget kvitto
    ("2026-10-26", 1, "KORTKOP ANNAN BUTIK", -165.00),  # fälla: samma belopp som r06 men två månader senare
    ("2026-10-27", 2, "KORTKOP PENSIONAT SJOLIDEN", -1180.00),  # r18
    ("2026-10-29", 1, "KORTKOP BOKHANDEL LASLYCKAN", -149.00),  # r19
    ("2026-10-30", 2, "KORTRETUR KONTORSHUSET NORDEN", 129.00),  # r20: pengarna kommer tillbaka
    ("2026-10-30", 1, "BANKAVGIFT KVARTAL", -95.00),  # inget kvitto
]


if __name__ == "__main__":
    write_statement(ROWS, OUTPUT, 40000.00, "2026-08-01 - 2026-11-01")
