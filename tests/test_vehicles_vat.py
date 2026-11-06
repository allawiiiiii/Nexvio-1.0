"""Egen SQLite-databas. Förväntade tal räknade för hand enligt Skatteverkets formel."""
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
from app.models import CompanyDB, CustomerDB, InvoiceDB, JournalEntryDB, JournalLineDB, UserDB, VehicleDB
from app.services.reports import build_balance_sheet, build_income_statement
from app.services.vat import build_vat_report
from app.services.vehicles import vmb_figures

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


company = CompanyDB(user_id=a.id, name="Sunds Test AB", org_number="556000-0000", vat_number="SE556000000001", registered_office="Stockholm", address="Gatan 1", postal_code="11111", city="Stockholm", payment_terms_days=10, next_invoice_number=1)
cust = CustomerDB(user_id=a.id, name="Privat Köpare")
db.add_all([company, cust])
db.commit()


def add(reg, kind, price, day="2027-01-10", **extra):
    return c.post("/vehicles/", headers=H, json={"reg_number": reg, "make_model": "Volvo V70", "purchase_type": kind, "seller_name": "Säljare " + reg, "purchase_date": day, "purchase_price": price, **extra})


def sell(vid, price, day="2027-02-10"):
    return c.post(f"/vehicles/{vid}/sell", headers=H, json={"sale_date": day, "sale_price": price, "customer_id": cust.id})


def rep(s=date(2027, 1, 1), e=date(2027, 3, 31)):
    db.expire_all()
    return build_vat_report(db, a.id, s, e)


g = lambda r, n: next((x["amount"] for x in r["boxes"] if x["box"] == n), None)

check("Skatteverkets exempel 1000-900", vmb_figures(1000, 900) == {"margin": 100, "vat": 20, "base": 80}, vmb_figures(1000, 900))

r = add("abc 123", "vmb_private", 60000)
check("bil i lager", r.status_code == 201 and r.json()["reg_number"] == "ABC123" and r.json()["vat_scheme"] == "vmb", r.text)
v1 = r.json()
check("samma reg nekas", add("ABC123", "vmb_private", 1).status_code == 400)
check("annat konto ser inte", c.get(f"/vehicles/{v1['id']}", headers=HB).status_code == 404)
check("fel typ nekas", add("XXX1", "skräp", 100).status_code == 400)

db.expire_all()
inv = db.get(InvoiceDB, v1["purchase_invoice_id"])
e = inv.journal_entries[0]
check("inköp bokfört 1465/2440", e.status == "approved" and {(l.account, l.debit, l.credit) for l in e.lines} == {("1465", 60000, 0), ("2440", 0, 60000)}, [(l.account, l.debit, l.credit) for l in e.lines])
check("inköp ger ingen moms", g(rep(), "48") == 0 and g(rep(), "07") == 0)

r = sell(v1["id"], 85000)
check("försäljning", r.status_code == 200, r.text)
s1 = r.json()
check("marginal och moms", s1["margin"] == 25000 and s1["vmb_vat"] == 5000 and s1["status"] == "sold", s1)
check("kan inte säljas igen", sell(v1["id"], 85000).status_code == 400)
q = rep()
check("ruta 07 = 20 000", g(q, "07") == 20000, q["boxes"])
check("ruta 10 = 5 000", g(q, "10") == 5000)
check("ruta 05 orörd", g(q, "05") == 0, g(q, "05"))
check("ruta 49 = 5 000", q["net_vat"] == 5000)

si = c.get(f"/sales-invoices/{s1['sales_invoice_id']}", headers=H).json()
check("faktura utan moms", si["vat_scheme"] == "vmb" and si["vat_amount"] == 0 and si["vat_breakdown"] == [] and si["total_amount"] == 85000, si)
check("fakturarad har reg", "ABC123" in si["lines"][0]["description"])

# Negativ marginal kvittas inte
v2 = add("NEG111", "vmb_dealer", 50000).json()
s2 = sell(v2["id"], 40000).json()
check("negativ marginal ger ingen moms", s2["margin"] == -10000 and s2["vmb_vat"] == 0)
q = rep()
check("förlust kvittas inte i 07", g(q, "07") == 20000 and g(q, "10") == 5000, q["boxes"])
check("förlust syns i resultatet", build_income_statement(db, a.id, date(2027, 1, 1), date(2027, 3, 31))["result"] == 20000 - 10000, build_income_statement(db, a.id, date(2027, 1, 1), date(2027, 3, 31))["result"])

# Svensk handlare med moms: vanlig moms
r = add("SEV222", "se_vat", 125000, purchase_vat=25000)
check("inköp med moms", r.status_code == 201 and r.json()["vat_scheme"] == "normal" and r.json()["stock_value"] == 100000, r.text)
v3 = r.json()
check("moms krävs", add("SEV223", "se_vat", 125000).status_code == 400)
q = rep()
check("ingående moms 25 000", g(q, "48") == 25000)
s3 = sell(v3["id"], 150000).json()
q = rep()
check("vanlig försäljning: ruta 05", g(q, "05") == 120000, g(q, "05"))
check("utgående moms 30 000 + 5 000", g(q, "10") == 35000)
si3 = c.get(f"/sales-invoices/{s3['sales_invoice_id']}", headers=H).json()
check("vanlig faktura visar moms", si3["vat_amount"] == 30000 and si3["vat_breakdown"][0]["rate"] == 25)

# EU med VAT-nummer
v4 = add("EUV333", "eu_vat", 80000, day="2027-04-05").json()
q2 = rep(date(2027, 4, 1), date(2027, 6, 30))
check("ruta 20 = 80 000", g(q2, "20") == 80000, q2["boxes"])
check("ruta 30 = 20 000", g(q2, "30") == 20000)
check("ruta 48 = 20 000", g(q2, "48") == 20000)
check("EU netto 0", q2["net_vat"] == 0, q2["net_vat"])
check("EU-bil får inte VMB", v4["vat_scheme"] == "normal")
inc = build_income_statement(db, a.id, date(2027, 4, 1), date(2027, 6, 30))
check("omvänd moms påverkar inte resultatet", inc["result"] == 0, inc["result"])

# Import
check("underlag krävs", add("IMP440", "import", 90000, day="2027-05-01").status_code == 400)
v5 = add("IMP444", "import", 90000, day="2027-05-01", import_base=100000).json()
q2 = rep(date(2027, 4, 1), date(2027, 6, 30))
check("ruta 50 = 100 000", g(q2, "50") == 100000, q2["boxes"])
check("ruta 60 = 25 000", g(q2, "60") == 25000)
check("ruta 48 inkl. import", g(q2, "48") == 45000)
check("import netto 0", q2["net_vat"] == 0)
check("import får inte VMB", v5["vat_scheme"] == "normal")

bs = build_balance_sheet(db, a.id, date(2027, 6, 30))
check("balansen går ihop", bs["difference"] == 0, bs["difference"])
lager = sum(r2["amount"] for g2 in bs["assets"] if g2["key"] == "inventory" for r2 in g2["rows"])
check("lager = EU + import", lager == 170000, lager)

# Kreditera VMB-försäljning: bil tillbaka, moms ut
r = c.post(f"/sales-invoices/{s1['sales_invoice_id']}/credit", headers=H, json={"date": "2027-03-01"})
check("kredit av VMB", r.status_code == 200 and r.json()["vat_scheme"] == "vmb" and r.json()["vat_breakdown"] == [], r.text)
db.expire_all()
back = db.get(VehicleDB, v1["id"])
check("bil tillbaka i lager", back.status == "in_stock" and back.sale_price is None)
q = rep()
check("kredit tar ut 07 och moms", g(q, "07") == 0 and g(q, "10") == 30000, q["boxes"])
s1b = sell(v1["id"], 70000, day="2027-03-05").json()
q = rep()
check("omsäljning: ny marginal 10 000", s1b["margin"] == 10000 and g(q, "07") == 8000 and g(q, "10") == 32000, q["boxes"])

# Makulera
v6 = add("FEL555", "vmb_private", 1000).json()
check("makulera", c.post(f"/vehicles/{v6['id']}/cancel", headers=H).status_code == 200)
ids = [x["id"] for x in c.get("/vehicles/", headers=H).json()]
check("makulerad borta ur listan", v6["id"] not in ids)
check("balansen efter makulering", build_balance_sheet(db, a.id, date(2027, 6, 30))["difference"] == 0)
check("såld kan inte makuleras", c.post(f"/vehicles/{v2['id']}/cancel", headers=H).status_code == 400)

# Lås
c.put("/company/lock", headers=H, json={"through": "2027-06-30"})
check("bil i låst period nekas", add("LAS666", "vmb_private", 1000, day="2027-06-01").status_code == 400)
db.rollback()
db.expire_all()
check("inga rester", not db.query(VehicleDB).filter(VehicleDB.reg_number == "LAS666").first() and not db.query(InvoiceDB).filter(InvoiceDB.invoice_number == "LAS666").first())
num = db.get(CompanyDB, company.id).next_invoice_number
r = sell(v4["id"], 150000, day="2027-06-15")
db.expire_all()
check("försäljning i låst period nekas utan nummer", r.status_code == 400 and db.get(CompanyDB, company.id).next_invoice_number == num and db.get(VehicleDB, v4["id"]).status == "in_stock", r.text)
c.put("/company/lock", headers=H, json={"through": None})

# Omvänd moms på vanliga fakturor
d = InvoiceDB(user_id=a.id, doc_type="invoice", status="review_required", supplier="Google Ireland", total_amount=1000, vat_amount=0, invoice_date="2027-07-01", source="nexvio", currency="SEK")
db.add(d)
db.flush()
j = JournalEntryDB(user_id=a.id, invoice_id=d.id, status="draft", kind="purchase", lines=[JournalLineDB(account="6540", debit=1000, credit=0), JournalLineDB(account="2440", debit=0, credit=1000)])
db.add(j)
db.commit()
r = c.post(f"/invoices/{d.id}/reverse-charge", headers=H, json={"kind": "eu_services"})
check("omvänd moms läggs till", r.status_code == 200, r.text)
check("dubbelt nekas", c.post(f"/invoices/{d.id}/reverse-charge", headers=H, json={"kind": "eu_services"}).status_code == 400)
check("bokföring balanserar", c.post(f"/journals/{j.id}/approve", headers=H).status_code == 200)
q3 = rep(date(2027, 7, 1), date(2027, 9, 30))
check("ruta 21/30/48", g(q3, "21") == 1000 and g(q3, "30") == 250 and g(q3, "48") == 250 and q3["net_vat"] == 0, q3["boxes"])
inc = build_income_statement(db, a.id, date(2027, 7, 1), date(2027, 9, 30))
check("kostnaden 1000 i resultatet", inc["result"] == -1000, inc["result"])

f = InvoiceDB(user_id=a.id, doc_type="invoice", status="review_required", supplier="Meta", total_amount=100, vat_amount=0, invoice_date="2027-08-01", source="nexvio", currency="USD")
db.add(f)
db.flush()
j2 = JournalEntryDB(user_id=a.id, invoice_id=f.id, status="draft", kind="purchase", lines=[JournalLineDB(account="5910", debit=100, credit=0), JournalLineDB(account="2440", debit=0, credit=100)])
db.add(j2)
db.commit()
r = c.post(f"/invoices/{f.id}/convert", headers=H, json={"total_sek": 1000, "reverse_charge": "non_eu_services"})
check("valuta + omvänd moms", r.status_code == 200, r.text)
check("bokförs", c.post(f"/journals/{j2.id}/approve", headers=H).status_code == 200)
q3 = rep(date(2027, 7, 1), date(2027, 9, 30))
check("ruta 22", g(q3, "22") == 1000 and g(q3, "30") == 500, q3["boxes"])

# Leverantörsminne: lagerkonto ska inte föreslås för nästa faktura
from app.services.bookkeeping import remembered_accounts
mem = remembered_accounts(db, a.id)
check("minnet föreslår inte lager", not any(v in ("1465", "1460") for v in mem.values()), mem)

print("fel:", fails)
sys.exit(1 if fails else 0)
