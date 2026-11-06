"""Egen SQLite-databas. Alla förväntade tal är räknade för hand."""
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
from app.models import FixedAssetDB, JournalEntryDB, OpeningBalanceDB, UserDB
from app.services.reports import build_balance_sheet, build_income_statement
from app.services.year_end import depreciation_for_year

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


def post(path, **body):
    return c.post(f"/year-end/{Y}/{path}", headers=H, json=body)


def state():
    db.expire_all()
    return c.get(f"/year-end/{Y}", headers=H).json()


def income():
    db.expire_all()
    return build_income_statement(db, uid, date(Y, 1, 1), date(Y, 12, 31))


def sheet(d=date(Y, 12, 31)):
    db.expire_all()
    return build_balance_sheet(db, uid, d)


def bal(s, acc):
    return sum(r["amount"] for g in s["assets"] + s["equity_and_liabilities"] for r in g["rows"] if r["account"] == acc)


# Avskrivning för hand: 60 000 kr på 5 år = 1 000 kr per månad
A = FixedAssetDB(name="x", acquired_on="2026-07-15", cost=60000, useful_years=5, user_id=uid)
check("första året 6 månader", depreciation_for_year(A, 2026) == 6000)
check("helt år", depreciation_for_year(A, 2027) == 12000)
check("sista året", depreciation_for_year(A, 2031) == 6000)
check("därefter noll", depreciation_for_year(A, 2032) == 0)
check("före köpet noll", depreciation_for_year(A, 2025) == 0)
check("summa = kostnaden", sum(depreciation_for_year(A, y) for y in range(2026, 2033)) == 60000)
T = FixedAssetDB(name="y", acquired_on="2026-01-01", cost=10000, useful_years=3, user_id=uid)
check("öre summeras exakt", round(sum(depreciation_for_year(T, y) for y in range(2026, 2030)), 2) == 10000)

# Bolaget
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

s = state()
check("resultat före bokslut 286 000", s["result"] == 286000, s["result"])

r = c.post("/year-end/assets", headers=H, json={"name": "Maskin", "acquired_on": "2026-07-15", "cost": 60000})
check("tillgång", r.status_code == 201, r.text)
check("fel datum nekas", c.post("/year-end/assets", headers=H, json={"name": "M", "acquired_on": "skräp", "cost": 1}).status_code == 400)
check("annat konto ser inte", c.get("/year-end/assets", headers=HB).json() == [])
check("annat konto kan inte ta bort", c.delete(f"/year-end/assets/{r.json()['id']}", headers=HB).status_code == 404)
check("registret visar 6 000", state()["assets"][0]["depreciation"] == 6000)

# Steg 1: lager
check("negativt lager nekas", post("inventory", value=-1).status_code == 400)
check("samma värde nekas", post("inventory", value=0).status_code == 400)
check("lager", post("inventory", value=30000).status_code == 200)
check("dubbelt nekas", post("inventory", value=31000).status_code == 400)
check("resultat +30 000", income()["result"] == 316000, income()["result"])
check("lager i balansen", bal(sheet(), "1460") == 30000)

# Steg 2: avskrivning
check("avskrivning", post("depreciation").status_code == 200)
check("resultat -6 000", income()["result"] == 310000)
check("ack. avskrivning minskar tillgång", bal(sheet(), "1229") == -6000 and bal(sheet(), "1220") == 60000, (bal(sheet(), "1229"), bal(sheet(), "1220")))

# Steg 3: periodiseringar
check("tom lista nekas", post("accruals", items=[]).status_code == 400)
check("fel konto nekas", post("accruals", items=[{"kind": "prepaid", "description": "x", "account": "1930", "amount": 100}]).status_code == 400)
r = post("accruals", items=[
    {"kind": "prepaid", "description": "Försäkring 2027", "account": "6310", "amount": 6000},
    {"kind": "accrued", "description": "El december", "account": "5020", "amount": 2000},
])
check("periodiseringar", r.status_code == 200, r.text)
check("resultat 314 000", income()["result"] == 314000, income()["result"])
s1 = sheet()
check("1790 och 2990", bal(s1, "1790") == 6000 and bal(s1, "2990") == 2000)

# Steg 4: skatt. 314 000 + 2 000 = 316 000. 316 000 x 20,6 % = 65 096
s = state()
check("skatteunderlag", s["tax"]["non_deductible"] == 2000 and s["tax"]["taxable"] == 316000 and s["tax"]["rounded"] == 316000 and s["tax"]["tax"] == 65096, s["tax"])
check("kan inte ta resultat utan ordning? skatt först", post("tax", adjustment=0).status_code == 200)
check("årets resultat 248 904", income()["result"] == 248904, income()["result"])
check("skatteskuld", bal(sheet(), "2512") == 65096)
check("tidigare steg låst", post("inventory", value=40000).status_code == 400)

# Steg 5: resultat
check("resultat", post("result").status_code == 200)
s2 = sheet()
check("2099 = 248 904", bal(s2, "2099") == 248904, bal(s2, "2099"))
check("rad för årets resultat nollad", s2["year_result"] == 0, s2["year_result"])
check("balansen går ihop", s2["difference"] == 0 and s2["total_assets"] == s2["total_equity_and_liabilities"], s2["difference"])
check("resultaträkningen oförändrad", income()["result"] == 248904)
# Tillgångar: bank 500 000+1 250 000-400 000-300 000-2 000-12 000-60 000 = 976 000, +60 000-6 000 +30 000 +6 000
check("summa tillgångar 1 066 000", s2["total_assets"] == 1066000, s2["total_assets"])
check("alla steg klara", state()["done"] == ["inventory", "depreciation", "accruals", "tax", "result"], state()["done"])

# Nästa år: återföring och öppning
n = sheet(date(2027, 1, 31))
check("nästa år: balans går ihop", n["difference"] == 0, n["difference"])
check("nästa år: 1790 och 2990 borta", bal(n, "1790") == 0 and bal(n, "2990") == 0)
i27 = build_income_statement(db, uid, date(2027, 1, 1), date(2027, 1, 31))
check("nästa år: kostnaden 6 000 - 2 000", i27["result"] == -4000, i27["result"])

# Ångra baklänges
check("kan inte ångra i fel ordning", c.post(f"/year-end/{Y}/undo/tax", headers=H, json={"date": "2026-12-31"}).status_code == 400)
check("okänt steg nekas", c.post(f"/year-end/{Y}/undo/skräp", headers=H, json={"date": "2026-12-31"}).status_code == 400)
count = db.query(JournalEntryDB).count()
check("ångra resultat", c.post(f"/year-end/{Y}/undo/result", headers=H, json={"date": "2026-12-31"}).status_code == 200)
db.expire_all()
check("ingenting raderat, rättelse tillagd", db.query(JournalEntryDB).count() == count + 1)
check("kan göras om", post("result").status_code == 200)
check("2099 fortfarande rätt", bal(sheet(), "2099") == 248904)
c.post(f"/year-end/{Y}/undo/result", headers=H, json={"date": "2026-12-31"})
c.post(f"/year-end/{Y}/undo/tax", headers=H, json={"date": "2026-12-31"})
check("ångra periodiseringar tar båda", c.post(f"/year-end/{Y}/undo/accruals", headers=H, json={"date": "2026-12-31"}).status_code == 200)
n = sheet(date(2027, 1, 31))
check("återföring också ångrad", bal(n, "1790") == 0 and build_income_statement(db, uid, date(2027, 1, 1), date(2027, 1, 31))["result"] == 0, build_income_statement(db, uid, date(2027, 1, 1), date(2027, 1, 31))["result"])
check("resultat tillbaka 310 000", income()["result"] == 310000)

# Justering, avrundning, förlust
s = post("tax", adjustment=-150.5).json()
check("avrundning nedåt till hundratal", s["done"][-1] == "tax" and income()["result"] == 310000 - round(311800 * 0.206), income()["result"])
c.post(f"/year-end/{Y}/undo/tax", headers=H, json={"date": "2026-12-31"})
ver("2026-12-30", ("6991", 500000, 0), ("1930", 0, 500000))
s = state()
check("förlust ger ingen skatt", s["tax"]["tax"] == 0 and s["tax"]["rounded"] == 0, s["tax"])
check("skatt nekas vid förlust", post("tax", adjustment=0).status_code == 400)
check("förlust förs mot eget kapital", post("result").status_code == 200)
s3 = sheet()
check("förlust negativ i 2099", bal(s3, "2099") == -190000 and s3["difference"] == 0, (bal(s3, "2099"), s3["difference"]))

# Lås
c.post(f"/year-end/{Y}/undo/result", headers=H, json={"date": "2026-12-31"})
c.put("/company/lock", headers=H, json={"through": "2026-12-31"})
check("låst år nekas", post("result").status_code == 400)
c.put("/company/lock", headers=H, json={"through": None})
check("ogiltigt år", c.get("/year-end/1500", headers=H).status_code == 400)
print("fel:", fails)
sys.exit(1 if fails else 0)
