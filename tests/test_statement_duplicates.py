"""Egen SQLite-databas. Överlappande kontoutdrag."""
import os
import sys
import tempfile

# Varje test får en egen tom databas
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["OPENAI_API_KEY"] = "ingen-riktig-nyckel"
sys.path.insert(0, ROOT)
os.chdir(ROOT)



from fastapi.testclient import TestClient

import app.routers.statements as st
from app.core.security import create_access_token, hash_password
from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import InvoiceDB, TransactionDB, UserDB

Base.metadata.create_all(engine)
db = SessionLocal()
a = UserDB(name="A", email="a@example.com", password_hash=hash_password("x" * 10))
b = UserDB(name="B", email="b@example.com", password_hash=hash_password("x" * 10))
db.add_all([a, b])
db.commit()
H = {"Authorization": "Bearer " + create_access_token({"sub": str(a.id)})}
HB = {"Authorization": "Bearer " + create_access_token({"sub": str(b.id)})}
c = TestClient(app)
fails = 0


def check(name, cond, extra=""):
    global fails
    print(("OK  " if cond else "FEL ") + name, extra if not cond else "")
    fails += 0 if cond else 1


def upload(text, content, h=H):
    st.extract_text = lambda path: text
    return c.post("/statements/upload", headers=h, files={"file": ("k.pdf", content, "application/pdf")})


HEAD = "Bokf. datum Tran. datum Valutadatum Transaktionstyp Referens Belopp (SEK)\n"

# Urval: tre köp, två av dem samma dag och belopp
URVAL = HEAD + """KAFE A
2026-10-03 2026-10-02 Kortköp/uttag -45,00
SOLNA K1
KAFE B
2026-10-03 2026-10-02 Kortköp/uttag -45,00
SOLNA K1
SHELL
2026-10-05 2026-10-04 Kortköp/uttag -450,00
STOCKHOLM K1"""

r = upload(URVAL, b"urval")
check("urval in", r.status_code == 200 and "3 nya" in r.json()["message"], r.text)

doc = InvoiceDB(user_id=a.id, doc_type="receipt", status="review_required", supplier="Shell", total_amount=450, vat_amount=90, invoice_date="2026-10-04", paid=True, source="nexvio")
db.add(doc)
db.commit()
from app.services.matching import match_transactions
match_transactions(db, a.id)

# Hela månaden, annat format: samma köp plus nya, och ett tredje kafé samma dag
HELA = HEAD + """2026-10-03 2026-10-02 2026-10-03 Kortköp KAFE A SOLNA -45,00
2026-10-03 2026-10-02 2026-10-03 Kortköp KAFE C SOLNA -45,00
2026-10-03 2026-10-02 2026-10-03 Kortköp KAFE B SOLNA -45,00
2026-10-05 2026-10-04 2026-10-05 Kortköp SHELL STOCKHOLM -450,00
2026-10-09 2026-10-09 2026-10-09 Överföring 1234567 -123 456,78
2026-10-10 2026-10-10 2026-10-10 Insättning 7654321 62 500,00"""

r = upload(HELA, b"hela")
check("bara nya läggs till", r.status_code == 200 and "3 nya" in r.json()["message"] and "3 fanns redan" in r.json()["message"], r.text)
db.expire_all()
rows = db.query(TransactionDB).all()
check("totalt 6 rader", len(rows) == 6, [(t.date, t.amount, t.description) for t in rows])
kafe = sorted(t.description for t in rows if t.amount == -45)
check("tredje kaféet kom in", len(kafe) == 3 and any("KAFE C" in d for d in kafe), kafe)
shell = [t for t in rows if t.amount == -450]
check("Shell en gång och fortfarande matchad", len(shell) == 1 and shell[0].status == "matched" and shell[0].matched_invoice_id == doc.id, [(t.status, t.matched_invoice_id) for t in shell])

r = upload(HELA, b"hela-igen-annan-fil")
check("allt finns redan: tydligt fel", r.status_code == 409 and "6 transaktioner" in r.json()["detail"], r.text)
check("samma fil nekas", upload(HELA, b"hela").status_code == 409)
db.expire_all()
check("inga nya rader", db.query(TransactionDB).count() == 6)

r = upload(HELA, b"hela", h=HB)
check("annat konto påverkas inte", r.status_code == 200 and "6 nya" in r.json()["message"], r.text)

# Dubbletter i samma fil räknas inte bort
SAMMA = HEAD + "2026-11-01 2026-11-01 2026-11-01 Kortköp KAFE -30,00\n2026-11-01 2026-11-01 2026-11-01 Kortköp KAFE -30,00"
r = upload(SAMMA, b"samma")
check("två lika köp i samma fil behålls", r.status_code == 200 and "2 nya" in r.json()["message"], r.text)
print("fel:", fails)
sys.exit(1 if fails else 0)
