"""Egen SQLite-databas. Månadssiffror räknade för hand."""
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
from types import SimpleNamespace as NS


from fastapi.testclient import TestClient

from app.core.security import create_access_token, hash_password
from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import UserDB
from app.routers.dashboard import month_figures, month_start
from app.services.closing import vat_deadline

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


def ver(day, *lines):
    r = c.post("/journals/manual", headers=H, json={"date": day, "text": "x", "lines": [{"account": acc, "debit": d, "credit": k} for acc, d, k in lines]})
    assert r.status_code == 200, r.text
    return r.json()


check("månadsstart", month_start(date(2027, 1, 15), 1) == date(2026, 12, 1))
today = date.today()
this = month_start(today).isoformat()
last = month_start(today, 1).isoformat()

ver(this, ("4010", 1000, 0), ("1930", 0, 1000))
ver(this, ("5010", 300, 0), ("1930", 0, 300))
ver(this, ("5611", 200, 0), ("6110", 100, 0), ("1930", 0, 300))
ver(this, ("7010", 400, 0), ("1930", 0, 400))
ver(this, ("3001", 0, 5000), ("1930", 5000, 0))
ver(last, ("4010", 1600, 0), ("1930", 0, 1600))
m = ver(this, ("6110", 500, 0), ("1930", 0, 500))
c.post(f"/journals/{m['id']}/correct", headers=H, json={"date": this})

r = c.get("/dashboard/", headers=H, follow_redirects=True)
check("översikten svarar", r.status_code == 200, r.text[:200])
d = r.json()
# Rättelsen tar ut sin verifikation, men den räknas inte som egen bokning
check("bokförda denna månad 6", d["booked_this_month"] == 6, d["booked_this_month"])
check("förra månaden 1", d["booked_last_month"] == 1)
check("kostnader 2 000", d["costs_this_month"] == 2000, d["costs_this_month"])
check("förra månadens kostnader 1 600", d["costs_last_month"] == 1600)
br = {x["label"]: x["amount"] for x in d["cost_breakdown"]}
check("fördelning", br == {"Varor och material": 1000, "Lokal": 300, "Fordon och resor": 200, "Övriga kostnader": 100, "Personal": 400}, br)
check("största först", d["cost_breakdown"][0]["label"] == "Varor och material")
q = (today.month - 1) // 3 + 1
check("förfallodag", d["vat_quarter_due"] == vat_deadline(today.year, q).isoformat(), d["vat_quarter_due"])
e = c.get("/dashboard/", headers=HB, follow_redirects=True).json()
check("annat konto tomt", e["costs_this_month"] == 0 and e["cost_breakdown"] == [] and e["booked_this_month"] == 0)

jan = month_figures(db, a.id, date(2027, 1, 15))
check("årsskifte fungerar", jan["booked_this_month"] == 0 and isinstance(jan["cost_breakdown"], list))
print("fel:", fails)
sys.exit(1 if fails else 0)
