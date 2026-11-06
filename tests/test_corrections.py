"""Egen SQLite-databas. Inga AI-anrop."""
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

from app.core.security import create_access_token, hash_password
from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import InvoiceDB, JournalEntryDB, JournalLineDB, UserDB
from app.services.bookkeeping import remembered_accounts
from app.services.vat import build_vat_report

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


good = [
    {"account": "6110", "description": "Kontor", "debit": 800, "credit": 0},
    {"account": "2641", "description": "Moms", "debit": 200, "credit": 0},
    {"account": "1930", "description": "Bank", "debit": 0, "credit": 1000},
]
r = c.post("/journals/manual", headers=H, json={"date": "2026-02-10", "text": "Kontorsmaterial", "lines": good})
check("manuell verifikation bokförs", r.status_code == 200 and r.json()["status"] == "approved" and r.json()["verification_number"] == 1, r.text)
m = r.json()

bad = dict(date="2026-02-10", text="x", lines=[{"account": "6110", "debit": 100, "credit": 0}, {"account": "1930", "debit": 0, "credit": 90}])
check("obalanserad nekas", c.post("/journals/manual", headers=H, json=bad).status_code == 400)
check("fel datum nekas", c.post("/journals/manual", headers=H, json={**bad, "date": "2026-13-40", "lines": good}).status_code == 400)
check("tom text nekas", c.post("/journals/manual", headers=H, json={"date": "2026-02-10", "text": "", "lines": good}).status_code == 422)
check("nekad skapar ingen verifikation", db.query(JournalEntryDB).count() == 1)

rep = build_vat_report(db, a.id, __import__("datetime").date(2026, 1, 1), __import__("datetime").date(2026, 3, 31))
box48 = [x for x in rep["boxes"] if x["box"] == "48"][0]["amount"]
check("manuell moms syns i momsrapporten", box48 == 200, rep["boxes"])

check("annat konto kan inte rätta", c.post(f"/journals/{m['id']}/correct", headers=HB, json={"date": "2026-04-02"}).status_code == 404)

fixed = [
    {"account": "6250", "description": "Porto", "debit": 800, "credit": 0},
    {"account": "2641", "description": "Moms", "debit": 200, "credit": 0},
    {"account": "1930", "description": "Bank", "debit": 0, "credit": 1000},
]
r = c.post(f"/journals/{m['id']}/correct", headers=H, json={"date": "2026-04-02", "lines": fixed})
check("rättelse bokförs", r.status_code == 200 and r.json()["kind"] == "correction" and r.json()["corrects_id"] == m["id"], r.text)
rev = r.json()
check("omvända rader", {(l["account"], l["debit"], l["credit"]) for l in rev["lines"]} == {("6110", 0, 800), ("2641", 0, 200), ("1930", 1000, 0)})
check("löpnummer utan lucka", rev["verification_number"] == 2)
items = c.get("/journals/?year=2026", headers=H).json()
check("tre verifikationer", len(items) == 3, items)
check("nummer 1,2,3", sorted(i["verification_number"] for i in items) == [1, 2, 3])
orig = [i for i in items if i["id"] == m["id"]][0]
check("originalet ligger kvar och är markerat", orig["status"] == "approved" and orig["corrected_by_id"] == rev["id"] and orig["total"] == 1000)
db.expire_all()
new = [e for e in db.query(JournalEntryDB).all() if e.verification_number == 3][0]
check("rätta rader bokförda", new.kind == "manual" and {l.account for l in new.lines} == {"6250", "2641", "1930"} and "Rättad A1" in new.text)
check("dubbel rättelse nekas", c.post(f"/journals/{m['id']}/correct", headers=H, json={"date": "2026-04-02"}).status_code == 400)
check("rättelse kan inte rättas", c.post(f"/journals/{rev['id']}/correct", headers=H, json={"date": "2026-04-02"}).status_code == 400)

# Fel rader i rättelsen får inte lämna en halv rättelse
r = c.post("/journals/manual", headers=H, json={"date": "2026-04-03", "text": "Testköp", "lines": good})
m2 = r.json()
before = len(c.get("/journals/?year=2026", headers=H).json())
r = c.post(f"/journals/{m2['id']}/correct", headers=H, json={"date": "2026-04-03", "lines": bad["lines"]})
check("fel rader: inget bokförs", r.status_code == 400 and len(c.get("/journals/?year=2026", headers=H).json()) == before, r.text)
r = c.post(f"/journals/{m2['id']}/correct", headers=H, json={"date": "2026-04-03"})
check("bara ta ut går", r.status_code == 200)

# Momsen flyttas till rättelsens period: Q1 orörd, Q2 tar ut och lägger in
from datetime import date
q1 = build_vat_report(db, a.id, date(2026, 1, 1), date(2026, 3, 31))
q2 = build_vat_report(db, a.id, date(2026, 4, 1), date(2026, 6, 30))
g = lambda rep, n: [x for x in rep["boxes"] if x["box"] == n][0]["amount"]
check("Q1 ändras inte av rättelsen", g(q1, "48") == 200, q1["boxes"])
check("Q2 netto: -200 omvänd, +200 ny, +200 testköp, -200 uttag", g(q2, "48") == 0, q2["boxes"])

# Utkast kan inte rättas
doc = InvoiceDB(user_id=a.id, doc_type="invoice", status="approved", supplier="Telia", total_amount=125, vat_amount=25, source="nexvio")
db.add(doc)
db.flush()
draft = JournalEntryDB(user_id=a.id, invoice_id=doc.id, status="draft", kind="purchase", lines=[JournalLineDB(account="6212", debit=125, credit=0), JournalLineDB(account="2440", debit=0, credit=125)])
db.add(draft)
db.commit()
check("utkast kan inte rättas", c.post(f"/journals/{draft.id}/correct", headers=H, json={"date": "2026-04-02"}).status_code == 400)

# Leverantörsminnet glömmer rättade konton
r = c.post(f"/journals/{draft.id}/approve", headers=H)
db.expire_all()
check("minns kontot före rättelse", list(remembered_accounts(db, a.id).values()) == ["6212"], remembered_accounts(db, a.id))
c.post(f"/journals/{draft.id}/correct", headers=H, json={"date": "2026-04-02"})
db.expire_all()
check("glömmer rättat konto", remembered_accounts(db, a.id) == {}, remembered_accounts(db, a.id))

# SIE
r = c.get("/sie/export?year=2026", headers=H)
if r.status_code != 200:
    r = c.get("/sie/?year=2026", headers=H)
print("sie:", r.status_code)
txt = r.content.decode("cp437", "replace")
check("SIE tar med rättelsen", "ttelse av A1" in txt, txt[:200])
print("fel:", fails)
sys.exit(1 if fails else 0)
