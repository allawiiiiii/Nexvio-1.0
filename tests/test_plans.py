"""Körs med egen SQLite-databas och påhittade AI-svar. Inga riktiga AI-anrop görs."""
import os
import sys
import tempfile

# Varje test får en egen tom databas
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["OPENAI_API_KEY"] = "ingen-riktig-nyckel"
sys.path.insert(0, ROOT)
os.chdir(ROOT)

from types import SimpleNamespace as NS
from unittest.mock import patch

os.environ["PAID_MONTHLY_AI_TOKENS"] = "1000"

from fastapi.testclient import TestClient

from app import manage_user
from app.core.security import create_access_token, hash_password
from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import AiUsageDB, InvoiceDB, JournalEntryDB, UserDB
from app.services import ai, assistant, bookkeeping, documents
from app.services.usage import AiLimitReached, usage_for

Base.metadata.create_all(engine)
db = SessionLocal()
user = UserDB(name="Ny", email="ny@example.com", password_hash=hash_password("x" * 10))
db.add(user)
db.commit()
uid = user.id
fails = 0


def check(name, cond):
    global fails
    print(("OK  " if cond else "FEL ") + name)
    fails += 0 if cond else 1


calls = []
fake = NS(output_text='{"supplier":"Test AB","total_amount":100,"vat_amount":20}', usage=NS(total_tokens=600))


def fake_create(**kwargs):
    calls.append(kwargs)
    return fake


with patch.object(ai.client.responses, "create", fake_create):
    check("nytt konto saknar paket", usage_for(uid) == {"plan": "none", "used": 0, "limit": 0})

    try:
        ai.extract_document("receipt", "text", None, user_id=uid)
        check("AI låst utan paket", False)
    except AiLimitReached as error:
        check("AI låst utan paket, inget anrop", not calls and "inget paket" in str(error))

    H = {"Authorization": "Bearer " + create_access_token({"sub": str(uid)})}
    client = TestClient(app)
    res = client.post("/assistant/chat", headers=H, json={"messages": [{"role": "user", "content": "hej"}]})
    check("assistenten låst: 429", res.status_code == 429 and "låsta" in res.json()["detail"])
    res = client.post("/documents/upload", headers=H, data={"doc_type": "receipt"}, files={"file": ("a.jpg", b"\xff\xd8\xff bild", "image/jpeg")})
    check("uppladdning låst: 400, inget sparat", res.status_code == 400 and "låsta" in res.json()["detail"] and db.query(InvoiceDB).count() == 0)

    doc = InvoiceDB(user_id=uid, doc_type="invoice", status="approved", supplier="Test AB", total_amount=100, vat_amount=20)
    db.add(doc)
    db.commit()
    res = client.post(f"/invoices/{doc.id}/journal", headers=H)
    check("bokföringsförslag låst", res.status_code in (400, 404, 405) and not calls)
    print("    svar:", res.status_code, res.text[:90])
    try:
        bookkeeping.create_purchase_journal(db, doc)
        check("förslag via tjänsten låst", False)
    except bookkeeping.BookkeepingError as error:
        check("förslag via tjänsten låst med tydligt fel", "låsta" in str(error) and not calls)

    queued = InvoiceDB(user_id=uid, doc_type="receipt", status="processing", supplier="kö.jpg", total_amount=0, vat_amount=0)
    db.add(queued)
    db.commit()
    with patch.object(documents, "read_file", lambda d: ("text", None)):
        documents.process_document(queued.id)
    db.expire_all()
    check("köat underlag failar med låsttext", queued.status == "failed" and "låsta" in queued.processing_error)

    check("sidor utan AI fungerar", client.get("/dashboard/", headers=H, follow_redirects=True).status_code == 200 and client.get(f"/journals/?year=2026", headers=H, follow_redirects=True).status_code == 200)

    # Ge paket
    check("okänt paket nekas", manage_user.set_plan("ny@example.com", "free") == 1)
    check("paket ges", manage_user.set_plan("ny@example.com", "paid") == 0)
    check("AI öppen med paket", ai.extract_document("receipt", "text", None, user_id=uid)["supplier"] == "Test AB" and len(calls) == 1)
    ai.extract_document("receipt", "text", None, user_id=uid)
    check("tokens räknas", usage_for(uid)["used"] == 1200)
    try:
        ai.extract_document("receipt", "text", None, user_id=uid)
        check("månadsgräns stoppar", False)
    except AiLimitReached as error:
        check("månadsgräns stoppar", "Månadens" in str(error) and len(calls) == 2)

    # Ta bort paket
    check("paket tas bort", manage_user.set_plan("ny@example.com", "none") == 0)
    db.query(AiUsageDB).delete()
    db.commit()
    try:
        ai.extract_document("receipt", "text", None, user_id=uid)
        check("låst igen", False)
    except AiLimitReached as error:
        check("låst igen", "inget paket" in str(error))

print("fel:", fails)
sys.exit(1 if fails else 0)
