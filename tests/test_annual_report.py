"""Egen SQLite-databas. Samma handräknade bolag som bokslutstestet."""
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
from app.models import CompanyDB, OpeningBalanceDB, UserDB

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
Y = 2026


def check(name, cond, extra=""):
    global fails
    print(("OK  " if cond else "FEL ") + name, extra if not cond else "")
    fails += 0 if cond else 1


def ver(day, *lines):
    r = c.post("/journals/manual", headers=H, json={"date": day, "text": "x", "lines": [{"account": acc, "debit": d, "credit": k} for acc, d, k in lines]})
    assert r.status_code == 200, r.text


def post(year, path, **body):
    r = c.post(f"/year-end/{year}/{path}", headers=H, json=body)
    assert r.status_code == 200, r.text


def rep(year=Y):
    db.expire_all()
    r = c.get(f"/year-end/{year}/annual-report", headers=H)
    assert r.status_code == 200, r.text
    return r.json()


db.add(CompanyDB(user_id=uid, name="Testbolaget AB", org_number="556000-0000", registered_office="Stockholm"))
db.add_all([
    OpeningBalanceDB(user_id=uid, year_start="2026-01-01", year_end="2026-12-31", account=acc, amount=amt)
    for acc, amt in [("1930", 500000), ("2081", -25000), ("2091", -475000)]
])
db.commit()
ver("2026-03-01", ("1930", 1250000, 0), ("3001", 0, 1000000), ("2611", 0, 250000))
ver("2026-03-02", ("4010", 400000, 0), ("1930", 0, 400000))
ver("2026-03-03", ("5010", 300000, 0), ("1930", 0, 300000))
ver("2026-03-04", ("6072", 2000, 0), ("1930", 0, 2000))
ver("2026-03-05", ("6310", 12000, 0), ("1930", 0, 12000))
ver("2026-07-15", ("1220", 60000, 0), ("1930", 0, 60000))
c.post("/year-end/assets", headers=H, json={"name": "Maskin", "acquired_on": "2026-07-15", "cost": 60000})

r = rep()
check("utkast varnar före bokslut", any("inte klart" in w for w in r["warnings"]) and any("verksamheten" in w for w in r["warnings"]) and any("anställda" in w for w in r["warnings"]), r["warnings"])

post(Y, "inventory", value=30000)
post(Y, "depreciation")
post(Y, "accruals", items=[
    {"kind": "prepaid", "description": "Försäkring 2027", "account": "6310", "amount": 6000},
    {"kind": "accrued", "description": "El december", "account": "5020", "amount": 2000},
])
post(Y, "tax", adjustment=0)

before = rep()
check("eget kapital före resultatsteg", before["current"]["balance"]["equity"]["year_result"] == 248904 and before["current"]["balance"]["equity"]["retained"] == 475000, before["current"]["balance"]["equity"])
post(Y, "result")
r = rep()
i, b, eq = r["current"]["income"], r["current"]["balance"], r["current"]["balance"]["equity"]

check("nettoomsättning", i["net_sales"] == 1000000)
check("varor: -400 000 +30 000", i["goods"] == -370000, i["goods"])
check("externa: 300 000+2 000+12 000-6 000+2 000", i["external"] == -310000, i["external"])
check("avskrivning", i["depreciation"] == -6000)
check("rörelseresultat 314 000", i["operating_result"] == 314000)
check("skatt", i["tax"] == -65096)
check("årets resultat", i["result"] == 248904)
check("materiella 54 000", b["tangible"] == 54000)
check("lager", b["inventory"] == 30000)
check("fordringar", b["receivables"] == 6000)
check("bank 976 000", b["cash"] == 976000)
check("summa tillgångar", b["total_assets"] == 1066000)
check("bundet 25 000", eq["restricted"] == 25000)
check("balanserat 475 000", eq["retained"] == 475000, eq)
check("årets i EK", eq["year_result"] == 248904)
check("EK 748 904", eq["total"] == 748904)
# 250 000 moms + 65 096 skatt + 2 000 upplupet
check("kortfristiga 317 096", b["short_term"] == 317096, b["short_term"])
check("balans går ihop", b["total_equity_and_liabilities"] == 1066000 and b["difference"] == 0)
check("soliditet 70,3 %", r["current"]["solidity"] == 70.3, r["current"]["solidity"])
check("anläggningsnot", r["current"]["asset_values"] == {"cost": 60000, "accumulated": 6000}, r["current"]["asset_values"])
d = r["disposition"]
check("att disponera", d["available"] == 723904 and d["carried_forward"] == 723904, d)
t = r["tax_basis"]
check("underlag INK2", t["result_before_tax"] == 314000 and t["non_deductible"] == 2000 and t["before_other_adjustments"] == 316000 and t["booked_tax"] == 65096, t)
check("uppgifter saknas fortfarande", not any("inte klart" in w for w in r["warnings"]) and any("verksamheten" in w for w in r["warnings"]))

s = c.put(f"/year-end/{Y}/annual-report", headers=H, json={"business": "Handel", "events": "Inga", "employees": 1, "previous_employees": 0, "dividend": 100000, "other_notes": "Inga säkerheter"})
check("spara uppgifter", s.status_code == 200 and s.json()["details"]["business"] == "Handel", s.text)
r = rep()
check("disposition med utdelning", r["disposition"]["dividend"] == 100000 and r["disposition"]["carried_forward"] == 623904)
check("inga varningar", r["warnings"] == [], r["warnings"])
check("för stor utdelning varnar", any("större" in w for w in c.put(f"/year-end/{Y}/annual-report", headers=H, json={"business": "Handel", "employees": 1, "dividend": 9000000}).json()["warnings"]))
check("negativ utdelning nekas", c.put(f"/year-end/{Y}/annual-report", headers=H, json={"dividend": -1}).status_code == 400)
check("negativt antal nekas", c.put(f"/year-end/{Y}/annual-report", headers=H, json={"employees": -1}).status_code == 422)
check("annat konto ser inte", c.get(f"/year-end/{Y}/annual-report", headers=HB).json()["company"]["name"] is None and c.get(f"/year-end/{Y}/annual-report", headers=HB).json()["current"]["income"]["result"] == 0)

# Nästa år: föregående år stämmer, och gammalt resultat räknas som balanserat
ver("2027-02-01", ("1930", 125000, 0), ("3001", 0, 100000), ("2611", 0, 25000))
n = rep(2027)
check("jämförelsetal", n["previous"]["income"]["result"] == 248904 and n["previous"]["balance"]["total_assets"] == 1066000)
ne = n["current"]["balance"]["equity"]
# 100 000 försäljning, återföring: -6 000 försäkring, +2 000 el
check("nytt års resultat 96 000", n["current"]["income"]["result"] == 96000, n["current"]["income"]["result"])
check("gammal vinst blir balanserad", ne["year_result"] == 96000 and ne["retained"] == 723904 and ne["restricted"] == 25000, ne)
check("balans går ihop nästa år", n["current"]["balance"]["difference"] == 0)
print("fel:", fails)
sys.exit(1 if fails else 0)
