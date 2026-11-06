"""Påhittade kontoutdrag i samma uppställning som den maskerade riktiga filen."""
import os
import sys
import tempfile

# Varje test får en egen tom databas
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["OPENAI_API_KEY"] = "ingen-riktig-nyckel"
sys.path.insert(0, ROOT)
os.chdir(ROOT)

import io


from fastapi.testclient import TestClient

from app.core.security import create_access_token, hash_password
from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import InvoiceDB, TransactionDB, UserDB
from app.services import statement_parser
from app.services.statement_parser import extract_text, parse_transactions

fails = 0


def check(name, cond, extra=""):
    global fails
    print(("OK  " if cond else "FEL ") + name, extra if not cond else "")
    fails += 0 if cond else 1


SWED = """2026-11-04 12:00 SEK
Transaktioner
Testbolaget AB Organisationsnummer 556000-0000
Företagskonto Transaktioner (SEK)
Testbolaget AB 556000- 8000-0,000 000 000-0 Transaktioner
0000
Sökresultat transaktioner från senaste perioden
Bokf. datum Tran. datum Valutadatum Transaktionstyp Referens Belopp (SEK)
SHELL STOCKHOLM
2026-10-03 2026-10-02 Kortköp/uttag -450,00
ODENGATAN K1234
BURGER KING
2026-10-05 2026-10-04 Kortköp/uttag -129,50
SOLNA K1234
SEB4 BILTEMA-AB
2026-10-07 2026-10-06 2026-10-07 Kortköp/uttag -999,99
12345 K1234
2026-10-09 2026-10-09 2026-10-09 Överföring 1234567 -123 456,78
2026-10-10 2026-10-10 2026-10-10 Insättning 7654321 62 500,00
Sida 1 av 2"""

rows = parse_transactions(SWED)
check("fem rader", len(rows) == 5, rows)
check("kort: datum", rows[0]["date"] == "2026-10-03")
check("kort: belopp", rows[0]["amount"] == -450)
check("kort: text från båda raderna", "SHELL STOCKHOLM" in rows[0]["description"] and "ODENGATAN K1234" in rows[0]["description"] and "Kortköp" in rows[0]["description"], rows[0])
check("kort 2 får rätt text", "BURGER KING" in rows[1]["description"] and "SOLNA" in rows[1]["description"] and "SHELL" not in rows[1]["description"], rows[1])
check("tre datum", rows[2]["date"] == "2026-10-07" and rows[2]["amount"] == -999.99 and "SEB4 BILTEMA-AB" in rows[2]["description"])
check("tusental med mellanslag", rows[3]["amount"] == -123456.78, rows[3])
check("referens blandas inte in i beloppet", "1234567" in rows[3]["description"])
check("insättning", rows[4]["amount"] == 62500 and "7654321" in rows[4]["description"], rows[4])
check("inget saldo", rows[0]["balance"] is None)
check("sidhuvud inte i text", not any("Transaktioner" in r["description"] or "Sida" in r["description"] for r in rows), [r["description"] for r in rows])

OLD = "Bokf. datum Tran. datum Valutadatum Beskrivning Belopp Saldo\n2026-08-01 2026-08-01 2026-08-01 Telia Sverige AB -899,00 12 345,50\n2026-08-02 2026-08-02 2026-08-02 Kund AB 1 000,00 13 345,50\n2026-08-03 2026-08-03 2026-08-03 Hyra -20 000,00 -6 654,50"
rows = parse_transactions(OLD)
check("gammalt format med saldo", len(rows) == 3 and rows[0]["balance"] == 12345.5 and rows[1]["amount"] == 1000 and rows[2]["balance"] == -6654.5, rows)
check("gammalt format: text", rows[0]["description"] == "Telia Sverige AB", rows[0])

UTF = "Bokf. datum Belopp\n2026-08-01 2026-08-01 Test −1 000,00"
check("ovanliga tecken", parse_transactions(UTF)[0]["amount"] == -1000, parse_transactions(UTF))
check("två sidor hålls isär", len(parse_transactions(SWED + "\f" + SWED)) == 10)
check("ingen rad", parse_transactions("Inga transaktioner") == [])

for path, expected in (("test_data/kontoutdrag_aug_okt_2026.pdf", None), ("test_data/kontoutdrag_test_q3_2026.pdf", None)):
    parsed = parse_transactions(extract_text(os.path.join(ROOT, path)))
    check(f"testfil {path}: {len(parsed)} rader med saldo", len(parsed) > 0 and all(r["balance"] is not None for r in parsed), len(parsed))

# Hela flödet
Base.metadata.create_all(engine)
db = SessionLocal()
u = UserDB(name="A", email="a@example.com", password_hash=hash_password("x" * 10))
db.add(u)
db.commit()
H = {"Authorization": "Bearer " + create_access_token({"sub": str(u.id)})}
c = TestClient(app)


def upload(content):
    return c.post("/statements/upload", headers=H, files={"file": ("k.pdf", content, "application/pdf")})


orig = statement_parser.extract_text
import app.routers.statements as st

st.extract_text = lambda path: ""
r = upload(b"bild")
check("PDF utan text: tydligt fel", r.status_code == 400 and "läsbar text" in r.json()["detail"], r.text)
st.extract_text = lambda path: "Inga rader här"
r = upload(b"okand")
check("okänt format: tydligt fel", r.status_code == 400 and "inga transaktioner" in r.json()["detail"], r.text)
check("inget sparat", c.get("/transactions/", headers=H, follow_redirects=True).json() == [])

st.extract_text = lambda path: SWED
r = upload(b"okand")
check("nytt försök går", r.status_code == 200 and "5 nya transaktioner" in r.json()["message"], r.text)
check("dubblett nekas", upload(b"okand").status_code == 409)
rows = c.get("/transactions/", headers=H, follow_redirects=True).json()
check("transaktioner syns utan saldo", len(rows) == 5 and rows[0]["balance"] is None, rows[:1])

# En gammal tom uppladdning blockerar inte
from app.models import StatementDB
import hashlib
h = hashlib.sha256(b"gammal").hexdigest()
db.add(StatementDB(user_id=u.id, filename="g.pdf", file_hash=h))
db.commit()
st.extract_text = lambda path: OLD
r = upload(b"gammal")
check("tom gammal uppladdning hindrar inte", r.status_code == 200, r.text)

# Matchning mot kvitto
rec = InvoiceDB(user_id=u.id, doc_type="receipt", status="review_required", supplier="Shell", total_amount=450, vat_amount=90, invoice_date="2026-10-02", paid=True, source="nexvio")
db.add(rec)
db.commit()
from app.services.matching import match_transactions
match_transactions(db, u.id)
db.expire_all()
tx = db.query(TransactionDB).filter(TransactionDB.matched_invoice_id == rec.id).first()
check("kvittot matchas mot Swedbank-raden", tx is not None and "SHELL" in tx.description, tx.description if tx else None)

# Kontrollen utan saldo
from datetime import date
from app.services.closing import build_period_check
k = {x["key"]: x for x in build_period_check(db, u.id, date(2026, 10, 1), date(2026, 12, 31))["checks"]}
check("bankkontroll säger jämför", k["bank"]["status"] == "warn" and "inget saldo" in k["bank"]["detail"], k["bank"])
print("fel:", fails)
sys.exit(1 if fails else 0)
