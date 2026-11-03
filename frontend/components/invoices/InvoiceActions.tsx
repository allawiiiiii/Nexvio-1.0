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
  currency: string;
  total: number;
  hasFile: boolean;
  hasJournal: boolean;
  booked: boolean;
  zeroVat: boolean;
  onJournalCreated: (journal: JournalEntry) => void;
};

export default function InvoiceActions({
  id,
  status,
  docType,
  source,
  currency,
  total,
  hasFile,
  hasJournal,
  booked,
  zeroVat,
  onJournalCreated,
}: InvoiceActionsProps) {
  const router = useRouter();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const isReceipt = docType === "receipt";
  const imported = source !== "nexvio";
  const [totalSek, setTotalSek] = useState("");
  const [reverseCharge, setReverseCharge] = useState("none");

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

  async function addReverseCharge(kind: string) {
    setLoading(true);
    setError(null);

    try {
      const res = await apiFetch(`/invoices/${id}/reverse-charge`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ kind }),
      });

      if (!res) {
        return;
      }

      if (!res.ok) {
        const body = await res.json().catch(() => null);
        setError(typeof body?.detail === "string" ? body.detail : "Omvänd moms kunde inte läggas till.");
        return;
      }

      window.location.reload();
    } catch {
      setError("Kunde inte nå servern.");
    } finally {
      setLoading(false);
    }
  }

  async function convertCurrency() {
    const value = parseFloat(totalSek.replace(/\s/g, "").replace(",", "."));

    if (!(value > 0)) {
      setError("Ange beloppet i kronor.");
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const res = await apiFetch(`/invoices/${id}/convert`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ total_sek: value, reverse_charge: reverseCharge }),
      });

      if (!res) {
        return;
      }

      if (!res.ok) {
        const body = await res.json().catch(() => null);
        setError(typeof body?.detail === "string" ? body.detail : "Kunde inte räkna om beloppet.");
        return;
      }

      window.location.reload();
    } catch {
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
      {currency === "SEK" && zeroVat && hasJournal && !booked && !imported && (
        <div className="rounded-xl border border-[#EBE5DC] bg-[#FAF8F4] p-4 text-sm text-[#6B665F]">
          <p className="font-medium text-[#201C18]">Utländsk säljare utan moms?</p>
          <p className="mt-1">Då ska du själv redovisa momsen. Välj vad köpet gäller.</p>

          <div className="mt-3 flex flex-wrap gap-2">
            {(
              [
                ["eu_services", "Tjänst från EU"],
                ["non_eu_services", "Tjänst utanför EU"],
                ["eu_goods", "Varor från EU"],
              ] as const
            ).map(([kind, label]) => (
              <button
                key={kind}
                onClick={() => addReverseCharge(kind)}
                disabled={loading}
                className="rounded-xl border border-[#EBE5DC] bg-white px-3 py-2 font-medium text-[#201C18] hover:bg-[#F4F1EB] disabled:opacity-50"
              >
                {label}
              </button>
            ))}
          </div>
        </div>
      )}

      {currency !== "SEK" && !booked && (
        <div className="rounded-2xl border border-amber-100 bg-amber-50 p-4 text-sm text-amber-900">
          <p className="font-medium">
            Underlaget är i {currency} ({total.toLocaleString("sv-SE")} {currency})
          </p>

          <p className="mt-1">
            Ange vad det kostade i kronor, till exempel från bankraden. Utländsk moms dras
            inte av, så den blir en del av kostnaden.
          </p>

          <label className="mt-3 block">
            <span className="mb-1 block font-medium">Omvänd moms</span>
            <select
              value={reverseCharge}
              onChange={(e) => setReverseCharge(e.target.value)}
              className="w-full rounded-xl border border-[#EBE5DC] bg-white px-3 py-2 text-[#201C18] outline-none"
            >
              <option value="none">Nej, säljaren tog ut moms eller det gäller inte</option>
              <option value="eu_services">Tjänst från EU, ingen moms på fakturan</option>
              <option value="non_eu_services">Tjänst från land utanför EU</option>
              <option value="eu_goods">Varor från EU, köpt med vårt VAT-nummer</option>
            </select>
          </label>

          <div className="mt-3 flex flex-wrap gap-2">
            <input
              value={totalSek}
              onChange={(e) => setTotalSek(e.target.value)}
              inputMode="decimal"
              placeholder="Belopp i kronor"
              className="rounded-xl border border-[#EBE5DC] bg-white px-3 py-2 text-[#201C18] outline-none focus:border-[#201C18]"
            />

            <button
              onClick={convertCurrency}
              disabled={loading}
              className="rounded-xl bg-[#201C18] px-4 py-2 font-medium text-white hover:opacity-90 disabled:opacity-50"
            >
              Räkna om
            </button>
          </div>
        </div>
      )}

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
