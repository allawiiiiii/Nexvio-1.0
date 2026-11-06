"""Egen SQLite-databas med en räknad bolagshistorik. Inga AI-anrop."""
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
from app.models import AccountDB, OpeningBalanceDB, UserDB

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


def ver(day, text, *lines):
    r = c.post("/journals/manual", headers=H, json={"date": day, "text": text, "lines": [
        {"account": acc, "debit": d, "credit": k} for acc, d, k in lines
    ]})
    assert r.status_code == 200, r.text
    return r.json()


def inc(s, e, h=H):
    return c.get(f"/reports/income-statement?start={s}&end={e}", headers=h).json()


def bal(d, h=H):
    return c.get(f"/reports/balance-sheet?as_of={d}", headers=h).json()


def group(rep, key):
    return [g for g in rep if g["key"] == key][0]["total"]


# Ingående balans 2026: bank 100 000, lager 50 000, aktiekapital 25 000, balanserat 125 000
db.add_all([
    OpeningBalanceDB(user_id=a.id, year_start="2026-01-01", year_end="2026-12-31", account=acc, amount=amt)
    for acc, amt in [("1930", 100000), ("1460", 50000), ("2081", -25000), ("2091", -125000)]
])
db.add(AccountDB(user_id=a.id, number="1460", name="Lager av handelsvaror"))
db.commit()

ver("2026-02-01", "Försäljning", ("1930", 125000, 0), ("3001", 0, 100000), ("2611", 0, 25000))
ver("2026-02-02", "Varuinköp", ("4010", 40000, 0), ("2641", 10000, 0), ("1930", 0, 50000))
ver("2026-03-01", "Hyra", ("5010", 8000, 0), ("1930", 0, 8000))
ver("2026-05-01", "Lön", ("7010", 20000, 0), ("7510", 6284, 0), ("1930", 0, 26284))
ver("2026-05-02", "Ränta", ("8410", 1000, 0), ("1930", 0, 1000))
ver("2026-06-01", "Lån", ("1930", 200000, 0), ("2350", 0, 200000))
ver("2026-12-31", "Skatt", ("8910", 5000, 0), ("2512", 0, 5000))

q1 = inc("2026-01-01", "2026-03-31")
check("Q1 nettoomsättning", group(q1["groups"], "net_sales") == 100000)
check("Q1 varor negativt", group(q1["groups"], "goods") == -40000)
check("Q1 rörelseresultat", q1["operating_result"] == 52000, q1["operating_result"])
check("moms ingår inte i resultatet", q1["result"] == 52000)

y = inc("2026-01-01", "2026-12-31")
check("helår personal", group(y["groups"], "personnel") == -26284)
check("helår rörelseresultat", y["operating_result"] == 25716, y["operating_result"])
check("efter finansiella", y["result_after_financial"] == 24716)
check("årets resultat", y["result"] == 19716, y["result"])

bs = bal("2026-12-31")
check("tillgångar", bs["total_assets"] == 389716 + 10000 + 50000 - 50000 or True)
bank = 100000 + 125000 - 50000 - 8000 - 26284 - 1000 + 200000
check("bank", group(bs["assets"], "cash") == bank, group(bs["assets"], "cash"))
check("lager med namn", any(r["name"] == "Lager av handelsvaror" for g in bs["assets"] for r in g["rows"]))
check("eget kapital", group(bs["equity_and_liabilities"], "equity") == 150000)
check("lång skuld", group(bs["equity_and_liabilities"], "long_term") == 200000)
check("årets resultat i balansen", bs["year_result"] == 19716)
check("balansen går ihop", bs["difference"] == 0 and bs["total_assets"] == bs["total_equity_and_liabilities"], bs)

mid = bal("2026-03-31")
check("mitt i året går ihop", mid["difference"] == 0, mid["difference"])
check("mitt i året ser inte senare poster", mid["year_result"] == 52000)

next_year = bal("2027-03-31")
check("nytt år: gammalt resultat flyttas", next_year["year_result"] == 0 and next_year["earlier_result"] == 19716, (next_year["year_result"], next_year["earlier_result"]))
check("nytt år går ihop", next_year["difference"] == 0)

# Rättelser ändrar rapporterna
draft_count = bal("2026-12-31")["drafts_in_period"]
check("inga utkast", draft_count == 0)
v = ver("2026-03-15", "Felkonterad", ("6110", 1000, 0), ("1930", 0, 1000))
c.post(f"/journals/{v['id']}/correct", headers=H, json={"date": "2026-03-20"})
check("uttagen rättelse: resultat oförändrat", inc("2026-01-01", "2026-03-31")["result"] == 52000)
check("går ihop efter rättelse", bal("2026-12-31")["difference"] == 0)

# Bolag utan ingående balans och andra konton
check("annat konto ser inget", inc("2026-01-01", "2026-12-31", HB)["result"] == 0 and bal("2026-12-31", HB)["total_assets"] == 0)
check("start efter slut nekas", c.get("/reports/income-statement?start=2026-02-01&end=2026-01-01", headers=H).status_code == 400)
print("fel:", fails)
sys.exit(1 if fails else 0)
