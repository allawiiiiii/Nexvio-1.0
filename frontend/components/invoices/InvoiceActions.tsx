"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { FileText, Trash2 } from "lucide-react";

import type { JournalEntry } from "@/components/journals/types";
import { apiFetch, openFile } from "@/lib/api";

type InvoiceActionsProps = {
  id: number;
  status: string;
  docType: "invoice" | "receipt";
  source: string;
  hasFile: boolean;
  hasJournal: boolean;
  booked: boolean;
  onJournalCreated: (journal: JournalEntry) => void;
};

export default function InvoiceActions({
  id,
  status,
  docType,
  source,
  hasFile,
  hasJournal,
  booked,
  onJournalCreated,
}: InvoiceActionsProps) {
  const router = useRouter();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const isReceipt = docType === "receipt";
  const imported = source !== "nexvio";

  async function approveInvoice() {
    const res = await apiFetch(`/invoices/${id}/approve`, { method: "POST" });

    if (!res) {
      return;
    }

    if (!res.ok) {
      alert(`Kunde inte godkänna ${isReceipt ? "kvittot" : "fakturan"}.`);
      return;
    }

    window.location.reload();
  }

  async function createJournal() {
    setLoading(true);
    setError(null);

    try {
      const res = await apiFetch(`/invoices/${id}/journal`, { method: "POST" });

      if (!res) {
        return;
      }

      if (!res.ok) {
        const body = await res.json().catch(() => null);
        setError(body?.detail ?? "Kunde inte skapa bokföringsförslag.");
        return;
      }

      const data: JournalEntry = await res.json();

      onJournalCreated(data);
    } catch (err) {
      console.error("Journal creation failed:", err);
      setError("Kunde inte nå servern.");
    } finally {
      setLoading(false);
    }
  }

  async function deleteDocument() {
    const what = isReceipt ? "kvittot" : "fakturan";

    if (
      !confirm(
        `Ta bort ${what}? Bokföringsförslag som hör till ${what} tas också bort, och en kopplad banktransaktion blir omatchad igen.`,
      )
    ) {
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const res = await apiFetch(`/invoices/${id}`, { method: "DELETE" });

      if (!res) {
        return;
      }

      if (!res.ok) {
        const body = await res.json().catch(() => null);
        setError(body?.detail ?? `Kunde inte ta bort ${what}.`);
        return;
      }

      router.push(isReceipt ? "/receipts" : "/invoices");
    } catch {
      setError("Kunde inte nå servern.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="mt-8 space-y-4">
      <div className="flex flex-wrap gap-4">
        {status !== "approved" && (
          <button
            onClick={approveInvoice}
            className="rounded-lg bg-green-600 px-6 py-3 font-medium text-white transition hover:bg-green-700"
          >
            {isReceipt ? "Godkänn kvitto" : "Godkänn faktura"}
          </button>
        )}

        {status === "approved" && !hasJournal && !imported && (
          <button
            onClick={createJournal}
            disabled={loading}
            className="rounded-lg bg-[#201C18] px-6 py-3 font-medium text-white transition hover:opacity-90 disabled:opacity-50"
          >
            {loading ? "Skapar..." : "Skapa bokföringsförslag"}
          </button>
        )}

        {hasFile && (
          <button
            onClick={async () => {
              if (!(await openFile(`/invoices/${id}/file`))) {
                setError("Originalfilen kunde inte öppnas.");
              }
            }}
            className="inline-flex items-center gap-2 rounded-lg border border-[#EBE5DC] bg-white px-4 py-3 text-sm font-medium text-[#201C18] transition hover:bg-[#FAF8F4]"
          >
            <FileText size={16} />
            Visa original
          </button>
        )}

        {!booked && (
          <button
            onClick={deleteDocument}
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-lg px-4 py-3 text-sm font-medium text-red-600 transition hover:bg-red-50 disabled:opacity-50"
          >
            <Trash2 size={16} />
            {isReceipt ? "Ta bort kvitto" : "Ta bort faktura"}
          </button>
        )}
      </div>

      {imported && (
        <p className="text-xs text-[#6B665F]">
          Importerad från Fortnox och redan bokförd där. Verifikationen finns under Bokföring.
        </p>
      )}

      {booked && (
        <p className="text-xs text-[#6B665F]">
          {isReceipt ? "Kvittot är bokfört" : "Fakturan är bokförd"} och kan därför inte tas bort.
          Enligt bokföringslagen ska bokförda verifikationer rättas, inte raderas.
        </p>
      )}

      {error && (
        <p className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>
      )}
    </div>
  );
}
