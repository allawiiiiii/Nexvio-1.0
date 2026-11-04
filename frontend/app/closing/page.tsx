"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { AlertTriangle, CheckCircle2, XCircle } from "lucide-react";

import Header from "@/components/layout/Header";
import Sidebar from "@/components/layout/Sidebar";
import PeriodSelect, { periodRange } from "@/components/ui/PeriodSelect";
import { apiFetch } from "@/lib/api";

type Check = {
  key: string;
  status: "ok" | "warn" | "fail";
  title: string;
  detail: string | null;
  link: string | null;
};

type PeriodCheck = {
  checks: Check[];
  problems: number;
  warnings: number;
  net_vat: number;
  locked: boolean;
};

type Deadline = {
  date: string;
  title: string;
  detail: string;
  days_left: number;
};

const ICONS = {
  ok: <CheckCircle2 size={20} className="shrink-0 text-green-600" />,
  warn: <AlertTriangle size={20} className="shrink-0 text-amber-600" />,
  fail: <XCircle size={20} className="shrink-0 text-red-600" />,
};

function formatKr(value: number) {
  return `${value.toLocaleString("sv-SE", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })} kr`;
}

export default function ClosingPage() {
  const today = new Date();

  const [year, setYear] = useState(today.getFullYear());
  const [period, setPeriod] = useState(`Q${Math.floor(today.getMonth() / 3) + 1}`);
  const [result, setResult] = useState<PeriodCheck | null>(null);
  const [calendar, setCalendar] = useState<Deadline[]>([]);
  const [error, setError] = useState<string | null>(null);

  const [start, end] = useMemo(() => periodRange(year, period), [year, period]);

  useEffect(() => {
    async function load() {
      setError(null);

      try {
        const res = await apiFetch(`/closing/check?start=${start}&end=${end}`);

        if (!res) {
          return;
        }

        if (!res.ok) {
          setError("Kontrollen kunde inte köras.");
          return;
        }

        setResult(await res.json());
      } catch {
        setError("Kunde inte nå servern.");
      }
    }

    load();
  }, [start, end]);

  useEffect(() => {
    apiFetch("/closing/calendar")
      .then((res) => (res?.ok ? res.json() : []))
      .then(setCalendar)
      .catch((err) => console.error("Calendar fetch failed:", err));
  }, []);

  const important = calendar.filter((row) => row.title !== "Preliminärskatt").slice(0, 5);
  const nextPreliminary = calendar.find((row) => row.title === "Preliminärskatt");

  return (
    <div className="flex min-h-screen flex-col bg-[#FAF8F4] lg:flex-row">
      <Sidebar />

      <main className="min-w-0 flex-1 px-4 py-6 lg:p-10">
        <Header />

        <div className="mb-8 flex flex-wrap items-start justify-between gap-6">
          <div>
            <h1
              className="text-4xl text-[#201C18] lg:text-5xl"
              style={{ fontFamily: "var(--font-serif)" }}
            >
              Kontroll
            </h1>

            <p className="mt-2 max-w-2xl text-[#6B665F]">
              Kontrollera perioden innan du lämnar momsen eller gör bokslut.
            </p>
          </div>

          <PeriodSelect year={year} period={period} onYearChange={setYear} onPeriodChange={setPeriod} />
        </div>

        {error && (
          <p className="mb-6 rounded-2xl border border-red-100 bg-red-50 px-5 py-4 text-sm text-red-700">
            {error}
          </p>
        )}

        <div className="grid grid-cols-1 gap-6 xl:grid-cols-[2fr_1fr]">
          {result && (
            <section className="min-w-0 rounded-3xl border border-[#EBE5DC] bg-white p-6 shadow-sm">
              <h2 className="text-xl font-semibold text-[#201C18]">
                {result.problems > 0
                  ? `${result.problems} ${result.problems === 1 ? "sak behöver" : "saker behöver"} åtgärdas`
                  : result.warnings > 0
                    ? `${result.warnings} ${result.warnings === 1 ? "sak" : "saker"} att kontrollera`
                    : "Allt ser bra ut"}
              </h2>

              <p className="mt-1 text-sm text-[#6B665F]">
                Moms {result.net_vat < 0 ? "att få tillbaka" : "att betala"}:{" "}
                {formatKr(Math.abs(result.net_vat))}
                {result.locked ? ". Perioden är låst." : "."}
              </p>

              <ul className="mt-5 divide-y divide-[#F0ECE5]">
                {result.checks.map((row) => (
                  <li key={row.key} className="flex gap-3 py-3">
                    {ICONS[row.status]}

                    <div className="min-w-0">
                      <p className="font-medium text-[#201C18]">{row.title}</p>

                      {row.detail && <p className="mt-1 text-sm text-[#6B665F]">{row.detail}</p>}

                      {row.link && row.status !== "ok" && (
                        <Link
                          href={row.link}
                          className="mt-1 inline-block text-sm font-medium text-[#201C18] underline underline-offset-4"
                        >
                          Åtgärda
                        </Link>
                      )}
                    </div>
                  </li>
                ))}
              </ul>

              {!result.locked && result.problems === 0 && (
                <Link
                  href="/moms"
                  className="mt-4 inline-flex rounded-xl bg-[#201C18] px-5 py-3 text-sm font-medium text-white hover:opacity-90"
                >
                  Gå till momsen
                </Link>
              )}
            </section>
          )}

          <section className="min-w-0 rounded-3xl border border-[#EBE5DC] bg-white p-6 shadow-sm">
            <h2 className="text-xl font-semibold text-[#201C18]">Viktiga datum</h2>

            <ul className="mt-4 divide-y divide-[#F0ECE5]">
              {important.map((row) => (
                <li key={`${row.date}-${row.title}`} className="py-3">
                  <p className="text-sm font-medium text-[#201C18]">{row.title}</p>
                  <p className="mt-1 text-sm text-[#6B665F]">
                    Senast {row.date}
                    {row.days_left <= 14 ? `, om ${row.days_left} dagar` : ""}
                  </p>
                  <p className="mt-1 text-sm text-[#6B665F]">{row.detail}</p>
                </li>
              ))}
            </ul>

            {nextPreliminary && (
              <p className="mt-3 text-sm text-[#6B665F]">
                Nästa preliminärskatt: {nextPreliminary.date}, om bolaget har debiterad preliminärskatt.
              </p>
            )}

            <p className="mt-4 text-xs text-[#6B665F]">
              Gäller kalenderår och kvartalsmoms enligt huvudreglerna. Helgdagar räknas inte in, så
              kontrollera alltid datumen hos Skatteverket och Bolagsverket.
            </p>
          </section>
        </div>
      </main>
    </div>
  );
}
