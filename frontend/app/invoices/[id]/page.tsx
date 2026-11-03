"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";

import InvoiceHeader from "@/components/invoices/InvoiceHeader";
import InvoiceDetails from "@/components/invoices/InvoiceDetails";
import InvoiceSummary from "@/components/invoices/InvoiceSummary";
import InvoiceActions from "@/components/invoices/InvoiceActions";
import JournalEditor from "@/components/journals/JournalEditor";
import type { JournalEntry } from "@/components/journals/types";
import { apiFetch } from "@/lib/api";

type Invoice = {
  id: number;
  supplier: string;
  status: string;
  invoice_number: string | null;
  total_amount: number;
  vat_amount: number;
  invoice_date: string | null;
  ai_summary: string | null;
  paid: boolean;
  paid_date: string | null;
  doc_type: "invoice" | "receipt";
  source: string;
  currency: string;
  has_file: boolean;
};

export default function InvoicePage() {
  const params = useParams();
  const id = params.id;

  const [invoice, setInvoice] = useState<Invoice | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const [journal, setJournal] = useState<JournalEntry | null>(null);
  const [payment, setPayment] = useState<JournalEntry | null>(null);

  useEffect(() => {
    async function loadInvoice() {
      try {
        const res = await apiFetch(`/invoices/${id}`);

        if (!res) {
          return;
        }

        if (!res.ok) {
          throw new Error("Failed to fetch invoice");
        }

        const data: Invoice = await res.json();

        setInvoice(data);

        const journalsRes = await apiFetch(`/invoices/${id}/journals`);

        if (journalsRes?.ok) {
          const journals: JournalEntry[] = await journalsRes.json();

          setJournal(journals.find((j) => j.kind === "purchase") ?? null);
          setPayment(journals.find((j) => j.kind === "payment") ?? null);
        }
      } catch (err) {
        console.error("Invoice fetch failed:", err);
        setError(true);
      } finally {
        setLoading(false);
      }
    }

    loadInvoice();
  }, [id]);

  if (loading) {
    return (
      <main className="min-h-screen bg-[#FAF8F4] flex items-center justify-center">
        <p className="text-[#6B665F]">Laddar...</p>
      </main>
    );
  }

  if (error || !invoice) {
    return (
      <main className="min-h-screen bg-[#FAF8F4] flex items-center justify-center">
        <div className="rounded-3xl border border-[#EBE5DC] bg-white p-10 shadow-sm">
          <h1
            className="text-3xl text-[#201C18]"
            style={{ fontFamily: "var(--font-serif)" }}
          >
            Underlaget kunde inte hittas
          </h1>

          <p className="mt-3 text-[#6B665F]">
            Kontrollera att fakturan eller kvittot finns kvar.
          </p>
        </div>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-[#FAF8F4]">
      <div className="mx-auto max-w-7xl px-4 py-6 lg:px-8 lg:py-10">
        <InvoiceHeader
          supplier={invoice.supplier}
          status={invoice.status}
          paid={invoice.paid}
          paidDate={invoice.paid_date}
          docType={invoice.doc_type}
        />

        <div className="mt-8 grid grid-cols-1 gap-6 xl:grid-cols-[2fr_1fr]">
          <div className="min-w-0 space-y-6">
            <InvoiceDetails invoice={invoice} />
          </div>

          <div className="min-w-0 space-y-6">
            <InvoiceSummary summary={invoice.ai_summary} />

            <InvoiceActions
              id={invoice.id}
              status={invoice.status}
              docType={invoice.doc_type}
              source={invoice.source}
              currency={invoice.currency}
              total={invoice.total_amount}
              hasFile={invoice.has_file}
              hasJournal={journal !== null}
              zeroVat={invoice.vat_amount === 0}
              booked={journal?.status === "approved" || payment?.status === "approved"}
              onJournalCreated={setJournal}
            />

            {journal && (
              <JournalEditor
                key={`${journal.id}-${journal.status}`}
                journal={journal}
                onChange={setJournal}
              />
            )}

            {payment && (
              <JournalEditor
                key={`${payment.id}-${payment.status}`}
                journal={payment}
                onChange={(updated) => {
                  setPayment(updated);

                  // Borttaget betalningsförslag = matchningen kopplades bort
                  if (updated === null) {
                    setInvoice({ ...invoice, paid: false, paid_date: null });
                  }
                }}
              />
            )}
          </div>
        </div>
      </div>
    </main>
  );
}
