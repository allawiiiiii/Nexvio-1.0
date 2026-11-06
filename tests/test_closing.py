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

from datetime import date


from fastapi.testclient import TestClient

from app.core.security import create_access_token, hash_password
from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import CompanyDB, CustomerDB, InvoiceDB, JournalEntryDB, JournalLineDB, OpeningBalanceDB, StatementDB, TransactionDB, UserDB
from app.services.closing import build_calendar, build_period_check, next_workday, preliminary_tax_deadline, vat_deadline
from app.services.notifications import build_notifications

Base.metadata.create_all(engine)
db = SessionLocal()
a = UserDB(name="A", email="a@example.com", password_hash=hash_password("x" * 10))
b = UserDB(name="B", email="b@example.com", password_hash=hash_password("x" * 10))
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


# Datum
check("Q1 12 maj", vat_deadline(2027, 1) == date(2027, 5, 12))
check("Q2 17 aug", vat_deadline(2027, 2) == date(2027, 8, 17))
check("Q3 12 nov", vat_deadline(2027, 3) == date(2027, 11, 12))
check("Q4 12 feb året efter", vat_deadline(2026, 4) == date(2027, 2, 12))
check("helg flyttas", next_workday(date(2027, 6, 12)) == date(2027, 6, 14))
check("INK2 2026 = 2 aug 2027", any(r["title"].startswith("Inkomstdeklaration (INK2) för 2026") and r["date"] == "2027-08-02" for r in build_calendar(date(2027, 1, 1))), [r for r in build_calendar(date(2027, 1, 1)) if "INK2" in r["title"]])
check("preliminärskatt 17 jan", preliminary_tax_deadline(2027, 1) == date(2027, 1, 18), preliminary_tax_deadline(2027, 1))  # 17 jan 2027 är söndag
cal = build_calendar(date(2026, 11, 4))
check("kalender sorterad och framåt", cal[0]["date"] >= "2026-11-04" and [r["date"] for r in cal] == sorted(r["date"] for r in cal))
check("nästa moms är Q3 12 nov", next(r for r in cal if r["title"].startswith("Moms"))["title"] == "Moms för kvartal 3 2026" and next(r for r in cal if r["title"].startswith("Moms"))["date"] == "2026-11-12")
check("kalender API", c.get("/closing/calendar", headers=H).status_code == 200)
check("kräver inloggning", c.get("/closing/calendar").status_code == 401)

S, E = date(2027, 1, 1), date(2027, 3, 31)


def run():
    db.expire_all()
    r = build_period_check(db, uid, S, E)
    return r, {x["key"]: x for x in r["checks"]}


r, k = run()
check("tomt: ingen stor brist", r["problems"] == 0, r)
check("tomt: banken varnar", k["bank"]["status"] == "warn")


def ver(day, *lines, text="x"):
    x = c.post("/journals/manual", headers=H, json={"date": day, "text": text, "lines": [{"account": acc, "debit": d, "credit": k2} for acc, d, k2 in lines]})
    assert x.status_code == 200, x.text
    return x.json()


db.add(OpeningBalanceDB(user_id=uid, year_start="2027-01-01", year_end="2027-12-31", account="1930", amount=10000))
db.add(OpeningBalanceDB(user_id=uid, year_start="2027-01-01", year_end="2027-12-31", account="2081", amount=-10000))
db.commit()
ver("2027-01-10", ("6110", 800, 0), ("2641", 200, 0), ("1930", 0, 1000))

st = StatementDB(user_id=uid, filename="s", file_hash="h")
db.add(st)
db.flush()
t1 = TransactionDB(statement_id=st.id, date="2027-01-10", description="Kop", amount=-1000, balance=9000, status="matched")
db.add(t1)
db.commit()
r, k = run()
check("bank stämmer", k["bank"]["status"] == "ok" and "9 000,00" in k["bank"]["title"], k["bank"])
check("balans ok", k["balance"]["status"] == "ok")
check("moms 200 tillbaka", r["net_vat"] == -200)

t2 = TransactionDB(statement_id=st.id, date="2027-02-01", description="Okant kop", amount=-500, balance=8500, status="unmatched")
t3 = TransactionDB(statement_id=st.id, date="2027-02-02", description="Insattning", amount=2000, balance=10500, status="unmatched")
db.add_all([t2, t3])
db.commit()
r, k = run()
check("bank skiljer", k["bank"]["status"] == "fail" and "1 500,00" in k["bank"]["title"], k["bank"])
check("saknat underlag", k["missing"]["status"] == "fail" and "500,00" in k["missing"]["title"], k["missing"])
check("inbetalning varnar", k["incoming"]["status"] == "warn")
check("problem räknas", r["problems"] >= 2, r["problems"])

# Period utanför ser inte raderna
db.expire_all()
q2 = build_period_check(db, uid, date(2027, 4, 1), date(2027, 6, 30))
kq = {x["key"]: x for x in q2["checks"]}
check("annan period: inget saknat", kq["missing"]["status"] == "ok")
check("annan period: kontoutdrag saknas", kq["bank"]["status"] == "warn" and "2027-02-02" in kq["bank"]["detail"], kq["bank"])

# Åtgärda
db.delete(t2)
db.delete(t3)
db.commit()

# Utkast och underlag
d = InvoiceDB(user_id=uid, doc_type="receipt", status="review_required", supplier="Ny", total_amount=100, vat_amount=20, invoice_date="2027-02-05", paid=True, source="nexvio")
db.add(d)
db.flush()
e = JournalEntryDB(user_id=uid, invoice_id=d.id, status="draft", kind="purchase", lines=[JournalLineDB(account="5611", debit=80, credit=0), JournalLineDB(account="2641", debit=20, credit=0), JournalLineDB(account="1930", debit=0, credit=100)])
db.add(e)
db.commit()
r, k = run()
check("utkast", k["drafts"]["status"] == "fail" and k["documents"]["status"] == "fail", (k["drafts"], k["documents"]))
c.post(f"/journals/{e.id}/approve", headers=H)
ver("2027-02-05", ("1930", 100, 0), ("3001", 0, 100), text="Justering")
r, k = run()
check("efter bokföring inga utkast", k["drafts"]["status"] == "ok" and k["documents"]["status"] == "ok", (k["drafts"], k["documents"]))
check("bank stämmer igen", k["bank"]["status"] == "ok", k["bank"])

# Reskontra: obetald kundfaktura och leverantörsskuld
co = CompanyDB(user_id=uid, name="AB", org_number="556000-0000", vat_number="SE1", registered_office="S", address="G", postal_code="1", city="S", payment_terms_days=10, next_invoice_number=1)
cu = CustomerDB(user_id=uid, name="K")
db.add_all([co, cu])
db.commit()
inv = c.post("/sales-invoices/", headers=H, json={"customer_id": cu.id, "invoice_date": "2027-02-10", "lines": [{"description": "T", "quantity": 1, "unit": "st", "unit_price": 1000, "vat_rate": 25}]}).json()
c.post(f"/sales-invoices/{inv['id']}/finalize", headers=H)
r, k = run()
check("kundfordran stämmer", k["receivables"]["status"] == "ok" and "1 250,00" in k["receivables"]["title"], k["receivables"])
ver("2027-03-01", ("1510", 500, 0), ("3001", 0, 500), text="Fel konto")
r, k = run()
check("kundfordran skiljer varnar", k["receivables"]["status"] == "warn" and "500,00" in k["receivables"]["title"], k["receivables"])
sup = InvoiceDB(user_id=uid, doc_type="invoice", status="approved", supplier="L", total_amount=300, vat_amount=60, invoice_date="2027-02-11", paid=False, source="nexvio")
db.add(sup)
db.flush()
j = JournalEntryDB(user_id=uid, invoice_id=sup.id, status="draft", kind="purchase", lines=[JournalLineDB(account="5410", debit=240, credit=0), JournalLineDB(account="2641", debit=60, credit=0), JournalLineDB(account="2440", debit=0, credit=300)])
db.add(j)
db.commit()
c.post(f"/journals/{j.id}/approve", headers=H)
r, k = run()
check("leverantörsskuld stämmer", k["payables"]["status"] == "ok" and "300,00" in k["payables"]["title"], k["payables"])

# Lås
c.put("/company/lock", headers=H, json={"through": "2027-03-31"})
r, k = run()
check("låst visas", r["locked"] is True)
c.put("/company/lock", headers=H, json={"through": None})

# API och andra konton
res = c.get("/closing/check?start=2027-01-01&end=2027-03-31", headers=H)
check("API", res.status_code == 200 and res.json()["checks"])
check("fel ordning nekas", c.get("/closing/check?start=2027-04-01&end=2027-01-01", headers=H).status_code == 400)
check("annat konto ser inte", all(x["status"] != "fail" for x in c.get("/closing/check?start=2027-01-01&end=2027-03-31", headers=HB).json()["checks"]))

# Notiser om datum
n = [x["title"] for x in build_notifications(db, uid, date(2027, 5, 1))]
check("påminnelse 11 dagar före moms", any("Moms för kvartal 1 2027" in x for x in n), n)
n = [x["title"] for x in build_notifications(db, uid, date(2027, 4, 1))]
check("ingen påminnelse för tidigt", not any("Moms för kvartal" in x for x in n), n)
check("inga preliminärskattnotiser", not any("Preliminärskatt" in x for x in [y["title"] for y in build_notifications(db, uid, date(2027, 5, 1))]))
check("inget för konto utan bokföring", build_notifications(db, b.id, date(2027, 5, 1)) == [])
print("fel:", fails)
sys.exit(1 if fails else 0)
