import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# "production" på servern; stänger bland annat av API-dokumentationen
ENVIRONMENT = os.getenv("ENVIRONMENT", "development")
IS_PRODUCTION = ENVIRONMENT == "production"

# Webbadresser som får anropa API:t från en annan adress. Behövs inte i
# produktion, där webbplats och API ligger på samma adress.
ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv("ALLOWED_ORIGINS", "http://localhost:3000").split(",")
    if origin.strip()
]

# Stängd som standard i produktion: konton skapas med app.manage_user
REGISTRATION_OPEN = os.getenv(
    "REGISTRATION_OPEN", "false" if IS_PRODUCTION else "true"
).lower() == "true"

# Högst så här många uppladdade underlag per konto och dygn, mot AI-kostnader
DAILY_DOCUMENT_LIMIT = int(os.getenv("DAILY_DOCUMENT_LIMIT", "500"))

# Högst så många AI-tokens per konto och månad, beroende på paket
FREE_MONTHLY_AI_TOKENS = int(os.getenv("FREE_MONTHLY_AI_TOKENS", "200000"))
PAID_MONTHLY_AI_TOKENS = int(os.getenv("PAID_MONTHLY_AI_TOKENS", "5000000"))

UPLOAD_FOLDER = Path("uploads")

INVOICE_UPLOAD_FOLDER = UPLOAD_FOLDER / "invoices"
STATEMENT_UPLOAD_FOLDER = UPLOAD_FOLDER / "statements"
RECEIPT_UPLOAD_FOLDER = UPLOAD_FOLDER / "receipts"

INVOICE_UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)
STATEMENT_UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)
RECEIPT_UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)
