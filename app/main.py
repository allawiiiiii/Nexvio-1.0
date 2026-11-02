# uvicorn app.main:app --reload
# http://127.0.0.1:8000/docs

import os
from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI
from pydantic import BaseModel
from openai import OpenAI
from dotenv import load_dotenv
from app.routers import invoices
from app.routers import dashboard
from app.routers import statements
from app.routers import transactions
from app.routers import auth
from app.routers import journals
from app.routers import vat
from app.routers import sie
from app.routers import receipts
from app.routers import assistant
from app.routers import company
from app.routers import customers
from app.routers import sales_invoices
from app.routers import imports
from app.routers import fortnox
from app.routers import documents

# --------- LOAD ENV ---------
load_dotenv()


# --------- OPENAI CLIENT ---------
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# --------- FASTAPI APP ---------
app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(invoices.router)


# --------- REQUEST MODEL ---------
class ParseRequest(BaseModel):
    text: str


app.include_router(dashboard.router)

app.include_router(statements.router)

app.include_router(transactions.router)

app.include_router(auth.router)

app.include_router(journals.router)

app.include_router(vat.router)

app.include_router(sie.router)

app.include_router(receipts.router)

app.include_router(assistant.router)

app.include_router(company.router)

app.include_router(customers.router)

app.include_router(sales_invoices.router)

app.include_router(imports.router)

app.include_router(fortnox.router)

app.include_router(documents.router)
