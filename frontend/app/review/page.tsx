"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { AlertTriangle, CheckCircle2, Loader2 } from "lucide-react";

import Header from "@/components/layout/Header";
import Sidebar from "@/components/layout/Sidebar";
import BatchUpload from "@/components/ui/BatchUpload";
import { apiFetch } from "@/lib/api";

type Row = {
  id: number;
  doc_type: "invoice" | "receipt";
  supplier: string;
  date: string | null;
  total: number;
  vat: number;
  currency: string;
  filename: string | null;
  accounts?: string[];
  reasons?: string[];
  error?: string | null;
};

type Inbox = {
  processing: Row[];
  failed: Row[];
  ready: Row[];
  needs_review: Row[];
  payments_ready: number;
  bank_without_document: { id: number; date: string; description: string; amount: number }[];
  receipts_without_bank: { id: number; supplier: string; date: string | null; total: number }[];
  has_statements: boolean;
};

function kr(value: number, currency = "SEK") {
  const amount = value.toLocaleString("sv-SE", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  return currency === "SEK" ? `${amount} kr` : `${amount} ${currency}`;
}

function SectionTitle({ title, hint }: { title: string; hint?: string }) {
  return (
    <div className="border-b border-[#EBE5DC] px-6 py-5">
      <h2
        className="text-2xl text-[#201C18]"
        style={{ fontFamily: "var(--font-serif)" }}
      >
        {title}
      </h2>

      {hint && <p className="mt-1 text-sm text-[#6B665F]">{hint}</p>}
    </div>
  );
}

function DocumentRow({ row, children }: { row: Row; children?: React.ReactNode }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-4 border-b border-[#F4F1EB] px-6 py-4 last:border-b-0">
      <div className="min-w-0">
        <Link
          href={`/invoices/${row.id}`}
          className="font-medium text-[#201C18] underline-offset-4 hover:underline"
        >
          {row.supplier}
        </Link>

        <p className="text-sm text-[#6B665F]">
          {row.doc_type === "receipt" ? "Kvitto" : "Faktura"} · {row.date ?? "Datum saknas"}
          {row.accounts && row.accounts.length > 0 && ` · Konto ${row.accounts.join(", ")}`}
        </p>

        {children}
      </div>

      <div className="text-right text-sm">
        <p className="font-medium text-[#201C18]">{kr(row.total, row.currency)}</p>
        <p className="text-[#6B665F]">Moms {kr(row.vat, row.currency)}</p>
      </div>
    </div>
  );
}

export default function ReviewPage() {
  const [inbox, setInbox] = useState<Inbox | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ kind: "success" | "error"; text: string } | null>(null);

  const load = useCallback(async () => {
    const res = await apiFetch("/documents/inbox");

    if (res?.ok) {
      setInbox(await res.json());
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  // Följ inläsningen medan filer läses
  const processing = inbox?.processing.length ?? 0;

  useEffect(() => {
    if (processing === 0) {
      return;
    }

    const timer = setInterval(load, 3000);
    return () => clearInterval(timer);
  }, [processing, load]);

  async function bookAll() {
    if (!inbox) {
      return;
    }

    const count = inbox.ready.length;

    if (
      !confirm(
        `Bokför ${count} underlag${inbox.payments_ready ? ` och ${inbox.payments_ready} betalningar` : ""}? Bokförda verifikationer kan inte ändras i efterhand.`,
      )
    ) {
      return;
    }

    setBusy(true);
    setNotice(null);

    try {
      const res = await apiFetch("/documents/book-safe", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ document_ids: inbox.ready.map((row) => row.id) }),
      });

      if (!res) {
        return;
      }

      if (!res.ok) {
        setNotice({ kind: "error", text: "Bokföringen misslyckades." });
        return;
      }

      const data = await res.json();

      setNotice({
        kind: "success",
        text:
          `${data.booked} underlag bokförda` +
          (data.payments ? `, ${data.payments} betalningar bokförda` : "") +
          (data.skipped ? `. ${data.skipped} hoppades över och behöver granskas.` : "."),
      });

      await load();
    } finally {
      setBusy(false);
    }
  }

  async function retry(id: number) {
    const res = await apiFetch(`/documents/${id}/retry`, { method: "POST" });

    if (res && !res.ok) {
      setNotice({ kind: "error", text: "Filen kunde inte läsas om." });
    }

    await load();
  }

  async function remove(id: number) {
    if (!confirm("Ta bort filen?")) {
      return;
    }

    const res = await apiFetch(`/invoices/${id}`, { method: "DELETE" });

    if (res && !res.ok) {
      setNotice({ kind: "error", text: "Filen kunde inte tas bort." });
    }

    await load();
  }

  const nothingToDo =
    inbox &&
    inbox.processing.length + inbox.failed.length + inbox.ready.length + inbox.needs_review.length === 0;

  return (
    <div className="flex min-h-screen flex-col bg-[#FAF8F4] lg:flex-row">
      <Sidebar />

      <main className="min-w-0 flex-1 px-4 py-6 lg:p-10">
        <Header />

        <div className="mb-10 flex flex-wrap items-start justify-between gap-6">
          <div>
            <h1
              className="text-4xl lg:text-5xl text-[#201C18]"
              style={{ fontFamily: "var(--font-serif)" }}
            >
              Granska
            </h1>

            <p className="mt-2 max-w-2xl text-[#6B665F]">
              Ladda upp alla kvitton och fakturor på en gång. Nexvio läser dem, föreslår
              bokföringen och visar bara det du behöver titta på.
            </p>
          </div>

          <div className="flex flex-wrap items-start gap-3">
            <BatchUpload docType="receipt" label="Ladda upp kvitton" />
            <BatchUpload docType="invoice" label="Ladda upp fakturor" />
          </div>
        </div>

        {notice && (
          <p
            className={`mb-6 rounded-2xl border px-5 py-4 text-sm ${
              notice.kind === "success"
                ? "border-green-100 bg-green-50 text-green-800"
                : "border-red-100 bg-red-50 text-red-700"
            }`}
          >
            {notice.text}
          </p>
        )}

        {nothingToDo && (
          <div className="mb-6 flex items-center gap-3 rounded-3xl border border-[#EBE5DC] bg-white p-6 text-[#201C18] shadow-sm">
            <CheckCircle2 className="text-green-600" size={20} />
            Inget väntar på granskning.
          </div>
        )}

        <div className="space-y-6">
          {inbox && inbox.processing.length > 0 && (
            <div className="flex items-center gap-3 rounded-3xl border border-[#EBE5DC] bg-white p-6 text-[#201C18] shadow-sm">
              <Loader2 size={20} className="animate-spin" />
              Nexvio läser {inbox.processing.length} filer. Du kan göra annat så länge.
            </div>
          )}

          {inbox && inbox.failed.length > 0 && (
            <section className="overflow-hidden rounded-3xl border border-red-100 bg-white shadow-sm">
              <SectionTitle title={`Kunde inte läsas (${inbox.failed.length})`} />

              {inbox.failed.map((row) => (
                <div
                  key={row.id}
                  className="flex flex-wrap items-center justify-between gap-4 border-b border-[#F4F1EB] px-6 py-4 last:border-b-0"
                >
                  <div>
                    <p className="font-medium text-[#201C18]">{row.filename ?? row.supplier}</p>
                    <p className="text-sm text-red-700">{row.error}</p>
                  </div>

                  <div className="flex gap-2">
                    <button
                      onClick={() => retry(row.id)}
                      className="rounded-xl border border-[#EBE5DC] px-4 py-2 text-sm font-medium text-[#201C18] hover:bg-[#FAF8F4]"
                    >
                      Försök igen
                    </button>
                    <button
                      onClick={() => remove(row.id)}
                      className="rounded-xl px-4 py-2 text-sm font-medium text-red-600 hover:bg-red-50"
                    >
                      Ta bort
                    </button>
                  </div>
                </div>
              ))}
            </section>
          )}

          {inbox && inbox.needs_review.length > 0 && (
            <section className="overflow-hidden rounded-3xl border border-[#EBE5DC] bg-white shadow-sm">
              <SectionTitle
                title={`Behöver granskas (${inbox.needs_review.length})`}
                hint="Öppna underlaget, rätta det som behövs och bokför. Rätt konto kommer Nexvio ihåg till nästa gång."
              />

              {inbox.needs_review.map((row) => (
                <DocumentRow key={row.id} row={row}>
                  <p className="mt-1 flex items-start gap-1.5 text-sm text-amber-700">
                    <AlertTriangle size={14} className="mt-0.5 shrink-0" />
                    {row.reasons?.join(" · ")}
                  </p>
                </DocumentRow>
              ))}
            </section>
          )}

          {inbox && inbox.ready.length > 0 && (
            <section className="overflow-hidden rounded-3xl border border-[#EBE5DC] bg-white shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-4 border-b border-[#EBE5DC] px-6 py-5">
                <div>
                  <h2
                    className="text-2xl text-[#201C18]"
                    style={{ fontFamily: "var(--font-serif)" }}
                  >
                    Klara att bokföra ({inbox.ready.length})
                  </h2>

                  <p className="mt-1 text-sm text-[#6B665F]">
                    Känd leverantör, samma konto som senast och beloppen stämmer.
                  </p>
                </div>

                <button
                  onClick={bookAll}
                  disabled={busy}
                  className="rounded-xl bg-green-600 px-5 py-3 text-sm font-medium text-white hover:bg-green-700 disabled:opacity-50"
                >
                  {busy ? "Bokför..." : `Bokför alla ${inbox.ready.length}`}
                </button>
              </div>

              {inbox.ready.map((row) => (
                <DocumentRow key={row.id} row={row} />
              ))}
            </section>
          )}

          {inbox && inbox.has_statements && (
            <section className="grid gap-6 xl:grid-cols-2">
              <div className="overflow-hidden rounded-3xl border border-[#EBE5DC] bg-white shadow-sm">
                <SectionTitle
                  title={`Bankrader utan underlag (${inbox.bank_without_document.length})`}
                  hint="Utbetalningar där det saknas kvitto eller faktura."
                />

                {inbox.bank_without_document.length === 0 ? (
                  <p className="px-6 py-5 text-sm text-[#6B665F]">Inget saknas.</p>
                ) : (
                  inbox.bank_without_document.map((t) => (
                    <div
                      key={t.id}
                      className="flex justify-between gap-4 border-b border-[#F4F1EB] px-6 py-3 text-sm last:border-b-0"
                    >
                      <span className="min-w-0 truncate text-[#201C18]">
                        {t.date} · {t.description}
                      </span>
                      <span className="shrink-0 font-medium text-[#201C18]">{kr(t.amount)}</span>
                    </div>
                  ))
                )}
              </div>

              <div className="overflow-hidden rounded-3xl border border-[#EBE5DC] bg-white shadow-sm">
                <SectionTitle
                  title={`Kvitton utan bankrad (${inbox.receipts_without_bank.length})`}
                  hint="Hittades inte i kontoutdragen. Kanske betalda privat, eller ännu inte importerade."
                />

                {inbox.receipts_without_bank.length === 0 ? (
                  <p className="px-6 py-5 text-sm text-[#6B665F]">Inget saknas.</p>
                ) : (
                  inbox.receipts_without_bank.map((r) => (
                    <Link
                      key={r.id}
                      href={`/invoices/${r.id}`}
                      className="flex justify-between gap-4 border-b border-[#F4F1EB] px-6 py-3 text-sm last:border-b-0 hover:bg-[#FCFBF8]"
                    >
                      <span className="min-w-0 truncate text-[#201C18]">
                        {r.date ?? "Datum saknas"} · {r.supplier}
                      </span>
                      <span className="shrink-0 font-medium text-[#201C18]">{kr(r.total)}</span>
                    </Link>
                  ))
                )}
              </div>
            </section>
          )}
        </div>
      </main>
    </div>
  );
}
