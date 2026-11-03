"use client";

import { FormEvent, Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { ArrowLeft, Plus, Trash2 } from "lucide-react";

import Header from "@/components/layout/Header";
import Sidebar from "@/components/layout/Sidebar";
import type { JournalEntry } from "@/components/journals/types";
import { apiFetch } from "@/lib/api";

type EditableLine = {
  account: string;
  description: string;
  debit: string;
  credit: string;
};

const EMPTY_LINE: EditableLine = { account: "", description: "", debit: "", credit: "" };

const inputClass =
  "w-full rounded-xl border border-[#EBE5DC] bg-white px-3 py-2 text-sm text-[#201C18] outline-none transition focus:border-[#201C18]";

function parseAmount(value: string) {
  const parsed = parseFloat(value.replace(/\s/g, "").replace(",", "."));
  return Number.isFinite(parsed) ? parsed : 0;
}

function formatKr(value: number) {
  return `${value.toLocaleString("sv-SE", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} kr`;
}

function today() {
  const now = new Date();
  now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
  return now.toISOString().slice(0, 10);
}

function JournalForm() {
  const router = useRouter();
  const correctId = useSearchParams().get("correct");

  const [original, setOriginal] = useState<JournalEntry | null>(null);
  const [date, setDate] = useState(today);
  const [text, setText] = useState("");
  const [lines, setLines] = useState<EditableLine[]>([{ ...EMPTY_LINE }, { ...EMPTY_LINE }]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!correctId) {
      return;
    }

    async function loadOriginal() {
      const res = await apiFetch(`/journals/${correctId}`);

      if (!res) {
        return;
      }

      if (!res.ok) {
        setError("Verifikationen kunde inte hämtas.");
        return;
      }

      const entry: JournalEntry = await res.json();

      setOriginal(entry);
      setLines(
        entry.lines.map((line) => ({
          account: line.account,
          description: line.description ?? "",
          debit: line.debit ? String(line.debit) : "",
          credit: line.credit ? String(line.credit) : "",
        })),
      );
    }

    loadOriginal().catch(() => setError("Kunde inte nå servern."));
  }, [correctId]);

  const totalDebit = lines.reduce((sum, line) => sum + parseAmount(line.debit), 0);
  const totalCredit = lines.reduce((sum, line) => sum + parseAmount(line.credit), 0);
  const balanced = totalDebit > 0 && Math.abs(totalDebit - totalCredit) <= 0.01;
  const originalNumber = original ? `${original.series}${original.verification_number}` : "";

  function updateLine(index: number, change: Partial<EditableLine>) {
    setLines((current) =>
      current.map((line, i) => (i === index ? { ...line, ...change } : line)),
    );
  }

  function linesForApi() {
    return lines.map((line) => ({
      account: line.account.trim(),
      description: line.description.trim() || null,
      debit: parseAmount(line.debit),
      credit: parseAmount(line.credit),
    }));
  }

  async function send(path: string, body: object) {
    setBusy(true);
    setError(null);

    try {
      const res = await apiFetch(path, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });

      if (!res) {
        return;
      }

      if (!res.ok) {
        const data = await res.json().catch(() => null);
        setError(typeof data?.detail === "string" ? data.detail : "Verifikationen kunde inte bokföras.");
        return;
      }

      router.push("/journals");
    } catch {
      setError("Kunde inte nå servern.");
    } finally {
      setBusy(false);
    }
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();

    if (correctId) {
      send(`/journals/${correctId}/correct`, { date, lines: linesForApi() });
    } else {
      send("/journals/manual", { date, text, lines: linesForApi() });
    }
  }

  return (
    <div className="flex min-h-screen flex-col bg-[#FAF8F4] lg:flex-row">
      <Sidebar />

      <main className="min-w-0 flex-1 px-4 py-6 lg:p-10">
        <Header />

        <Link
          href="/journals"
          className="mb-6 inline-flex items-center gap-2 text-sm text-[#6B665F] transition-colors hover:text-[#201C18]"
        >
          <ArrowLeft size={18} />
          Tillbaka till bokföringen
        </Link>

        <h1
          className="text-4xl text-[#201C18] lg:text-5xl"
          style={{ fontFamily: "var(--font-serif)" }}
        >
          {correctId ? `Rätta ${originalNumber}` : "Ny verifikation"}
        </h1>

        <p className="mt-2 mb-8 max-w-3xl text-[#6B665F]">
          {correctId
            ? "Den gamla verifikationen ligger kvar. Nexvio bokför en omvänd verifikation som tar ut den, och sedan raderna nedan om du behåller dem."
            : "För det som inte har ett kvitto eller en faktura, till exempel skatteinbetalningar, lån eller eget kapital."}
        </p>

        <form
          onSubmit={onSubmit}
          className="@container max-w-4xl rounded-3xl border border-[#EBE5DC] bg-white p-6 shadow-sm"
        >
          <div className="mb-6 grid gap-4 @lg:grid-cols-[12rem_1fr]">
            <label className="block">
              <span className="mb-1 block text-sm font-medium text-[#201C18]">Bokföringsdatum</span>
              <input
                type="date"
                required
                value={date}
                onChange={(e) => setDate(e.target.value)}
                className={inputClass}
              />
            </label>

            {!correctId && (
              <label className="block">
                <span className="mb-1 block text-sm font-medium text-[#201C18]">Text</span>
                <input
                  required
                  maxLength={200}
                  value={text}
                  placeholder="T.ex. Inbetalning till skattekontot"
                  onChange={(e) => setText(e.target.value)}
                  className={inputClass}
                />
              </label>
            )}
          </div>

          <div className="space-y-3">
            <div className="hidden grid-cols-[4.5rem_1fr_7rem_7rem_2rem] gap-2 px-1 text-xs font-medium uppercase tracking-wider text-[#6B665F] @lg:grid">
              <span>Konto</span>
              <span>Beskrivning</span>
              <span>Debet</span>
              <span>Kredit</span>
              <span />
            </div>

            {lines.map((line, index) => (
              <div
                key={index}
                className="grid grid-cols-[4.5rem_1fr_1fr_2rem] items-end gap-2 border-b border-[#F0ECE5] pb-3 @lg:grid-cols-[4.5rem_1fr_7rem_7rem_2rem] @lg:items-center @lg:border-0 @lg:pb-0"
              >
                <label className="min-w-0">
                  <span className="mb-1 block text-xs text-[#6B665F] @lg:hidden">Konto</span>
                  <input
                    value={line.account}
                    inputMode="numeric"
                    maxLength={4}
                    onChange={(e) => updateLine(index, { account: e.target.value })}
                    className={inputClass}
                  />
                </label>

                <label className="col-span-3 min-w-0 @lg:col-span-1">
                  <span className="mb-1 block text-xs text-[#6B665F] @lg:hidden">Beskrivning</span>
                  <input
                    value={line.description}
                    onChange={(e) => updateLine(index, { description: e.target.value })}
                    className={inputClass}
                  />
                </label>

                <label className="col-span-2 min-w-0 @lg:col-span-1">
                  <span className="mb-1 block text-xs text-[#6B665F] @lg:hidden">Debet</span>
                  <input
                    value={line.debit}
                    inputMode="decimal"
                    onChange={(e) => updateLine(index, { debit: e.target.value })}
                    className={`${inputClass} text-right`}
                  />
                </label>

                <label className="min-w-0">
                  <span className="mb-1 block text-xs text-[#6B665F] @lg:hidden">Kredit</span>
                  <input
                    value={line.credit}
                    inputMode="decimal"
                    onChange={(e) => updateLine(index, { credit: e.target.value })}
                    className={`${inputClass} text-right`}
                  />
                </label>

                <button
                  type="button"
                  onClick={() => setLines((current) => current.filter((_, i) => i !== index))}
                  aria-label="Ta bort rad"
                  className="flex h-8 w-8 items-center justify-center rounded-lg text-[#6B665F] transition hover:bg-[#FAF8F4] hover:text-red-600"
                >
                  <Trash2 size={16} />
                </button>
              </div>
            ))}

            <button
              type="button"
              onClick={() => setLines((current) => [...current, { ...EMPTY_LINE }])}
              className="inline-flex items-center gap-2 rounded-xl px-3 py-2 text-sm font-medium text-[#6B665F] transition hover:bg-[#FAF8F4] hover:text-[#201C18]"
            >
              <Plus size={16} />
              Lägg till rad
            </button>
          </div>

          <div className="mt-6 border-t border-[#EBE5DC] pt-5 text-sm">
            <div className="flex justify-between">
              <span className="text-[#6B665F]">Debet</span>
              <span className="font-medium text-[#201C18]">{formatKr(totalDebit)}</span>
            </div>

            <div className="mt-2 flex justify-between">
              <span className="text-[#6B665F]">Kredit</span>
              <span className="font-medium text-[#201C18]">{formatKr(totalCredit)}</span>
            </div>

            {Math.abs(totalDebit - totalCredit) > 0.01 && (
              <p className="mt-3 font-medium text-red-600">
                Differens {formatKr(Math.abs(totalDebit - totalCredit))} – verifikationen balanserar inte.
              </p>
            )}
          </div>

          {error && (
            <p className="mt-4 rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>
          )}

          <div className="mt-6 flex flex-wrap gap-3">
            <button
              type="submit"
              disabled={busy || !balanced}
              className="rounded-lg bg-[#201C18] px-5 py-2.5 text-sm font-medium text-white transition hover:opacity-90 disabled:opacity-50"
            >
              {busy ? "Bokför..." : correctId ? "Bokför rättelsen" : "Bokför"}
            </button>

            {correctId && (
              <button
                type="button"
                disabled={busy}
                onClick={() => send(`/journals/${correctId}/correct`, { date, lines: null })}
                className="rounded-lg border border-[#EBE5DC] px-5 py-2.5 text-sm font-medium text-[#201C18] transition hover:bg-[#FAF8F4] disabled:opacity-50"
              >
                Bara ta ut den gamla
              </button>
            )}
          </div>
        </form>
      </main>
    </div>
  );
}

export default function NewJournalPage() {
  return (
    <Suspense>
      <JournalForm />
    </Suspense>
  );
}
