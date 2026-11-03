"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { AlertTriangle } from "lucide-react";

import Header from "@/components/layout/Header";
import Sidebar from "@/components/layout/Sidebar";
import PeriodSelect, { periodRange } from "@/components/ui/PeriodSelect";
import { apiFetch } from "@/lib/api";
import { documentHref } from "@/lib/documents";

type VatReport = {
  start: string;
  end: string;
  boxes: { box: string; label: string; amount: number }[];
  net_vat: number;
  entries: {
    journal_id: number;
    invoice_id: number | null;
    verification_number: number | null;
    date: string;
    supplier: string;
    doc_type: string | null;
    vat: number;
  }[];
  drafts_in_period: number;
  undated_entries: number;
};

// Övriga rutor visas bara när de har ett belopp
const ALWAYS_SHOWN = ["05", "10", "11", "12", "48"];

function formatKr(value: number) {
  return `${value.toLocaleString("sv-SE", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })} kr`;
}

export default function VatPage() {
  const today = new Date();

  const [year, setYear] = useState(today.getFullYear());
  const [period, setPeriod] = useState(`Q${Math.floor(today.getMonth() / 3) + 1}`);
  const [report, setReport] = useState<VatReport | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [lockedThrough, setLockedThrough] = useState<string | null>(null);

  const [start, end] = useMemo(() => periodRange(year, period), [year, period]);

  useEffect(() => {
    apiFetch("/company/lock")
      .then((res) => (res?.ok ? res.json() : null))
      .then((data) => setLockedThrough(data?.locked_through ?? null))
      .catch((err) => console.error("Lock fetch failed:", err));
  }, []);

  useEffect(() => {
    async function loadReport() {
      setError(null);

      try {
        const res = await apiFetch(`/vat/report?start=${start}&end=${end}`);

        if (!res) {
          return;
        }

        if (!res.ok) {
          const data = await res.json().catch(() => null);
          setError(data?.detail ?? "Kunde inte hämta momsrapporten.");
          return;
        }

        setReport(await res.json());
      } catch (err) {
        console.error("VAT report fetch failed:", err);
        setError("Kunde inte nå servern.");
      }
    }

    loadReport();
  }, [start, end]);


  const net = report?.net_vat ?? 0;

  async function lockPeriod() {
    const waiting = report?.drafts_in_period ?? 0;
    const question =
      (waiting > 0 ? `${waiting} förslag i perioden är inte bokförda. ` : "") +
      `Lås bokföringen till och med ${end}? Lås bara perioden när momsen är inlämnad.`;

    if (!confirm(question)) {
      return;
    }

    const res = await apiFetch("/company/lock", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ through: end }),
    });

    if (res?.ok) {
      const data = await res.json();
      setLockedThrough(data.locked_through);
    }
  }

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
              Moms
            </h1>

            <p className="mt-2 text-[#6B665F]">
              Underlag för momsdeklarationen, baserat på bokförda verifikationer.
            </p>
          </div>

          <PeriodSelect
            year={year}
            period={period}
            onYearChange={setYear}
            onPeriodChange={setPeriod}
          />
        </div>

        {error && (
          <p className="mb-6 rounded-2xl border border-red-100 bg-red-50 px-5 py-4 text-sm text-red-700">
            {error}
          </p>
        )}

        {report && (report.drafts_in_period > 0 || report.undated_entries > 0) && (
          <div className="mb-6 flex gap-3 rounded-2xl border border-amber-100 bg-amber-50 px-5 py-4 text-sm text-amber-800">
            <AlertTriangle size={18} className="mt-0.5 shrink-0" />

            <div>
              {report.drafts_in_period > 0 && (
                <p>
                  {report.drafts_in_period} förslag i perioden är inte bokförda och
                  räknas inte med.{" "}
                  <Link href="/journals" className="font-medium underline">
                    Granska under Bokföring
                  </Link>
                </p>
              )}

              {report.undated_entries > 0 && (
                <p>
                  {report.undated_entries} verifikationer saknar fakturadatum och
                  hamnar inte i någon period.
                </p>
              )}
            </div>
          </div>
        )}

        {report && (
          <div className="grid gap-6 xl:grid-cols-[1fr_2fr]">
            <div className="space-y-6">
              <div className="rounded-3xl border border-[#EBE5DC] bg-white p-6 shadow-sm">
                <p className="text-xs uppercase tracking-wider text-[#6B665F]">
                  Ruta 49 · {report.start} – {report.end}
                </p>

                <p
                  className="mt-3 text-4xl text-[#201C18]"
                  style={{ fontFamily: "var(--font-serif)" }}
                >
                  {formatKr(Math.abs(net))}
                </p>

                <p
                  className={`mt-2 text-sm font-medium ${
                    net > 0 ? "text-amber-700" : net < 0 ? "text-green-700" : "text-[#6B665F]"
                  }`}
                >
                  {net > 0
                    ? "Moms att betala till Skatteverket"
                    : net < 0
                      ? "Moms att få tillbaka från Skatteverket"
                      : "Ingen moms att redovisa"}
                </p>
              </div>

              <div className="rounded-3xl border border-[#EBE5DC] bg-white p-6 shadow-sm">
                <h2
                  className="mb-4 text-2xl text-[#201C18]"
                  style={{ fontFamily: "var(--font-serif)" }}
                >
                  Momsdeklaration
                </h2>

                <div className="divide-y divide-[#F0ECE5] text-sm">
                  {report.boxes
                    .filter((box) => ALWAYS_SHOWN.includes(box.box) || box.amount !== 0)
                    .map((box) => (
                    <div key={box.box} className="flex justify-between gap-4 py-3">
                      <span className="text-[#6B665F]">
                        <span className="mr-2 font-medium text-[#201C18]">
                          {box.box}
                        </span>
                        {box.label}
                      </span>
                      <span className="whitespace-nowrap font-medium text-[#201C18]">
                        {formatKr(box.amount)}
                      </span>
                    </div>
                  ))}

                  <div className="flex justify-between gap-4 pt-3">
                    <span className="text-[#6B665F]">
                      <span className="mr-2 font-medium text-[#201C18]">49</span>
                      Moms att betala eller få tillbaka
                    </span>
                    <span className="font-semibold text-[#201C18]">{formatKr(net)}</span>
                  </div>

                  {lockedThrough && lockedThrough >= end ? (
                    <p className="pt-4 text-sm font-medium text-[#6B665F]">
                      Perioden är låst. Inget kan bokföras till och med {lockedThrough}.
                    </p>
                  ) : (
                    <div className="pt-4">
                      <button
                        onClick={lockPeriod}
                        className="rounded-xl border border-[#EBE5DC] px-4 py-2 text-sm font-medium text-[#201C18] hover:bg-[#FAF8F4]"
                      >
                        Lås perioden efter inlämning
                      </button>
                    </div>
                  )}
                </div>
              </div>
            </div>

            <div className="overflow-x-auto rounded-3xl border border-[#EBE5DC] bg-white shadow-sm">
              <div className="border-b border-[#EBE5DC] px-6 py-5">
                <h2
                  className="text-2xl text-[#201C18]"
                  style={{ fontFamily: "var(--font-serif)" }}
                >
                  Verifikationer med moms
                </h2>
              </div>

              <table className="stack-table w-full">
                <thead>
                  <tr className="border-b border-[#EBE5DC] text-left text-sm text-[#6B665F]">
                    <th className="px-6 py-4 font-medium">Ver.nr</th>
                    <th className="px-6 py-4 font-medium">Datum</th>
                    <th className="px-6 py-4 font-medium">Motpart</th>
                    <th className="px-6 py-4 text-right font-medium">Moms</th>
                  </tr>
                </thead>

                <tbody>
                  {report.entries.length === 0 ? (
                    <tr>
                      <td colSpan={4} className="px-6 py-10 text-center text-[#6B665F]">
                        Inga bokförda verifikationer med moms i perioden.
                      </td>
                    </tr>
                  ) : (
                    report.entries.map((entry) => (
                      <tr key={entry.journal_id} className="border-b border-[#F4F1EB]">
                        <td className="px-6 py-4 font-medium text-[#201C18]">
                          {entry.verification_number ?? "–"}
                        </td>
                        <td className="px-6 py-4 text-[#6B665F]">{entry.date}</td>
                        <td className="stack-main px-6 py-4">
                          {entry.invoice_id !== null ? (
                            <Link
                              href={documentHref(entry.doc_type ?? undefined, entry.invoice_id)}
                              className="font-medium text-[#201C18] underline-offset-4 hover:underline"
                            >
                              {entry.supplier}
                            </Link>
                          ) : (
                            <span className="text-[#201C18]">{entry.supplier}</span>
                          )}
                        </td>
                        <td className="px-6 py-4 text-right font-medium text-[#201C18]">
                          {formatKr(entry.vat)}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
