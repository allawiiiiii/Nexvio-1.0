"use client";

import { useState } from "react";

import type { JournalEntry } from "@/components/journals/types";

type InvoiceActionsProps = {
  id: number;
  status: string;
  docType: "invoice" | "receipt";
  hasJournal: boolean;
  onJournalCreated: (journal: JournalEntry) => void;
};

export default function InvoiceActions({
  id,
  status,
  docType,
  hasJournal,
  onJournalCreated,
}: InvoiceActionsProps) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function approveInvoice() {
    const token = localStorage.getItem("access_token");

    if (!token) {
      alert("Du är inte inloggad.");
      return;
    }

    const res = await fetch(`http://127.0.0.1:8000/invoices/${id}/approve`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    if (!res.ok) {
      alert(`Kunde inte godkänna ${docType === "receipt" ? "kvittot" : "fakturan"}.`);
      return;
    }

    window.location.reload();
  }

  async function createJournal() {
    const token = localStorage.getItem("access_token");

    if (!token) {
      alert("Du är inte inloggad.");
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const res = await fetch(`http://127.0.0.1:8000/invoices/${id}/journal`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });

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

  if (status === "approved" && hasJournal) {
    return null;
  }

  return (
    <div className="mt-8 flex flex-wrap gap-4">
      {status !== "approved" && (
        <button
          onClick={approveInvoice}
          className="rounded-lg bg-green-600 px-6 py-3 font-medium text-white transition hover:bg-green-700"
        >
          {docType === "receipt" ? "Godkänn kvitto" : "Godkänn faktura"}
        </button>
      )}

      {status === "approved" && (
        <button
          onClick={createJournal}
          disabled={loading}
          className="rounded-lg bg-[#201C18] px-6 py-3 font-medium text-white transition hover:opacity-90 disabled:opacity-50"
        >
          {loading ? "Skapar..." : "Skapa bokföringsförslag"}
        </button>
      )}

      {error && (
        <p className="w-full rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </p>
      )}
    </div>
  );
}
