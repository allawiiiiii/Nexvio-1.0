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
from app.models import CompanyDB, CustomerDB, InvoiceDB, JournalEntryDB, JournalLineDB, SalesInvoiceLineDB, TransactionDB, StatementDB, UserDB
from app.services.matching import match_transactions
from app.services.reports import build_balance_sheet, build_income_statement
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


line = lambda acc, d, k: {"account": acc, "debit": d, "credit": k}
company = CompanyDB(user_id=a.id, name="Test AB", org_number="556000-0000", vat_number="SE556000000001", registered_office="Stockholm", address="Gatan 1", postal_code="11111", city="Stockholm", payment_terms_days=30, next_invoice_number=1001)
customer = CustomerDB(user_id=a.id, name="Kund AB")
db.add_all([company, customer])
db.commit()


def invoice(day="2026-02-10"):
    r = c.post("/sales-invoices/", headers=H, json={"customer_id": customer.id, "invoice_date": day, "lines": [{"description": "Konsult", "quantity": 2, "unit": "tim", "unit_price": 1000, "vat_rate": 25}]})
    assert r.status_code == 201, r.text
    r = c.post(f"/sales-invoices/{r.json()['id']}/finalize", headers=H)
    assert r.status_code == 200, r.text
    return r.json()


inv = invoice()
check("faktura bokförd", inv["total_amount"] == 2500 and inv["invoice_number"] == "1001")

check("annat konto kan inte kreditera", c.post(f"/sales-invoices/{inv['id']}/credit", headers=HB, json={"date": "2026-02-20"}).status_code == 404)
r = c.post(f"/sales-invoices/{inv['id']}/credit", headers=H, json={"date": "2026-02-20"})
check("kreditfaktura skapas", r.status_code == 200, r.text)
cr = r.json()
check("negativa belopp och eget nummer", cr["total_amount"] == -2500 and cr["vat_amount"] == -500 and cr["invoice_number"] == "1002" and cr["is_credit"], cr)
check("hänvisar till originalet", cr["credit_for_number"] == "1001")
check("rader negativa", cr["lines"][0]["quantity"] == -2)
check("momsuppdelning negativ", cr["vat_breakdown"][0]["vat"] == -500 and cr["vat_breakdown"][0]["net"] == -2000)
orig = c.get(f"/sales-invoices/{inv['id']}", headers=H).json()
check("originalet reglerat och markerat", orig["paid"] and orig["credited_by_id"] == cr["id"])
check("dubbel kreditering nekas", c.post(f"/sales-invoices/{inv['id']}/credit", headers=H, json={"date": "2026-02-20"}).status_code == 400)
check("kredit kan inte krediteras", c.post(f"/sales-invoices/{cr['id']}/credit", headers=H, json={"date": "2026-02-20"}).status_code == 400)

g = lambda rep, n: [x for x in rep["boxes"] if x["box"] == n][0]["amount"]
q1 = build_vat_report(db, a.id, date(2026, 1, 1), date(2026, 3, 31))
check("moms nollas", g(q1, "05") == 0 and g(q1, "10") == 0, q1["boxes"])
inc = build_income_statement(db, a.id, date(2026, 1, 1), date(2026, 3, 31))
check("resultat nollas", inc["result"] == 0)
bs = build_balance_sheet(db, a.id, date(2026, 3, 31))
check("kundfordran nollas och balans går ihop", bs["total_assets"] == 0 and bs["difference"] == 0, bs)
lst = c.get("/sales-invoices/", headers=H).json()
check("listan visar kredit och krediterad", {i["id"]: (i["is_credit"], i["credited"]) for i in lst} == {inv["id"]: (False, True), cr["id"]: (True, False)})

# Betald faktura: kredit står kvar som skuld till kunden, och matchas inte
paid = invoice("2026-03-01")
doc = db.get(InvoiceDB, paid["id"])
doc.paid, doc.paid_date = True, "2026-03-05"
db.commit()
r = c.post(f"/sales-invoices/{paid['id']}/credit", headers=H, json={"date": "2026-03-10"})
check("betald kan krediteras, kredit obetald", r.status_code == 200 and r.json()["paid"] is False, r.text)
st = StatementDB(user_id=a.id, filename="x", file_hash="h")
db.add(st)
db.flush()
t = TransactionDB(statement_id=st.id, date="2026-03-11", description="Kund AB", amount=-2500, balance=0, status="unmatched")
db.add(t)
db.commit()
match_transactions(db, a.id)
db.expire_all()
check("kreditfaktura matchas inte mot banken", t.status == "unmatched" and t.matched_invoice_id is None, t.status)

# Lås
check("låsa", c.put("/company/lock", headers=H, json={"through": "2026-03-31"}).json()["locked_through"] == "2026-03-31")
check("fel datum nekas", c.put("/company/lock", headers=H, json={"through": "skräp"}).status_code == 400)
check("annat konto opåverkat", c.get("/company/lock", headers=HB).json()["locked_through"] is None)
good = [line("6110", 100, 0), line("1930", 0, 100)]
r = c.post("/journals/manual", headers=H, json={"date": "2026-03-31", "text": "x", "lines": good})
check("manuell i låst period nekas", r.status_code == 400 and "låst" in r.json()["detail"], r.text)
check("dagen efter går", c.post("/journals/manual", headers=H, json={"date": "2026-04-01", "text": "x", "lines": good}).status_code == 200)
first = c.post("/journals/manual", headers=HB, json={"date": "2026-03-31", "text": "b", "lines": good})
check("annat konto kan bokföra", first.status_code == 200)

# Utkast i låst period
d = InvoiceDB(user_id=a.id, doc_type="receipt", status="review_required", supplier="OK", total_amount=100, vat_amount=20, invoice_date="2026-03-15", paid=True, source="nexvio")
db.add(d)
db.flush()
e = JournalEntryDB(user_id=a.id, invoice_id=d.id, status="draft", kind="purchase", lines=[JournalLineDB(account="5611", debit=80, credit=0), JournalLineDB(account="2641", debit=20, credit=0), JournalLineDB(account="1930", debit=0, credit=100)])
db.add(e)
db.commit()
r = c.post(f"/journals/{e.id}/approve", headers=H)
check("utkast i låst period nekas", r.status_code == 400, r.text)
db.expire_all()
check("utkastet rörs inte", e.status == "draft" and d.status == "review_required")

j = db.query(JournalEntryDB).filter(JournalEntryDB.user_id == a.id, JournalEntryDB.kind == "manual").first()
r = c.post(f"/journals/{j.id}/correct", headers=H, json={"date": "2026-03-20"})
check("rättelse i låst period nekas", r.status_code == 400)
r = c.post(f"/journals/{j.id}/correct", headers=H, json={"date": "2026-04-02"})
check("rättelse i öppen period går", r.status_code == 200, r.text)

r = c.post("/sales-invoices/", headers=H, json={"customer_id": customer.id, "invoice_date": "2026-03-20", "lines": [{"description": "K", "quantity": 1, "unit": "st", "unit_price": 100, "vat_rate": 25}]})
num = db.query(CompanyDB).get(company.id).next_invoice_number
r2 = c.post(f"/sales-invoices/{r.json()['id']}/finalize", headers=H)
db.expire_all()
check("faktura i låst period nekas utan att ta nummer", r2.status_code == 400 and db.query(CompanyDB).get(company.id).next_invoice_number == num and db.get(InvoiceDB, r.json()["id"]).status == "draft", r2.text)
r3 = c.post(f"/sales-invoices/{paid['id']}/credit", headers=H, json={"date": "2026-03-20"})
check("redan krediterad nekas", r3.status_code == 400)
d2 = invoice("2026-04-05")
r4 = c.post(f"/sales-invoices/{d2['id']}/credit", headers=H, json={"date": "2026-03-20"})
db.expire_all()
check("kredit i låst period nekas utan rester", r4.status_code == 400 and not db.get(InvoiceDB, d2["id"]).credit_notes and db.get(InvoiceDB, d2["id"]).paid is False, r4.text)

check("lås upp", c.put("/company/lock", headers=H, json={"through": None}).json()["locked_through"] is None)
check("bokföring öppen igen", c.post(f"/journals/{e.id}/approve", headers=H).status_code == 200)
print("fel:", fails)
sys.exit(1 if fails else 0)
