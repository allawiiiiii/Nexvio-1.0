from openai import OpenAI
import base64
import os
import json

from dotenv import load_dotenv

from app.services.usage import check_ai_quota, record_usage

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


def create_response(user_id: int, **kwargs):
    """Alla AI-anrop för ett konto går hit, så att månadens gräns gäller dem."""
    check_ai_quota(user_id)
    response = client.responses.create(**kwargs)
    record_usage(user_id, response)

    return response


def extract_invoice_data(raw_text: str):
    response = client.responses.create(
        model="gpt-5.5",
        input=f"""
You are an expert accounting assistant.

Extract the following fields from this invoice.

Return ONLY valid JSON.

Rules:
- supplier: string
- invoice_number: string
- invoice_date: YYYY-MM-DD
- total_amount: number
- vat_amount: number
- ai_summary: string in Swedish (maximum 2 short sentences)

The summary should briefly describe:
- who sent the invoice
- what the invoice is for
- the total amount

Do not include currency symbols in numeric fields.
Do not include spaces in numbers.

Do not include currency symbols.
Do not include spaces in numbers.

Fields:
- supplier
- invoice_number
- invoice_date
- total_amount
- vat_amount

Invoice:

{raw_text}
""",
    )

    return json.loads(response.output_text)


def suggest_journal_entry(invoice):
    if invoice.doc_type == "receipt":
        document = "receipt for a purchase that is already paid from the company bank account"
        credit_rule = "- Credit the full amount to 1930 (Företagskonto), not 2440."
    else:
        document = "supplier invoice"
        credit_rule = "- Credit the full amount to 2440 (Leverantörsskulder)."

    response = create_response(
        invoice.user_id,
        model="gpt-5.5",
        input=f"""
You are a certified Swedish accountant.

Create a Swedish BAS journal entry for this {document}.

Rules:
- Use BAS account numbers.
- Separate VAT.
{credit_rule}
- Debit and credit must balance exactly.
- Write every description in Swedish.
- Return ONLY valid JSON.

JSON format:

{{
    "lines": [
        {{
            "account": "4010",
            "description": "Inköp",
            "debit": 10000,
            "credit": 0
        }},
        {{
            "account": "2641",
            "description": "Ingående moms",
            "debit": 2500,
            "credit": 0
        }},
        {{
            "account": "2440",
            "description": "Leverantörsskuld",
            "debit": 0,
            "credit": 12500
        }}
    ]
}}

Invoice

Supplier:
{invoice.supplier}

Invoice date:
{invoice.invoice_date}

Category:
{invoice.category}

Total:
{invoice.total_amount}

VAT:
{invoice.vat_amount}

Summary:
{invoice.ai_summary}
""",
    )

    return json.loads(response.output_text)


def extract_document(
    doc_type: str,
    raw_text: str | None,
    image: tuple[bytes, str] | None = None,
    *,
    user_id: int,
):
    """
    Läser en faktura eller ett kvitto, antingen som text (PDF med textlager)
    eller som bild (foto eller skannad PDF). image är (bytes, mime-typ).
    """
    document = "receipt" if doc_type == "receipt" else "supplier invoice"

    instructions = f"""
You are an expert accounting assistant.

Extract the following fields from this Swedish {document}.

Return ONLY valid JSON with these fields:
- supplier: string (the company that sold the goods or services)
- invoice_number: string or null (invoice, receipt or transaction number)
- invoice_date: YYYY-MM-DD
- due_date: YYYY-MM-DD or null
- total_amount: number (total including VAT)
- vat_amount: number (total VAT, 0 if none is shown)
- currency: ISO code, e.g. SEK or EUR
- ai_summary: string in Swedish (maximum 2 short sentences: from whom, what and how much)

Do not include currency symbols or spaces in numbers.
"""

    content = [{"type": "input_text", "text": instructions}]

    if raw_text:
        content.append({"type": "input_text", "text": f"Document:\n\n{raw_text}"})

    if image is not None:
        data, mime = image
        encoded = base64.b64encode(data).decode("ascii")
        content.append(
            {"type": "input_image", "image_url": f"data:{mime};base64,{encoded}"}
        )

    response = create_response(
        user_id,
        model="gpt-5.5",
        input=[{"role": "user", "content": content}],
    )

    # Modellen svarar ibland med JSON i ett kodblock
    text = response.output_text.strip().removeprefix("```json").removeprefix("```").removesuffix("```")

    return json.loads(text)
