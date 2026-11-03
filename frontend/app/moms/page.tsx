"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { AlertTriangle } from "lucide-react";

import Header from "@/components/layout/Header";
import Sidebar from "@/components/layout/Sidebar";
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

const MONTHS = [
  "Januari", "Februari", "Mars", "April", "Maj", "Juni",
  "Juli", "Augusti", "September", "Oktober", "November", "December",
];

// Periodvärden: "Q1".."Q4", "M1".."M12" eller "Y"
function periodRange(year: number, period: string): [string, string] {
  const pad = (n: number) => String(n).padStart(2, "0");
  const lastDay = (month: number) => new Date(year, month, 0).getDate();

  let firstMonth = 1;
  let lastMonth = 12;

  if (period.startsWith("Q")) {
    const quarter = Number(period.slice(1));
    firstMonth = (quarter - 1) * 3 + 1;
    lastMonth = firstMonth + 2;
  } else if (period.startsWith("M")) {
    firstMonth = lastMonth = Number(period.slice(1));
  }

  return [
    `${year}-${pad(firstMonth)}-01`,
    `${year}-${pad(lastMonth)}-${pad(lastDay(lastMonth))}`,
  ];
}

function formatKr(value: number) {
  return `${value.toLocaleString("sv-SE", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })} kr`;
}

export default function VatPage() {
  const today = new Date();
  const currentYear = today.getFullYear();

  const [year, setYear] = useState(currentYear);
  const [period, setPeriod] = useState(`Q${Math.floor(today.getMonth() / 3) + 1}`);
  const [report, setReport] = useState<VatReport | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [start, end] = useMemo(() => periodRange(year, period), [year, period]);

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

  const selectClass =
    "rounded-2xl border border-[#EBE5DC] bg-white px-4 py-3 text-sm font-medium text-[#201C18] outline-none focus:border-[#201C18]";

  const net = report?.net_vat ?? 0;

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

          <div className="flex gap-3">
            <select
              value={year}
              onChange={(e) => setYear(Number(e.target.value))}
              className={selectClass}
            >
              {[currentYear, currentYear - 1, currentYear - 2].map((y) => (
                <option key={y} value={y}>
                  {y}
                </option>
              ))}
            </select>

            <select
              value={period}
              onChange={(e) => setPeriod(e.target.value)}
              className={selectClass}
            >
              <optgroup label="Kvartal">
                {[1, 2, 3, 4].map((q) => (
                  <option key={q} value={`Q${q}`}>
                    Kvartal {q}
                  </option>
                ))}
              </optgroup>

              <optgroup label="Månad">
                {MONTHS.map((name, i) => (
                  <option key={name} value={`M${i + 1}`}>
                    {name}
                  </option>
                ))}
              </optgroup>

              <option value="Y">Helår</option>
            </select>
          </div>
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
                  {report.boxes.map((box) => (
                    <div key={box.box} className="flex justify-between gap-4 py-3">
                      <span className="text-[#6B665F]">
                        <span className="mr-2 font-medium text-[#201C18]">
                          {box.box}
                        </span>
                        {box.label}
                      </span>
                      <span className="font-medium text-[#201C18]">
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
