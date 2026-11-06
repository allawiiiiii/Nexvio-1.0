"""Egen SQLite-databas och påhittade AI-svar. Inga riktiga AI-anrop."""
import os
import sys
import tempfile

# Varje test får en egen tom databas
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["OPENAI_API_KEY"] = "ingen-riktig-nyckel"
sys.path.insert(0, ROOT)
os.chdir(ROOT)

from datetime import date
from unittest.mock import patch


from fastapi.testclient import TestClient

from app.core.security import create_access_token, hash_password
from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import InvoiceDB, JournalEntryDB, JournalLineDB, StatementDB, TransactionDB, UserDB
from app.services import ai, documents
from app.services.notifications import build_notifications, kr

Base.metadata.create_all(engine)
db = SessionLocal()
a = UserDB(name="A", email="a@example.com", password_hash=hash_password("x" * 10), plan="paid")
b = UserDB(name="B", email="b@example.com", password_hash=hash_password("x" * 10), plan="paid")
db.add_all([a, b])
db.commit()
uid = a.id
H = {"Authorization": "Bearer " + create_access_token({"sub": str(uid)})}
HB = {"Authorization": "Bearer " + create_access_token({"sub": str(b.id)})}
c = TestClient(app)
fails = 0


def check(name, cond, extra=""):
    global fails
    print(("OK  " if cond else "FEL ") + name, extra if not cond else "")
    fails += 0 if cond else 1


def receipt(supplier, total, vat, day="2026-10-05", currency="SEK"):
    doc = InvoiceDB(user_id=uid, doc_type="receipt", status="processing", supplier="f.jpg", filename="f.jpg", total_amount=0, vat_amount=0, paid=True, source="nexvio")
    db.add(doc)
    db.commit()
    data = {"supplier": supplier, "total_amount": total, "vat_amount": vat, "invoice_date": day, "currency": currency, "ai_summary": "x"}
    # Okänd leverantör får ett AI-förslag; en känd använder minnet utan AI
    sug = {"lines": [{"account": "5611", "description": "x", "debit": round(total - vat, 2), "credit": 0}, {"account": "2641", "description": "m", "debit": vat, "credit": 0}, {"account": "1930", "description": "b", "debit": 0, "credit": total}]}
    with patch.object(documents, "read_file", lambda d: ("text", None)), patch.object(ai, "extract_document", lambda *x, **k: data), patch.object(ai, "suggest_journal_entry", lambda inv: sug):
        documents.process_document(doc.id)
    db.expire_all()
    return db.get(InvoiceDB, doc.id)


def entry_of(doc):
    return next(e for e in doc.journal_entries if e.kind == "purchase")


# Avstängt som standard
d1 = receipt("Shell", 500, 100)
check("avstängt: väntar på granskning", entry_of(d1).status == "draft")
check("avstängd som standard", c.get("/company/automation", headers=H).json()["auto_book"] is False)
check("bokförs för hand", c.post(f"/journals/{entry_of(d1).id}/approve", headers=H).status_code == 200)

d2 = receipt("Shell", 600, 120, day="2026-10-06")
db.expire_all()
check("känd leverantör blir redo men bokförs inte", entry_of(d2).status == "draft")
titles = [n["title"] for n in build_notifications(db, uid, date(2026, 10, 7))]
check("notis om redo", any("säkra köp" in t for t in titles), titles)

r = c.put("/company/automation", headers=H, json={"auto_book": True})
db.expire_all()
check("påslag bokför väntande säkra", r.json()["auto_book"] and entry_of(d2).status == "approved" and entry_of(d2).auto_booked, entry_of(d2).status)
check("annat konto opåverkat", c.get("/company/automation", headers=HB).json()["auto_book"] is False)
check("manuell inte markerad som auto", entry_of(d1).auto_booked is False)

d3 = receipt("Shell", 250, 50, day="2026-10-08")
check("nytt säkert köp bokförs automatiskt", entry_of(d3).status == "approved" and entry_of(d3).auto_booked)
check("löpnummer i följd", entry_of(d3).verification_number == 3, entry_of(d3).verification_number)

# Osäkert väntar
new = receipt("Okänd Handel", 100, 20)
check("ny leverantör väntar", entry_of(new).status == "draft")
foreign = receipt("Shell", 300, 60, currency="EUR", day="2026-10-09")
check("utländsk valuta väntar", entry_of(foreign).status == "draft")
novat = receipt("Shell", 300, 0, day="2026-10-10")
check("ingen moms väntar", entry_of(novat).status == "draft")
dup = receipt("Shell", 250, 50, day="2026-10-08")
check("dubblett väntar", entry_of(dup).status == "draft")

# Representation med känd leverantör
rep = InvoiceDB(user_id=uid, doc_type="receipt", status="review_required", supplier="Restaurang", total_amount=1000, vat_amount=120, invoice_date="2026-10-01", paid=True, source="nexvio")
db.add(rep)
db.flush()
db.add(JournalEntryDB(user_id=uid, invoice_id=rep.id, status="approved", kind="purchase", approved_at=__import__("datetime").datetime.utcnow(), verification_number=99, lines=[JournalLineDB(account="6071", debit=880, credit=0), JournalLineDB(account="2641", debit=120, credit=0), JournalLineDB(account="1930", debit=0, credit=1000)]))
db.commit()
rep2 = receipt("Restaurang", 2000, 240, day="2026-10-11")
check("representation väntar även för känd leverantör", entry_of(rep2).status == "draft", entry_of(rep2).status)

# Låst period
c.put("/company/lock", headers=H, json={"through": "2026-10-31"})
locked = receipt("Shell", 111, 22.2, day="2026-10-20")
db.expire_all()
check("låst period bokförs inte", entry_of(locked).status == "draft")
c.put("/company/lock", headers=H, json={"through": None})

# Avstängning stoppar
c.put("/company/automation", headers=H, json={"auto_book": False})
off = receipt("Shell", 222, 44.4, day="2026-10-21")
check("avstängd igen", entry_of(off).status == "draft")
c.put("/company/automation", headers=H, json={"auto_book": True})
db.expire_all()

# Rättelse glömmer kontot, så nästa köp bokförs inte automatiskt med fel konto
r = c.post(f"/journals/{entry_of(d3).id}/correct", headers=H, json={"date": "2026-11-01"})
check("automatisk verifikation kan rättas", r.status_code == 200, r.text)

# Notiser
st = StatementDB(user_id=uid, filename="s", file_hash="h")
db.add(st)
db.flush()
tx = [TransactionDB(statement_id=st.id, date=f"2026-11-{i:02d}", description=f"KORTKOP {i}", amount=-100 - i, balance=0, status="unmatched") for i in range(1, 9)]
tx.append(TransactionDB(statement_id=st.id, date="2026-11-09", description="INSATTNING", amount=500, balance=0, status="unmatched"))
db.add_all(tx)
db.commit()
n = build_notifications(db, uid, date(2026, 11, 7))
t = [x["title"] for x in n]
check("saknat kvitto efter 3 dagar", any("Inget kvitto för 101,00 kr hos KORTKOP 1" in x for x in t), t)
check("för nytt köp ingen notis", not any("KORTKOP 5" in x for x in t), t)
check("insättning ingen notis", not any("INSATTNING" in x for x in t))
n = build_notifications(db, uid, date(2026, 11, 30))
t = [x["title"] for x in n]
check("högst fem och resten samlat", sum("Inget kvitto" in x for x in t) == 5 and any("Ytterligare 3" in x for x in t), t)
check("ingen kontoutdragspåminnelse än", not any("kontoutdrag" in x for x in t))
n = build_notifications(db, uid, date(2027, 1, 20))
check("påminnelse om kontoutdrag", any("kontoutdrag" in x["title"] for x in n))
check("notis om automatik", any("automatiskt" in x["title"] for x in build_notifications(db, uid)), [x["title"] for x in build_notifications(db, uid)])
res = c.get("/documents/notifications", headers=H)
check("API svarar", res.status_code == 200 and isinstance(res.json(), list))
check("annat konto får egna notiser", c.get("/documents/notifications", headers=HB).json() == [])
check("belopp formateras", kr(-1234.5) == "1 234,50 kr", kr(-1234.5))
lst = c.get("/journals/?year=2026", headers=H).json()
check("listan visar auto", any(i["auto_booked"] for i in lst) and any(not i["auto_booked"] for i in lst))
print("fel:", fails)
sys.exit(1 if fails else 0)
