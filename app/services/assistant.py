"""
Nexvios AI-assistent.

Assistenten svarar på frågor med hjälp av verktyg som läser användarens
egen data. Verktyg som ändrar bokföringen utförs aldrig direkt: de blir
"väntande åtgärder" som användaren måste bekräfta i gränssnittet, och
körs då via execute_action.
"""

import json
from datetime import date
from uuid import uuid4

from sqlalchemy.orm import Session

from app.models import InvoiceDB, JournalEntryDB, StatementDB, TransactionDB, UserDB
from app.services.anomalies import find_anomalies, kr
from app.services.bookkeeping import (
    BookkeepingError,
    approve_journal_entry,
    create_purchase_journal,
)
from app.services.matching import link, manual_match_error, match_transactions
from app.services.sie import BAS_ACCOUNT_NAMES
from app.services.usage import check_ai_quota, record_usage
from app.services.vat import build_vat_report, entry_date, parse_date_or_none

MODEL = "gpt-5.5"
MAX_TOOL_ROUNDS = 8
MAX_HISTORY = 20
MAX_ROWS = 50

DATE = {"type": "string", "description": "Datum som YYYY-MM-DD"}
IDS = {"type": "array", "items": {"type": "integer"}}


def tool(name: str, description: str, properties: dict, required: list[str] | None = None):
    return {
        "type": "function",
        "name": name,
        "description": description,
        # Strikt läge kräver att alla fält är obligatoriska; filtren här är valfria
        "strict": False,
        "parameters": {
            "type": "object",
            "properties": properties,
            "required": required or [],
            "additionalProperties": False,
        },
    }


READ_TOOLS = [
    tool(
        "get_overview",
        "Översikt: antal fakturor och kvitton, obetalt belopp, förslag att bokföra, omatchade transaktioner och momsen detta kvartal.",
        {},
    ),
    tool(
        "search_documents",
        "Sök bland leverantörsfakturor (invoice), kvitton (receipt) och kundfakturor (sales_invoice). Kundfakturor har status draft eller booked; supplier är då kundens namn.",
        {
            "doc_type": {"type": "string", "enum": ["invoice", "receipt", "sales_invoice"]},
            "status": {"type": "string", "enum": ["review_required", "approved", "draft", "booked"]},
            "paid": {"type": "boolean"},
            "supplier": {"type": "string", "description": "Del av leverantörens namn"},
            "date_from": DATE,
            "date_to": DATE,
        },
    ),
    tool(
        "spending_by_account",
        "Summerar bokförda kostnader per BAS-konto under en period. Använd för frågor som 'hur mycket har jag lagt på X'.",
        {
            "date_from": DATE,
            "date_to": DATE,
            "account_prefix": {"type": "string", "description": "T.ex. '65' för IT-tjänster, '5' för alla 5xxx-konton"},
            "supplier": {"type": "string"},
        },
        ["date_from", "date_to"],
    ),
    tool(
        "list_journals",
        "Lista verifikationer (bokföringsförslag och bokförda).",
        {
            "status": {"type": "string", "enum": ["draft", "approved"]},
            "kind": {"type": "string", "enum": ["purchase", "payment", "sale"]},
            "supplier": {"type": "string"},
            "date_from": DATE,
            "date_to": DATE,
        },
    ),
    tool(
        "get_journal",
        "Hämta en verifikation med alla rader och underlaget den hör till. Använd för att förklara en kontering.",
        {"journal_id": {"type": "integer"}},
        ["journal_id"],
    ),
    tool(
        "list_transactions",
        "Lista banktransaktioner. Negativa belopp är utbetalningar.",
        {
            "status": {"type": "string", "enum": ["matched", "unmatched"]},
            "date_from": DATE,
            "date_to": DATE,
            "description": {"type": "string", "description": "Del av bankens text"},
        },
    ),
    tool(
        "get_vat_report",
        "Momsrapport (rutorna i momsdeklarationen) för en period, baserad på bokförda verifikationer.",
        {"start": DATE, "end": DATE},
        ["start", "end"],
    ),
    tool(
        "find_anomalies",
        "Letar efter avvikelser: möjliga dubbletter, ovanligt höga belopp, saknade datum, gamla obetalda fakturor, utbetalningar utan underlag och gamla utkast.",
        {},
    ),
]

ACTION_TOOLS = [
    tool(
        "approve_documents",
        "Föreslå att godkänna AI:ns tolkning av fakturor eller kvitton. Kräver användarens bekräftelse.",
        {"document_ids": IDS},
        ["document_ids"],
    ),
    tool(
        "create_journal_suggestions",
        "Föreslå att skapa AI-bokföringsförslag för godkända fakturor eller kvitton. Kräver användarens bekräftelse.",
        {"document_ids": IDS},
        ["document_ids"],
    ),
    tool(
        "approve_journals",
        "Föreslå att bokföra utkast till verifikationer. Kräver användarens bekräftelse.",
        {"journal_ids": IDS},
        ["journal_ids"],
    ),
    tool(
        "match_transaction",
        "Föreslå att koppla en banktransaktion till en faktura eller ett kvitto. Kräver användarens bekräftelse.",
        {"transaction_id": {"type": "integer"}, "document_id": {"type": "integer"}},
        ["transaction_id", "document_id"],
    ),
    tool(
        "run_auto_matching",
        "Föreslå att köra automatisk matchning av omatchade transaktioner. Kräver användarens bekräftelse.",
        {},
    ),
]

ACTION_NAMES = {t["name"] for t in ACTION_TOOLS}


def system_prompt(user: UserDB) -> str:
    return f"""
Du är Nexvios AI-assistent för ett svenskt småföretag. Användaren heter {user.name}.
Dagens datum är {date.today().isoformat()}.

Svara alltid på svenska, kort och tydligt.

Data:
- Använd alltid verktygen för siffror om användarens ekonomi. Hitta aldrig på belopp, datum eller leverantörer.
- Hänvisa till underlag med markdown-länkar: använd fältet "link" från verktygen, t.ex. [Telia](/invoices/12),
  och sidorna [Kundfakturor](/sales-invoices), [Bokföring](/journals), [Transaktioner](/transactions), [Moms](/moms), [Kvitton](/receipts).
- Belopp skrivs i kronor med mellanslag som tusentalsavgränsare, t.ex. 12 500 kr.

Bokföringsfrågor:
- Förklara enligt BAS-kontoplanen och svenska regler (bokföringslagen, mervärdesskattelagen).
- Var tydlig med att det är vägledning. Vid osäkerhet eller större beslut: rekommendera en redovisningskonsult.

Ändringar:
- Du kan aldrig ändra något själv. Verktygen approve_documents, create_journal_suggestions,
  approve_journals, match_transaction och run_auto_matching förbereder bara en åtgärd
  som användaren bekräftar med en knapp.
- Förklara kort vad åtgärden gör och be användaren bekräfta nedan.
- Föreslå bara åtgärder som användaren bett om eller som tydligt hjälper till med frågan.
""".strip()


# --------- Hjälpfunktioner ---------


def user_documents(db: Session, user_id: int):
    return db.query(InvoiceDB).filter(InvoiceDB.user_id == user_id)


def user_journals(db: Session, user_id: int):
    return db.query(JournalEntryDB).filter(JournalEntryDB.user_id == user_id)


def user_transactions(db: Session, user_id: int):
    return (
        db.query(TransactionDB)
        .join(StatementDB, TransactionDB.statement_id == StatementDB.id)
        .filter(StatementDB.user_id == user_id)
    )


def in_range(value: date | None, date_from: str | None, date_to: str | None) -> bool:
    start = parse_date_or_none(date_from)
    end = parse_date_or_none(date_to)

    if (start or end) and value is None:
        return False

    if start and value < start:
        return False

    if end and value > end:
        return False

    return True


def contains(text: str | None, needle: str | None) -> bool:
    return not needle or needle.lower() in (text or "").lower()


def document_row(doc: InvoiceDB) -> dict:
    return {
        "id": doc.id,
        "type": {"receipt": "kvitto", "sales_invoice": "kundfaktura"}.get(doc.doc_type, "leverantörsfaktura"),
        "due_date": doc.due_date,
        "supplier": doc.supplier,
        "number": doc.invoice_number,
        "date": doc.invoice_date,
        "total": doc.total_amount,
        "vat": doc.vat_amount,
        "status": doc.status,
        "paid": doc.paid,
        "link": f"/sales-invoices/{doc.id}" if doc.doc_type == "sales_invoice" else f"/invoices/{doc.id}",
    }


def journal_row(entry: JournalEntryDB) -> dict:
    d = entry_date(entry)

    return {
        "id": entry.id,
        "verification_number": entry.verification_number,
        "status": entry.status,
        "kind": entry.kind,
        "date": d.isoformat() if d else None,
        "series": entry.series,
        "supplier": entry.counterparty,
        "text": entry.text,
        "imported": entry.source != "nexvio",
        "document_id": entry.invoice_id,
        "total": round(sum(line.debit for line in entry.lines), 2),
    }


def limited(rows: list) -> dict:
    return {"count": len(rows), "rows": rows[:MAX_ROWS], "truncated": len(rows) > MAX_ROWS}


# --------- Läsverktyg ---------


def run_read_tool(db: Session, user: UserDB, name: str, args: dict):
    if name == "get_overview":
        # Samma siffror som översiktssidan
        from app.routers.dashboard import get_dashboard

        return get_dashboard(db=db, current_user=user).model_dump()

    if name == "search_documents":
        docs = [
            document_row(doc)
            for doc in user_documents(db, user.id).order_by(InvoiceDB.invoice_date.desc())
            if (not args.get("doc_type") or doc.doc_type == args["doc_type"])
            and (not args.get("status") or doc.status == args["status"])
            and ("paid" not in args or doc.paid == args["paid"])
            and contains(doc.supplier, args.get("supplier"))
            and in_range(parse_date_or_none(doc.invoice_date), args.get("date_from"), args.get("date_to"))
        ]

        return limited(docs)

    if name == "spending_by_account":
        prefix = args.get("account_prefix") or ""
        totals: dict[str, float] = {}
        entries = []

        for entry in user_journals(db, user.id).filter(JournalEntryDB.status == "approved"):
            if not in_range(entry_date(entry), args["date_from"], args["date_to"]):
                continue

            if not contains(entry.counterparty, args.get("supplier")):
                continue

            matched = False

            for line in entry.lines:
                # Utan prefix räknas kostnadskontona 4000–7999
                relevant = line.account.startswith(prefix) if prefix else "4000" <= line.account <= "7999"

                if relevant:
                    totals[line.account] = totals.get(line.account, 0) + line.debit - line.credit
                    matched = True

            if matched:
                entries.append(journal_row(entry))

        return {
            "accounts": [
                {
                    "account": account,
                    "name": BAS_ACCOUNT_NAMES.get(account, f"Konto {account}"),
                    "amount": round(amount, 2),
                }
                for account, amount in sorted(totals.items())
            ],
            "total": round(sum(totals.values()), 2),
            "entries": limited(entries),
            "note": "Endast bokförda verifikationer räknas. Belopp exklusive moms.",
        }

    if name == "list_journals":
        rows = [
            journal_row(entry)
            for entry in user_journals(db, user.id).order_by(JournalEntryDB.created_at.desc())
            if (not args.get("status") or entry.status == args["status"])
            and (not args.get("kind") or entry.kind == args["kind"])
            and contains(entry.counterparty, args.get("supplier"))
            and in_range(entry_date(entry), args.get("date_from"), args.get("date_to"))
        ]

        return limited(rows)

    if name == "get_journal":
        entry = user_journals(db, user.id).filter(JournalEntryDB.id == args["journal_id"]).first()

        if entry is None:
            return {"error": "Verifikationen finns inte."}

        return {
            **journal_row(entry),
            "lines": [
                {
                    "account": line.account,
                    "account_name": BAS_ACCOUNT_NAMES.get(line.account),
                    "description": line.description,
                    "debit": line.debit,
                    "credit": line.credit,
                }
                for line in entry.lines
            ],
            "document": (
                {**document_row(entry.invoice), "summary": entry.invoice.ai_summary}
                if entry.invoice
                else None
            ),
        }

    if name == "list_transactions":
        rows = [
            {
                "id": t.id,
                "date": t.date,
                "description": t.description,
                "amount": t.amount,
                "status": t.status,
                "document_id": t.matched_invoice_id,
            }
            for t in user_transactions(db, user.id).order_by(TransactionDB.date.desc())
            if (not args.get("status") or t.status == args["status"])
            and contains(t.description, args.get("description"))
            and in_range(parse_date_or_none(t.date), args.get("date_from"), args.get("date_to"))
        ]

        return limited(rows)

    if name == "get_vat_report":
        start = parse_date_or_none(args["start"])
        end = parse_date_or_none(args["end"])

        if not start or not end or end < start:
            return {"error": "Ogiltig period."}

        return build_vat_report(db, user.id, start, end)

    if name == "find_anomalies":
        return {"findings": find_anomalies(db, user.id)}

    return {"error": f"Okänt verktyg: {name}"}


# --------- Åtgärder (kräver bekräftelse) ---------


def plan_action(db: Session, user: UserDB, name: str, args: dict) -> dict:
    """
    Kontrollerar en föreslagen åtgärd och beskriver den för användaren.
    Returnerar {"summary", "arguments"} eller {"error"}.
    """
    if name == "approve_documents":
        docs = (
            user_documents(db, user.id)
            .filter(
                InvoiceDB.id.in_(args["document_ids"]),
                InvoiceDB.doc_type.in_(["invoice", "receipt"]),
                InvoiceDB.status != "approved",
            )
            .all()
        )

        if not docs:
            return {"error": "Inga av underlagen behöver godkännas."}

        names = ", ".join(f"{d.supplier} ({kr(d.total_amount)})" for d in docs)

        return {
            "summary": f"Godkänn {len(docs)} underlag: {names}",
            "arguments": {"document_ids": [d.id for d in docs]},
        }

    if name == "create_journal_suggestions":
        has_journal = db.query(JournalEntryDB.invoice_id).filter(JournalEntryDB.kind == "purchase")

        docs = (
            user_documents(db, user.id)
            .filter(
                InvoiceDB.id.in_(args["document_ids"]),
                InvoiceDB.status == "approved",
                InvoiceDB.source == "nexvio",
                InvoiceDB.id.not_in(has_journal),
            )
            .all()
        )

        if not docs:
            return {"error": "Underlagen måste vara godkända och sakna bokföringsförslag."}

        return {
            "summary": f"Skapa bokföringsförslag för {len(docs)} underlag: "
            + ", ".join(d.supplier for d in docs),
            "arguments": {"document_ids": [d.id for d in docs]},
        }

    if name == "approve_journals":
        entries = (
            user_journals(db, user.id)
            .filter(JournalEntryDB.id.in_(args["journal_ids"]), JournalEntryDB.status == "draft")
            .all()
        )

        if not entries:
            return {"error": "Det finns inga utkast att bokföra bland dem."}

        return {
            "summary": f"Bokför {len(entries)} verifikationer: "
            + ", ".join(
                f"{e.counterparty} ({'betalning' if e.kind == 'payment' else 'inköp'})"
                for e in entries
            ),
            "arguments": {"journal_ids": [e.id for e in entries]},
        }

    if name == "match_transaction":
        transaction = user_transactions(db, user.id).filter(TransactionDB.id == args["transaction_id"]).first()
        doc = user_documents(db, user.id).filter(InvoiceDB.id == args["document_id"]).first()

        if transaction is None or doc is None:
            return {"error": "Transaktionen eller underlaget finns inte."}

        error = manual_match_error(doc, transaction)

        if error:
            return {"error": error}

        return {
            "summary": (
                f"Koppla banktransaktionen {transaction.date} \"{transaction.description}\" "
                f"({kr(transaction.amount, 2)}) till {doc.supplier}"
            ),
            "arguments": {"transaction_id": transaction.id, "document_id": doc.id},
        }

    if name == "run_auto_matching":
        return {
            "summary": "Kör automatisk matchning av omatchade utbetalningar mot fakturor och kvitton",
            "arguments": {},
        }

    return {"error": f"Okänd åtgärd: {name}"}


def execute_action(db: Session, user: UserDB, name: str, args: dict) -> str:
    """Utför en åtgärd som användaren har bekräftat. Returnerar ett resultatmeddelande."""
    # Kontrollera igen: datan kan ha ändrats sedan förslaget gjordes
    plan = plan_action(db, user, name, args)

    if "error" in plan:
        raise BookkeepingError(plan["error"])

    args = plan["arguments"]

    if name == "approve_documents":
        docs = user_documents(db, user.id).filter(InvoiceDB.id.in_(args["document_ids"])).all()

        for doc in docs:
            doc.status = "approved"

        db.commit()

        return f"{len(docs)} underlag godkända."

    if name == "create_journal_suggestions":
        created, failed = 0, []

        for doc in user_documents(db, user.id).filter(InvoiceDB.id.in_(args["document_ids"])):
            try:
                create_purchase_journal(db, doc)
                created += 1
            except Exception as error:
                failed.append(f"{doc.supplier}: {error}")

        message = f"{created} bokföringsförslag skapade."

        if failed:
            message += " Misslyckades: " + "; ".join(failed)

        return message

    if name == "approve_journals":
        entries = (
            user_journals(db, user.id)
            .filter(JournalEntryDB.id.in_(args["journal_ids"]))
            .order_by(JournalEntryDB.id)
            .all()
        )

        booked = []

        for entry in entries:
            approve_journal_entry(db, entry, user.id)
            booked.append(str(entry.verification_number))

        return f"{len(booked)} verifikationer bokförda (nr {', '.join(booked)})."

    if name == "match_transaction":
        transaction = user_transactions(db, user.id).filter(TransactionDB.id == args["transaction_id"]).first()
        doc = user_documents(db, user.id).filter(InvoiceDB.id == args["document_id"]).first()

        link(db, doc, transaction)
        db.commit()

        if doc.doc_type == "receipt":
            return f"Transaktionen är kopplad till kvittot från {doc.supplier}."

        return f"Transaktionen är kopplad till {doc.supplier}. Ett betalningsförslag väntar under Bokföring."

    if name == "run_auto_matching":
        matches = match_transactions(db, user.id)

        return f"{matches} transaktioner matchades."

    raise BookkeepingError(f"Okänd åtgärd: {name}")


# --------- Chattloop ---------


def chat(db: Session, user: UserDB, messages: list[dict], client=None) -> dict:
    """
    Kör en fråga genom modellen med verktyg. Returnerar svaret och de
    åtgärder som väntar på användarens bekräftelse.
    """
    if client is None:
        from app.services.ai import client

    check_ai_quota(user.id)

    input_items: list = [
        {"role": m["role"], "content": m["content"]} for m in messages[-MAX_HISTORY:]
    ]

    pending_actions = []

    for _ in range(MAX_TOOL_ROUNDS):
        response = client.responses.create(
            model=MODEL,
            instructions=system_prompt(user),
            input=input_items,
            tools=READ_TOOLS + ACTION_TOOLS,
        )

        record_usage(user.id, response)

        calls = [item for item in response.output if item.type == "function_call"]

        if not calls:
            return {"reply": response.output_text, "pending_actions": pending_actions}

        input_items += response.output

        for call in calls:
            try:
                args = json.loads(call.arguments or "{}")

                if call.name in ACTION_NAMES:
                    plan = plan_action(db, user, call.name, args)

                    if "error" in plan:
                        result = plan
                    else:
                        action = {
                            "id": uuid4().hex,
                            "tool": call.name,
                            "arguments": plan["arguments"],
                            "summary": plan["summary"],
                        }
                        pending_actions.append(action)
                        result = {
                            "status": "väntar på användarens bekräftelse",
                            "summary": plan["summary"],
                        }
                else:
                    result = run_read_tool(db, user, call.name, args)
            except Exception as error:
                print("Assistant tool failed:", call.name, error)
                result = {"error": "Verktyget misslyckades."}

            input_items.append(
                {
                    "type": "function_call_output",
                    "call_id": call.call_id,
                    "output": json.dumps(result, ensure_ascii=False, default=str),
                }
            )

    return {
        "reply": "Jag hann inte bli klar med frågan. Försök gärna att formulera den mer avgränsat.",
        "pending_actions": pending_actions,
    }
