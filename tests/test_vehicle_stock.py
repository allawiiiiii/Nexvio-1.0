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
from app.models import CompanyDB, CustomerDB, InvoiceDB, JournalEntryDB, OpeningBalanceDB, UserDB, VehicleDB
from app.services.reports import build_balance_sheet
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


co = CompanyDB(user_id=a.id, name="AB", org_number="556000-0000", vat_number="SE1", registered_office="S", address="G", postal_code="1", city="S", payment_terms_days=10, next_invoice_number=1)
cu = CustomerDB(user_id=a.id, name="Kund")
db.add_all([co, cu])
db.commit()


def add(reg, kind, price, opening=True, day="2026-06-01", **extra):
    return c.post("/vehicles/", headers=H, json={"reg_number": reg, "make_model": "V70", "purchase_type": kind, "seller_name": "S", "purchase_date": day, "purchase_price": price, "opening_stock": opening, **extra})


def g(r, n):
    return next(x["amount"] for x in r["boxes"] if x["box"] == n)


r = add("OLD111", "vmb_private", 60000)
check("bil i ingående lager", r.status_code == 201 and r.json()["opening_stock"] and r.json()["vat_scheme"] == "vmb", r.text)
v1 = r.json()
db.expire_all()
check("inget bokfört", db.query(JournalEntryDB).count() == 0 and db.query(InvoiceDB).count() == 0)
check("gammalt datum tillåtet", v1["purchase_date"] == "2026-06-01")
r2 = add("OLD222", "se_vat", 125000, purchase_vat=25000)
check("med moms: lagervärde utan moms", r2.json()["stock_value"] == 100000)
r3 = add("OLD333", "import", 90000)
check("import utan underlag i ingående lager", r3.status_code == 201, r3.text)
check("import utan underlag nekas vid vanligt köp", add("NEW333", "import", 90000, opening=False).status_code == 400)
check("samma reg nekas", add("OLD111", "vmb_private", 1).status_code == 400)

sc = c.get("/vehicles/stock-check", headers=H).json()
check("kontroll: skillnad före IB", sc["register"] == 250000 and sc["booked"] == 0 and sc["difference"] == 250000 and sc["has_opening_stock"], sc)

db.add_all([
    OpeningBalanceDB(user_id=a.id, year_start="2026-01-01", year_end="2026-12-31", account="1465", amount=60000),
    OpeningBalanceDB(user_id=a.id, year_start="2026-01-01", year_end="2026-12-31", account="1460", amount=190000),
    OpeningBalanceDB(user_id=a.id, year_start="2026-01-01", year_end="2026-12-31", account="2081", amount=-250000),
])
db.commit()
sc = c.get("/vehicles/stock-check", headers=H).json()
check("kontroll: stämmer efter IB", sc["difference"] == 0 and sc["booked"] == 250000, sc)

# Försäljning från ingående lager
s = c.post(f"/vehicles/{v1['id']}/sell", headers=H, json={"sale_date": "2026-11-01", "sale_price": 85000, "customer_id": cu.id})
check("kan säljas", s.status_code == 200 and s.json()["margin"] == 25000 and s.json()["vmb_vat"] == 5000, s.text)
db.expire_all()
q = build_vat_report(db, a.id, date(2026, 10, 1), date(2026, 12, 31))
check("VMB rätt", g(q, "07") == 20000 and g(q, "10") == 5000)
bs = build_balance_sheet(db, a.id, date(2026, 12, 31))
inv = {row["account"]: row["amount"] for grp in bs["assets"] for row in grp["rows"]}
check("lager minskar, balans går ihop", inv.get("1465", 0) == 0 and inv["1460"] == 190000 and bs["difference"] == 0, (inv, bs["difference"]))
sc = c.get("/vehicles/stock-check", headers=H).json()
check("kontroll stämmer efter försäljning", sc["difference"] == 0, sc)

# Vanlig moms från ingående lager
s2 = c.post(f"/vehicles/{r2.json()['id']}/sell", headers=H, json={"sale_date": "2026-11-02", "sale_price": 150000, "customer_id": cu.id})
db.expire_all()
q = build_vat_report(db, a.id, date(2026, 10, 1), date(2026, 12, 31))
check("vanlig moms rätt", s2.status_code == 200 and g(q, "05") == 120000 and g(q, "10") == 35000, q["boxes"])
check("balans efter vanlig", build_balance_sheet(db, a.id, date(2026, 12, 31))["difference"] == 0)

# Kreditera: tillbaka i lager med ingående status
cr = c.post(f"/sales-invoices/{s.json()['sales_invoice_id']}/credit", headers=H, json={"date": "2026-11-05"})
db.expire_all()
back = db.get(VehicleDB, v1["id"])
check("kredit: tillbaka", cr.status_code == 200 and back.status == "in_stock" and back.opening_stock)

# Ta bort ur lagret, utan bokföring
n = db.query(JournalEntryDB).count()
check("kan tas bort", c.post(f"/vehicles/{r3.json()['id']}/cancel", headers=H).status_code == 200)
db.expire_all()
check("inget bokfört vid borttag", db.query(JournalEntryDB).count() == n)

# Låst period hindrar inte registrering, eftersom inget bokförs
c.put("/company/lock", headers=H, json={"through": "2026-12-31"})
check("ingående bil i låst period går", add("OLD444", "vmb_private", 1000, day="2026-05-05").status_code == 201)
check("vanligt köp i låst period nekas", add("NEW444", "vmb_private", 1000, opening=False, day="2026-05-05").status_code == 400)
c.put("/company/lock", headers=H, json={"through": None})

# Köpeavtal
vid = v1["id"]
check("ingen fil först", c.get(f"/vehicles/{vid}", headers=H).json()["has_file"] is False)
check("fel filtyp nekas", c.post(f"/vehicles/{vid}/file", headers=H, files={"file": ("a.txt", b"x", "text/plain")}).status_code == 400)
check("annat konto kan inte ladda upp", c.post(f"/vehicles/{vid}/file", headers=HB, files={"file": ("a.jpg", b"x", "image/jpeg")}).status_code == 404)
r = c.post(f"/vehicles/{vid}/file", headers=H, files={"file": ("a.jpg", b"avtal", "image/jpeg")})
check("uppladdning", r.status_code == 200, r.text)
check("har fil", c.get(f"/vehicles/{vid}", headers=H).json()["has_file"] is True)
r = c.get(f"/vehicles/{vid}/file", headers=H)
check("fil kan läsas", r.status_code == 200 and r.content == b"avtal", r.status_code)
check("annat konto kan inte läsa", c.get(f"/vehicles/{vid}/file", headers=HB).status_code == 404)
new = add("NEW555", "vmb_private", 5000, opening=False).json()
c.post(f"/vehicles/{new['id']}/file", headers=H, files={"file": ("b.jpg", b"avtal2", "image/jpeg")})
check("vanligt köp: fil på inköpet", c.get(f"/vehicles/{new['id']}/file", headers=H).content == b"avtal2")
db.expire_all()
inv2 = db.get(InvoiceDB, new["purchase_invoice_id"])
check("synlig på fakturan också", bool(inv2.file_path))
import glob
for p in [db.get(VehicleDB, vid).file_path, inv2.file_path]:
    os.remove(os.path.join(os.path.join(ROOT, "uploads"), p))
print("fel:", fails)
sys.exit(1 if fails else 0)
