"use client";

import { useState } from "react";
import Link from "next/link";
import { CheckCircle2, Plus, Trash2 } from "lucide-react";

import { API_URL } from "@/lib/api";

import type { JournalEntry } from "./types";

type EditableLine = {
  account: string;
  description: string;
  debit: string;
  credit: string;
};

type JournalEditorProps = {
  journal: JournalEntry;
  onChange: (journal: JournalEntry | null) => void;
};

function toEditable(journal: JournalEntry): EditableLine[] {
  return journal.lines.map((line) => ({
    account: line.account,
    description: line.description ?? "",
    debit: line.debit ? String(line.debit) : "",
    credit: line.credit ? String(line.credit) : "",
  }));
}

function parseAmount(value: string) {
  const parsed = parseFloat(value.replace(/\s/g, "").replace(",", "."));
  return Number.isFinite(parsed) ? parsed : 0;
}

function formatKr(value: number) {
  return `${value.toLocaleString("sv-SE", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })} kr`;
}

export default function JournalEditor({
  journal,
  onChange,
}: JournalEditorProps) {
  const [lines, setLines] = useState<EditableLine[]>(() => toEditable(journal));
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const isDraft = journal.status === "draft";
  const isPayment = journal.kind === "payment";

  const totalDebit = lines.reduce((sum, l) => sum + parseAmount(l.debit), 0);
  const totalCredit = lines.reduce((sum, l) => sum + parseAmount(l.credit), 0);
  const balanced = Math.abs(totalDebit - totalCredit) <= 0.01;

  async function request(path: string, init: RequestInit) {
    const token = localStorage.getItem("access_token");

    if (!token) {
      setError("Du är inte inloggad.");
      return null;
    }

    setBusy(true);
    setError(null);

    try {
      const res = await fetch(`${API_URL}/journals/${journal.id}${path}`, {
        ...init,
        headers: {
          ...init.headers,
          Authorization: `Bearer ${token}`,
        },
      });

      const data = await res.json();

      if (!res.ok) {
        setError(data.detail ?? "Något gick fel.");
        return null;
      }

      return data;
    } catch (err) {
      console.error("Journal request failed:", err);
      setError("Kunde inte nå servern.");
      return null;
    } finally {
      setBusy(false);
    }
  }

  async function saveLines() {
    const data: JournalEntry | null = await request("/lines", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        lines: lines.map((l) => ({
          account: l.account.trim(),
          description: l.description.trim() || null,
          debit: parseAmount(l.debit),
          credit: parseAmount(l.credit),
        })),
      }),
    });

    if (data) {
      setLines(toEditable(data));
      setEditing(false);
      onChange(data);
    }
  }

  async function approve() {
    const data: JournalEntry | null = await request("/approve", {
      method: "POST",
    });

    if (data) {
      onChange(data);
    }
  }

  async function remove() {
    const question = isPayment
      ? "Ta bort betalningsförslaget? Transaktionen kopplas bort från fakturan och fakturan markeras som obetald."
      : "Ta bort bokföringsförslaget? Du kan skapa ett nytt efteråt.";

    if (!confirm(question)) {
      return;
    }

    const data = await request("", { method: "DELETE" });

    if (data) {
      onChange(null);
    }
  }

  function cancelEditing() {
    setLines(toEditable(journal));
    setEditing(false);
    setError(null);
  }

  function updateLine(index: number, field: keyof EditableLine, value: string) {
    setLines((current) =>
      current.map((line, i) => (i === index ? { ...line, [field]: value } : line)),
    );
  }

  const inputClass =
    "w-full rounded-xl border border-[#EFE9DF] bg-white px-3 py-2 text-sm text-[#201C18] outline-none transition focus:border-[#201C18]";

  return (
    <div className="rounded-2xl border border-[#EFE9DF] bg-white p-6 shadow-sm">
      <div className="mb-6 flex items-start justify-between gap-4">
        <div>
          <h2
            className="text-2xl text-[#201C18]"
            style={{ fontFamily: "var(--font-serif)" }}
          >
            {isDraft
              ? isPayment
                ? "Betalningsförslag"
                : "Bokföringsförslag"
              : `Verifikation ${journal.verification_number}`}
          </h2>

          <p className="mt-1 text-sm text-[#6B665F]">
            {isDraft
              ? isPayment
                ? "Betalning matchad mot banken – granska och godkänn"
                : "AI-genererat förslag – granska och godkänn"
              : `${isPayment ? "Betalning bokförd" : "Bokförd"} ${journal.approved_at?.slice(0, 10) ?? ""}`}
          </p>
        </div>

        {isDraft ? (
          <span className="rounded-full bg-amber-50 px-3 py-1 text-sm font-medium text-amber-700">
            Utkast
          </span>
        ) : (
          <span className="inline-flex items-center gap-2 rounded-full bg-green-50 px-3 py-1 text-sm font-medium text-green-700">
            <CheckCircle2 size={16} />
            Bokförd
          </span>
        )}
      </div>

      {editing ? (
        <div className="@container space-y-3">
          <div className="hidden grid-cols-[4.5rem_1fr_5.5rem_5.5rem_2rem] gap-2 px-1 text-xs font-medium uppercase tracking-wider text-[#6B665F] @lg:grid">
            <span>Konto</span>
            <span>Beskrivning</span>
            <span>Debet</span>
            <span>Kredit</span>
            <span />
          </div>

          {lines.map((line, index) => (
            <div
              key={index}
              className="grid grid-cols-[4.5rem_1fr_1fr_2rem] items-end gap-2 border-b border-[#F0ECE5] pb-3 @lg:grid-cols-[4.5rem_1fr_5.5rem_5.5rem_2rem] @lg:items-center @lg:border-0 @lg:pb-0"
            >
              <label className="min-w-0">
                <span className="mb-1 block text-xs text-[#6B665F] @lg:hidden">Konto</span>
                <input
                  value={line.account}
                  onChange={(e) => updateLine(index, "account", e.target.value)}
                  inputMode="numeric"
                  maxLength={4}
                  className={inputClass}
                />
              </label>
              <label className="col-span-3 min-w-0 @lg:col-span-1">
                <span className="mb-1 block text-xs text-[#6B665F] @lg:hidden">Beskrivning</span>
                <input
                  value={line.description}
                  onChange={(e) => updateLine(index, "description", e.target.value)}
                  className={inputClass}
                />
              </label>
              <label className="col-span-2 min-w-0 @lg:col-span-1">
                <span className="mb-1 block text-xs text-[#6B665F] @lg:hidden">Debet</span>
                <input
                  value={line.debit}
                  onChange={(e) => updateLine(index, "debit", e.target.value)}
                  inputMode="decimal"
                  className={`${inputClass} text-right`}
                />
              </label>
              <label className="min-w-0">
                <span className="mb-1 block text-xs text-[#6B665F] @lg:hidden">Kredit</span>
                <input
                  value={line.credit}
                  onChange={(e) => updateLine(index, "credit", e.target.value)}
                  inputMode="decimal"
                  className={`${inputClass} text-right`}
                />
              </label>
              <button
                onClick={() => setLines((current) => current.filter((_, i) => i !== index))}
                className="flex h-8 w-8 items-center justify-center rounded-lg text-[#6B665F] transition hover:bg-[#FDFBF7] hover:text-red-600"
                aria-label="Ta bort rad"
              >
                <Trash2 size={16} />
              </button>
            </div>
          ))}

          <button
            onClick={() =>
              setLines((current) => [
                ...current,
                { account: "", description: "", debit: "", credit: "" },
              ])
            }
            className="inline-flex items-center gap-2 rounded-xl px-3 py-2 text-sm font-medium text-[#6B665F] transition hover:bg-[#FDFBF7] hover:text-[#201C18]"
          >
            <Plus size={16} />
            Lägg till rad
          </button>
        </div>
      ) : (
        <div className="space-y-4">
          {lines.map((line, index) => (
            <div
              key={index}
              className="rounded-2xl border border-[#F0ECE5] bg-[#FDFBF7] p-4"
            >
              <div className="flex items-start justify-between gap-4">
                <div>
                  <p className="font-medium text-[#201C18]">Konto {line.account}</p>
                  <p className="mt-1 text-sm text-[#6B665F]">{line.description}</p>
                </div>

                <div className="text-right text-sm">
                  <p className="font-medium text-[#201C18]">
                    Debet: {formatKr(parseAmount(line.debit))}
                  </p>
                  <p className="mt-1 font-medium text-[#6B665F]">
                    Kredit: {formatKr(parseAmount(line.credit))}
                  </p>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      <div className="mt-6 border-t border-[#EFE9DF] pt-5 text-sm">
        <div className="flex justify-between">
          <span className="text-[#6B665F]">Debet</span>
          <span className="font-medium text-[#201C18]">{formatKr(totalDebit)}</span>
        </div>

        <div className="mt-2 flex justify-between">
          <span className="text-[#6B665F]">Kredit</span>
          <span className="font-medium text-[#201C18]">{formatKr(totalCredit)}</span>
        </div>

        {!balanced && (
          <p className="mt-3 text-sm font-medium text-red-600">
            Differens {formatKr(Math.abs(totalDebit - totalCredit))} – verifikationen balanserar inte.
          </p>
        )}
      </div>

      {error && (
        <p className="mt-4 rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>
      )}

      {!isDraft && journal.corrected_by_id !== null && (
        <p className="mt-6 text-sm font-medium text-[#6B665F]">Verifikationen är rättad.</p>
      )}

      {!isDraft && journal.corrected_by_id === null && journal.kind !== "correction" && (
        <Link
          href={`/journals/new?correct=${journal.id}`}
          className="mt-6 inline-flex rounded-lg border border-[#EFE9DF] px-5 py-2.5 text-sm font-medium text-[#201C18] transition hover:bg-[#FDFBF7]"
        >
          Rätta verifikationen
        </Link>
      )}

      {isDraft && (
        <div className="mt-6 flex flex-wrap gap-3">
          {editing ? (
            <>
              <button
                onClick={saveLines}
                disabled={busy || !balanced}
                className="rounded-lg bg-[#3A281B] px-5 py-2.5 text-sm font-medium text-white transition hover:opacity-90 disabled:opacity-50"
              >
                {busy ? "Sparar..." : "Spara ändringar"}
              </button>
              <button
                onClick={cancelEditing}
                disabled={busy}
                className="rounded-lg border border-[#EFE9DF] px-5 py-2.5 text-sm font-medium text-[#201C18] transition hover:bg-[#FDFBF7]"
              >
                Avbryt
              </button>
            </>
          ) : (
            <>
              <button
                onClick={approve}
                disabled={busy || !balanced}
                className="rounded-lg bg-green-600 px-5 py-2.5 text-sm font-medium text-white transition hover:bg-green-700 disabled:opacity-50"
              >
                {busy ? "Bokför..." : "Godkänn och bokför"}
              </button>
              <button
                onClick={() => setEditing(true)}
                disabled={busy}
                className="rounded-lg border border-[#EFE9DF] px-5 py-2.5 text-sm font-medium text-[#201C18] transition hover:bg-[#FDFBF7]"
              >
                Redigera
              </button>
              <button
                onClick={remove}
                disabled={busy}
                className="rounded-lg px-5 py-2.5 text-sm font-medium text-red-600 transition hover:bg-red-50"
              >
                Ta bort förslag
              </button>
            </>
          )}
        </div>
      )}
    </div>
  );
}
