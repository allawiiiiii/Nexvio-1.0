"use client";

import { useState } from "react";

import { apiFetch } from "@/lib/api";


type InvoiceDetailsProps = {
  invoice: {
    id: number;
    invoice_number: string | null;
    invoice_date: string | null;
    total_amount: number;
    vat_amount: number;
    currency: string;
    doc_type?: string;
  };
};



export default function InvoiceDetails({
  invoice,
}: InvoiceDetailsProps) {

const [isEditing, setIsEditing] = useState(false);

const [invoiceNumber, setInvoiceNumber] = useState(
  invoice.invoice_number ?? ""
);

const [invoiceDate, setInvoiceDate] = useState(
  invoice.invoice_date ?? ""
);

const [totalAmount, setTotalAmount] = useState(
  invoice.total_amount
);

const [vatAmount, setVatAmount] = useState(
  invoice.vat_amount
);

const isReceipt = invoice.doc_type === "receipt";

// Svenska kronor skrivs som kr; andra valutor med sin kod
const unit = invoice.currency === "SEK" ? "kr" : invoice.currency;

async function saveInvoice() {
  const res = await apiFetch(
    `/invoices/${invoice.id}`,
    {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        invoice_number: invoiceNumber,
        invoice_date: invoiceDate,
        total_amount: totalAmount,
        vat_amount: vatAmount,
      }),
    }
  );

  if (!res) {
    return;
  }

  if (!res.ok) {
    alert("Uppgifterna kunde inte sparas.");
    return;
  }

  // Visa de sparade värdena
  window.location.reload();
}

function cancelEdit() {
  setInvoiceNumber(invoice.invoice_number ?? "");
  setInvoiceDate(invoice.invoice_date ?? "");
  setTotalAmount(invoice.total_amount);
  setVatAmount(invoice.vat_amount);

  setIsEditing(false);
}

  return (
    <div className="mb-8 rounded-xl bg-white p-5 shadow lg:p-8">
      <div className="mb-6 flex items-center justify-between">
  <h2 className="text-2xl font-semibold text-slate-900">
    {isReceipt ? "Kvittouppgifter" : "Fakturauppgifter"}
  </h2>

  <div className="flex gap-2">
  {isEditing && (
    <button
    onClick={saveInvoice}
    className="rounded-lg bg-green-600 px-4 py-2 text-sm font-medium text-white hover:bg-green-700"
  >
    Spara
  </button>
  )}

  <button
  onClick={() => {
    if (isEditing) {
      cancelEdit();
    } else {
      setIsEditing(true);
    }
  }}
  className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium hover:bg-slate-100"
>
  {isEditing ? "Avbryt" : "Ändra"}
</button>

</div>
</div>

      <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
        <div>
          <p className="text-sm text-slate-500">{isReceipt ? "Kvittonummer" : "Fakturanummer"}</p>
          {isEditing ? (
  <input
    value={invoiceNumber}
    onChange={(e) => setInvoiceNumber(e.target.value)}
    className="w-full rounded-lg border border-slate-300 px-3 py-2"
  />
) : (
  <p className="text-lg font-medium">
    {invoice.invoice_number || "-"}
  </p>
)}
        </div>

        <div>
          <p className="text-sm text-slate-500">Datum</p>
          {isEditing ? (
  <input
    type="date"
    value={invoiceDate}
    onChange={(e) => setInvoiceDate(e.target.value)}
    className="w-full rounded-lg border border-slate-300 px-3 py-2"
  />
) : (
  <p className="text-lg font-medium">
    {invoice.invoice_date || "-"}
  </p>
)}
        </div>

        <div>
          <p className="text-sm text-slate-500">Totalt</p>
          {isEditing ? (
  <input
    type="number"
    step="0.01"
    value={totalAmount}
    onChange={(e) => setTotalAmount(Number(e.target.value))}
    className="w-full rounded-lg border border-slate-300 px-3 py-2"
  />
) : (
  <p className="text-lg font-medium">
    {invoice.total_amount.toLocaleString("sv-SE")} {unit}
  </p>
)}
        </div>

        <div>
          <p className="text-sm text-slate-500">Moms</p>
          {isEditing ? (
  <input
    type="number"
    step="0.01"
    value={vatAmount}
    onChange={(e) => setVatAmount(Number(e.target.value))}
    className="w-full rounded-lg border border-slate-300 px-3 py-2"
  />
) : (
  <p className="text-lg font-medium">
    {invoice.vat_amount.toLocaleString("sv-SE")} {unit}
  </p>
)}
        </div>
      </div>
    </div>
  );
}