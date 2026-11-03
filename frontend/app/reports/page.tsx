"use client";

import { Fragment, useEffect, useMemo, useState } from "react";
import { Printer } from "lucide-react";

import Header from "@/components/layout/Header";
import Sidebar from "@/components/layout/Sidebar";
import PeriodSelect, { periodRange } from "@/components/ui/PeriodSelect";
import { apiFetch } from "@/lib/api";

type Group = {
  key: string;
  label: string;
  rows: { account: string; name: string; amount: number }[];
  total: number;
};

type IncomeStatement = {
  groups: Group[];
  operating_result: number;
  result_after_financial: number;
  result_before_tax: number;
  result: number;
  drafts_in_period: number;
};

type BalanceSheet = {
  as_of: string;
  assets: Group[];
  total_assets: number;
  equity_and_liabilities: Group[];
  year_result: number;
  earlier_result: number;
  total_equity_and_liabilities: number;
  difference: number;
  drafts_in_period: number;
};

type Tab = "income" | "balance";

function formatKr(value: number) {
  return `${value.toLocaleString("sv-SE", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })} kr`;
}

function Total({ label, amount, strong }: { label: string; amount: number; strong?: boolean }) {
  return (
    <div
      className={`flex justify-between gap-4 border-t border-[#EBE5DC] py-3 font-semibold text-[#201C18] ${
        strong ? "border-t-2 border-[#201C18] text-lg" : ""
      }`}
    >
      <span>{label}</span>
      <span className="whitespace-nowrap">{formatKr(amount)}</span>
    </div>
  );
}

function GroupRows({ groups }: { groups: Group[] }) {
  return (
    <>
      {groups
        .filter((group) => group.rows.length > 0)
        .map((group) => (
          <Fragment key={group.key}>
            <p className="mt-5 font-medium text-[#201C18]">{group.label}</p>

            {group.rows.map((row) => (
              <div key={row.account} className="flex justify-between gap-4 py-1.5 text-sm text-[#6B665F]">
                <span className="min-w-0">
                  {row.account} {row.name}
                </span>
                <span className="whitespace-nowrap">{formatKr(row.amount)}</span>
              </div>
            ))}

            <div className="flex justify-between gap-4 border-t border-[#F4F1EB] py-2 text-sm font-medium text-[#201C18]">
              <span>Summa {group.label.toLowerCase()}</span>
              <span className="whitespace-nowrap">{formatKr(group.total)}</span>
            </div>
          </Fragment>
        ))}
    </>
  );
}

export default function ReportsPage() {
  const today = new Date();

  const [tab, setTab] = useState<Tab>("income");
  const [year, setYear] = useState(today.getFullYear());
  const [period, setPeriod] = useState("Y");
  const [income, setIncome] = useState<IncomeStatement | null>(null);
  const [balance, setBalance] = useState<BalanceSheet | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [start, end] = useMemo(() => periodRange(year, period), [year, period]);

  useEffect(() => {
    async function load() {
      setError(null);

      try {
        const [incomeRes, balanceRes] = await Promise.all([
          apiFetch(`/reports/income-statement?start=${start}&end=${end}`),
          apiFetch(`/reports/balance-sheet?as_of=${end}`),
        ]);

        if (!incomeRes || !balanceRes) {
          return;
        }

        if (!incomeRes.ok || !balanceRes.ok) {
          setError("Rapporterna kunde inte hämtas.");
          return;
        }

        setIncome(await incomeRes.json());
        setBalance(await balanceRes.json());
      } catch (err) {
        console.error("Report fetch failed:", err);
        setError("Kunde inte nå servern.");
      }
    }

    load();
  }, [start, end]);

  const drafts = (tab === "income" ? income?.drafts_in_period : balance?.drafts_in_period) ?? 0;

  return (
    <div className="flex min-h-screen flex-col bg-[#FAF8F4] lg:flex-row print:bg-white">
      <div className="contents print:hidden">
        <Sidebar />
      </div>

      <main className="min-w-0 flex-1 px-4 py-6 lg:p-10">
        <div className="print:hidden">
          <Header />
        </div>

        <div className="mb-8 flex flex-wrap items-start justify-between gap-6">
          <div>
            <h1
              className="text-4xl text-[#201C18] lg:text-5xl"
              style={{ fontFamily: "var(--font-serif)" }}
            >
              {tab === "income" ? "Resultaträkning" : "Balansräkning"}
            </h1>

            <p className="mt-2 text-[#6B665F]">
              {tab === "income" ? `${start} – ${end}` : `Per ${end}`}, baserat på bokförda verifikationer.
            </p>
          </div>

          <div className="print:hidden">
            <PeriodSelect
              year={year}
              period={period}
              onYearChange={setYear}
              onPeriodChange={setPeriod}
            />
          </div>
        </div>

        <div className="mb-6 flex flex-wrap items-center justify-between gap-3 print:hidden">
          <div className="flex gap-1 rounded-2xl bg-white p-1 shadow-sm">
            {(
              [
                ["income", "Resultat"],
                ["balance", "Balans"],
              ] as const
            ).map(([value, label]) => (
              <button
                key={value}
                onClick={() => setTab(value)}
                className={`rounded-xl px-4 py-2 text-sm font-medium transition ${
                  tab === value ? "bg-[#201C18] text-white" : "text-[#6B665F] hover:text-[#201C18]"
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          <button
            onClick={() => window.print()}
            className="inline-flex items-center gap-2 rounded-2xl border border-[#EBE5DC] bg-white px-4 py-2 text-sm font-medium text-[#201C18]"
          >
            <Printer size={16} />
            Skriv ut
          </button>
        </div>

        {error && (
          <p className="mb-6 rounded-2xl border border-red-100 bg-red-50 px-5 py-4 text-sm text-red-700">
            {error}
          </p>
        )}

        {drafts > 0 && (
          <p className="mb-6 max-w-3xl rounded-2xl border border-amber-100 bg-amber-50 px-5 py-4 text-sm text-amber-800 print:hidden">
            {drafts} bokföringsförslag är inte bokförda och ingår inte i siffrorna.
          </p>
        )}

        {tab === "income" && income && (
          <section className="max-w-3xl rounded-3xl border border-[#EBE5DC] bg-white p-6 shadow-sm print:border-0 print:p-0 print:shadow-none">
            <GroupRows groups={income.groups.slice(0, 7)} />
            <Total label="Rörelseresultat" amount={income.operating_result} />
            <GroupRows groups={income.groups.slice(7, 8)} />
            <Total label="Resultat efter finansiella poster" amount={income.result_after_financial} />
            <GroupRows groups={income.groups.slice(8)} />
            <Total label="Periodens resultat" amount={income.result} strong />
          </section>
        )}

        {tab === "balance" && balance && (
          <section className="max-w-3xl rounded-3xl border border-[#EBE5DC] bg-white p-6 shadow-sm print:border-0 print:p-0 print:shadow-none">
            <h2 className="text-xl font-semibold text-[#201C18]">Tillgångar</h2>
            <GroupRows groups={balance.assets} />
            <Total label="Summa tillgångar" amount={balance.total_assets} strong />

            <h2 className="mt-8 text-xl font-semibold text-[#201C18]">Eget kapital och skulder</h2>
            <GroupRows groups={balance.equity_and_liabilities} />

            <div className="mt-5 flex justify-between gap-4 py-1.5 text-sm font-medium text-[#201C18]">
              <span>Årets resultat</span>
              <span className="whitespace-nowrap">{formatKr(balance.year_result)}</span>
            </div>

            {Math.abs(balance.earlier_result) >= 0.005 && (
              <div className="flex justify-between gap-4 py-1.5 text-sm font-medium text-[#201C18]">
                <span>Tidigare års resultat, ej omfört</span>
                <span className="whitespace-nowrap">{formatKr(balance.earlier_result)}</span>
              </div>
            )}

            <Total
              label="Summa eget kapital och skulder"
              amount={balance.total_equity_and_liabilities}
              strong
            />

            {Math.abs(balance.difference) >= 0.01 && (
              <p className="mt-4 rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700">
                Balansräkningen går inte ihop: differens {formatKr(balance.difference)}. Kontrollera de
                ingående balanserna.
              </p>
            )}
          </section>
        )}
      </main>
    </div>
  );
}
