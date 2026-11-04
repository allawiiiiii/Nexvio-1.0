"use client";

import { FormEvent, ReactNode, Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { ArrowLeft, Printer } from "lucide-react";

import { apiFetch } from "@/lib/api";

type Figures = {
  income: Record<string, number>;
  balance: Record<string, number> & {
    equity: { restricted: number; retained: number; year_result: number; free: number; total: number };
  };
  asset_values: { cost: number; accumulated: number };
  solidity: number | null;
};

type Report = {
  year: number;
  company: { name: string | null; org_number: string | null; registered_office: string | null };
  details: {
    business: string | null;
    events: string | null;
    other_notes: string | null;
    employees: number | null;
    previous_employees: number | null;
    dividend: number;
  };
  current: Figures;
  previous: Figures;
  disposition: {
    retained: number;
    year_result: number;
    available: number;
    dividend: number;
    carried_forward: number;
  };
  principles: string;
  tax_basis: {
    result_before_tax: number;
    non_deductible: number;
    before_other_adjustments: number;
    booked_tax: number;
    result: number;
  };
  warnings: string[];
};

const inputClass =
  "w-full rounded-xl border border-[#EFE9DF] bg-white px-3 py-2 text-sm text-[#201C18] outline-none focus:border-[#201C18]";

function kr(value: number) {
  return Math.round(value).toLocaleString("sv-SE");
}

function Line({ label, current, previous, strong }: { label: string; current: number; previous: number; strong?: boolean }) {
  if (!strong && current === 0 && previous === 0) {
    return null;
  }

  return (
    <div className={`grid grid-cols-[1fr_6rem_6rem] gap-2 py-1 text-sm ${strong ? "border-t border-[#201C18] font-semibold" : ""}`}>
      <span>{label}</span>
      <span className="text-right whitespace-nowrap">{kr(current)}</span>
      <span className="text-right whitespace-nowrap text-[#6B665F]">{kr(previous)}</span>
    </div>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="mt-8 break-inside-avoid">
      <h2 className="mb-2 text-lg font-semibold">{title}</h2>
      {children}
    </section>
  );
}

function ReportView() {
  const year = Number(useSearchParams().get("year")) || new Date().getFullYear() - 1;

  const [report, setReport] = useState<Report | null>(null);
  const [form, setForm] = useState({
    business: "",
    events: "",
    other_notes: "",
    employees: "",
    previous_employees: "",
    dividend: "",
  });
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    async function load() {
      const res = await apiFetch(`/year-end/${year}/annual-report`);

      if (!res) {
        return;
      }

      if (!res.ok) {
        setError("Årsredovisningen kunde inte hämtas.");
        return;
      }

      const data: Report = await res.json();

      setReport(data);
      setForm({
        business: data.details.business ?? "",
        events: data.details.events ?? "",
        other_notes: data.details.other_notes ?? "",
        employees: data.details.employees?.toString() ?? "",
        previous_employees: data.details.previous_employees?.toString() ?? "",
        dividend: data.details.dividend ? data.details.dividend.toString() : "",
      });
    }

    load().catch(() => setError("Kunde inte nå servern."));
  }, [year]);

  function number(value: string) {
    const parsed = parseFloat(value.replace(/\s/g, "").replace(",", "."));
    return Number.isFinite(parsed) ? parsed : null;
  }

  async function save(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSaved(false);

    const res = await apiFetch(`/year-end/${year}/annual-report`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        business: form.business,
        events: form.events,
        other_notes: form.other_notes,
        employees: number(form.employees),
        previous_employees: number(form.previous_employees),
        dividend: number(form.dividend) ?? 0,
      }),
    });

    if (!res) {
      return;
    }

    if (!res.ok) {
      const data = await res.json().catch(() => null);
      setError(typeof data?.detail === "string" ? data.detail : "Uppgifterna kunde inte sparas.");
      return;
    }

    setReport(await res.json());
    setSaved(true);
  }

  if (!report) {
    return <p className="p-6 text-[#6B665F]">{error ?? "Laddar årsredovisning..."}</p>;
  }

  const { current: c, previous: p, company, disposition } = report;
  const i = c.income;
  const pi = p.income;
  const b = c.balance;
  const pb = p.balance;

  return (
    <div className="min-h-screen bg-[#F4F1EB] px-4 py-6 text-[#201C18] print:bg-white print:p-0">
      <div className="mx-auto max-w-[210mm] print:hidden">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <Link href="/year-end" className="inline-flex items-center gap-2 text-sm text-[#6B665F] hover:text-[#201C18]">
            <ArrowLeft size={18} />
            Tillbaka till bokslutet
          </Link>

          <button onClick={() => window.print()} className="inline-flex items-center gap-2 rounded-xl bg-[#3A281B] px-5 py-3 text-sm font-medium text-white hover:opacity-90">
            <Printer size={16} />
            Skriv ut / spara som PDF
          </button>
        </div>

        {report.warnings.length > 0 && (
          <div className="mb-4 rounded-2xl border border-amber-100 bg-amber-50 px-5 py-4 text-sm text-amber-800">
            <p className="font-medium">Innan årsredovisningen är klar:</p>
            <ul className="mt-1 list-disc pl-5">
              {report.warnings.map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          </div>
        )}

        <form onSubmit={save} className="mb-6 space-y-4 rounded-2xl border border-[#EFE9DF] bg-white p-6 shadow-sm">
          <h2 className="font-semibold">Uppgifter som inte finns i bokföringen</h2>

          <label className="block text-sm font-medium">
            Verksamheten
            <textarea rows={3} value={form.business} onChange={(e) => setForm({ ...form, business: e.target.value })} placeholder="Vad bolaget gör och var det har sitt säte." className={`${inputClass} mt-1 font-normal`} />
          </label>

          <label className="block text-sm font-medium">
            Väsentliga händelser under året
            <textarea rows={2} value={form.events} onChange={(e) => setForm({ ...form, events: e.target.value })} className={`${inputClass} mt-1 font-normal`} />
          </label>

          <div className="grid gap-4 md:grid-cols-3">
            <label className="block text-sm font-medium">
              Medelantal anställda
              <input inputMode="decimal" value={form.employees} onChange={(e) => setForm({ ...form, employees: e.target.value })} className={`${inputClass} mt-1 font-normal`} />
            </label>

            <label className="block text-sm font-medium">
              Föregående år
              <input inputMode="decimal" value={form.previous_employees} onChange={(e) => setForm({ ...form, previous_employees: e.target.value })} className={`${inputClass} mt-1 font-normal`} />
            </label>

            <label className="block text-sm font-medium">
              Föreslagen utdelning, kr
              <input inputMode="decimal" value={form.dividend} onChange={(e) => setForm({ ...form, dividend: e.target.value })} className={`${inputClass} mt-1 font-normal`} />
            </label>
          </div>

          <label className="block text-sm font-medium">
            Övriga noter, till exempel ställda säkerheter
            <textarea rows={2} value={form.other_notes} onChange={(e) => setForm({ ...form, other_notes: e.target.value })} className={`${inputClass} mt-1 font-normal`} />
          </label>

          {error && <p className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}

          <div className="flex items-center gap-3">
            <button className="rounded-lg bg-[#3A281B] px-5 py-2.5 text-sm font-medium text-white hover:opacity-90">Spara</button>
            {saved && <span className="text-sm text-green-700">Sparat</span>}
          </div>
        </form>

        <section className="mb-6 rounded-2xl border border-[#EFE9DF] bg-white p-6 shadow-sm">
          <h2 className="font-semibold">Underlag till inkomstdeklarationen</h2>

          <div className="mt-3 divide-y divide-[#F0ECE5] text-sm">
            <div className="flex justify-between gap-4 py-2"><span>Bokfört resultat före skatt</span><span>{kr(report.tax_basis.result_before_tax)} kr</span></div>
            <div className="flex justify-between gap-4 py-2"><span>Ej avdragsgilla kostnader, konto 6072 och 6992</span><span>{kr(report.tax_basis.non_deductible)} kr</span></div>
            <div className="flex justify-between gap-4 py-2 font-medium"><span>Före andra skattemässiga justeringar</span><span>{kr(report.tax_basis.before_other_adjustments)} kr</span></div>
            <div className="flex justify-between gap-4 py-2"><span>Bokförd skatt</span><span>{kr(report.tax_basis.booked_tax)} kr</span></div>
          </div>

          <p className="mt-3 text-sm text-[#6B665F]">
            Det här är inte en färdig deklaration. Skatteverkets e-tjänst för Inkomstdeklaration 2 håller på att
            avvecklas, så kontrollera hur den ska lämnas in hos Skatteverket. Periodiseringsfonder, underskott och
            andra justeringar ingår inte automatiskt.
          </p>
        </section>
      </div>

      <article className="mx-auto max-w-[210mm] bg-white p-5 shadow-sm sm:p-[18mm] print:p-0 print:shadow-none">
        {report.warnings.length > 0 && (
          <p className="mb-6 rounded-lg bg-amber-50 px-4 py-2 text-center font-medium text-amber-800">
            UTKAST, inte en färdig årsredovisning
          </p>
        )}

        <h1 className="text-3xl font-semibold">Årsredovisning {report.year}</h1>
        <p className="mt-2">{company.name}</p>
        <p className="text-sm text-[#6B665F]">Org.nr {company.org_number ?? "saknas"}</p>
        <p className="mt-4 text-sm text-[#6B665F]">
          Räkenskapsår {report.year}-01-01 till {report.year}-12-31. Belopp i kronor.
        </p>

        <Section title="Förvaltningsberättelse">
          <h3 className="font-medium">Verksamheten</h3>
          <p className="mt-1 whitespace-pre-wrap text-sm">
            {report.details.business || "Saknas."}
            {company.registered_office ? ` Bolaget har sitt säte i ${company.registered_office}.` : ""}
          </p>

          {report.details.events && (
            <>
              <h3 className="mt-3 font-medium">Väsentliga händelser</h3>
              <p className="mt-1 whitespace-pre-wrap text-sm">{report.details.events}</p>
            </>
          )}

          <h3 className="mt-3 font-medium">Flerårsöversikt</h3>
          <div className="mt-1 grid grid-cols-[1fr_6rem_6rem] gap-2 text-sm font-medium"><span /><span className="text-right">{report.year}</span><span className="text-right">{report.year - 1}</span></div>
          <Line label="Nettoomsättning" current={i.net_sales} previous={pi.net_sales} />
          <Line label="Resultat efter finansiella poster" current={i.result_after_financial} previous={pi.result_after_financial} />
          <div className="grid grid-cols-[1fr_6rem_6rem] gap-2 py-1 text-sm">
            <span>Soliditet, %</span>
            <span className="text-right">{c.solidity?.toLocaleString("sv-SE") ?? "–"}</span>
            <span className="text-right text-[#6B665F]">{p.solidity?.toLocaleString("sv-SE") ?? "–"}</span>
          </div>

          <h3 className="mt-3 font-medium">Resultatdisposition</h3>
          <div className="mt-1 text-sm">
            <div className="flex justify-between py-1"><span>Balanserat resultat</span><span>{kr(disposition.retained)}</span></div>
            <div className="flex justify-between py-1"><span>Årets resultat</span><span>{kr(disposition.year_result)}</span></div>
            <div className="flex justify-between border-t py-1 font-medium"><span>Att disponera</span><span>{kr(disposition.available)}</span></div>
            <div className="flex justify-between py-1"><span>Utdelning till aktieägare</span><span>{kr(disposition.dividend)}</span></div>
            <div className="flex justify-between py-1"><span>Balanseras i ny räkning</span><span>{kr(disposition.carried_forward)}</span></div>
          </div>
        </Section>

        <Section title="Resultaträkning">
          <div className="grid grid-cols-[1fr_6rem_6rem] gap-2 text-sm font-medium"><span /><span className="text-right">{report.year}</span><span className="text-right">{report.year - 1}</span></div>
          <Line label="Nettoomsättning" current={i.net_sales} previous={pi.net_sales} />
          <Line label="Övriga rörelseintäkter" current={i.other_income} previous={pi.other_income} />
          <Line label="Råvaror och förnödenheter, handelsvaror" current={i.goods} previous={pi.goods} />
          <Line label="Övriga externa kostnader" current={i.external} previous={pi.external} />
          <Line label="Personalkostnader" current={i.personnel} previous={pi.personnel} />
          <Line label="Av- och nedskrivningar" current={i.depreciation} previous={pi.depreciation} />
          <Line label="Övriga rörelsekostnader" current={i.other_costs} previous={pi.other_costs} />
          <Line label="Rörelseresultat" current={i.operating_result} previous={pi.operating_result} strong />
          <Line label="Finansiella poster" current={i.financial} previous={pi.financial} />
          <Line label="Resultat efter finansiella poster" current={i.result_after_financial} previous={pi.result_after_financial} strong />
          <Line label="Bokslutsdispositioner" current={i.appropriations} previous={pi.appropriations} />
          <Line label="Resultat före skatt" current={i.result_before_tax} previous={pi.result_before_tax} strong />
          <Line label="Skatt på årets resultat" current={i.tax} previous={pi.tax} />
          <Line label="Årets resultat" current={i.result} previous={pi.result} strong />
        </Section>

        <Section title="Balansräkning">
          <div className="grid grid-cols-[1fr_6rem_6rem] gap-2 text-sm font-medium"><span>Tillgångar</span><span className="text-right">{report.year}-12-31</span><span className="text-right">{report.year - 1}-12-31</span></div>
          <Line label="Immateriella anläggningstillgångar" current={b.intangible} previous={pb.intangible} />
          <Line label="Materiella anläggningstillgångar" current={b.tangible} previous={pb.tangible} />
          <Line label="Finansiella anläggningstillgångar" current={b.financial_assets} previous={pb.financial_assets} />
          <Line label="Varulager" current={b.inventory} previous={pb.inventory} />
          <Line label="Kortfristiga fordringar" current={b.receivables} previous={pb.receivables} />
          <Line label="Kortfristiga placeringar" current={b.short_investments} previous={pb.short_investments} />
          <Line label="Kassa och bank" current={b.cash} previous={pb.cash} />
          <Line label="Summa tillgångar" current={b.total_assets} previous={pb.total_assets} strong />

          <p className="mt-4 text-sm font-medium">Eget kapital och skulder</p>
          <Line label="Bundet eget kapital" current={b.equity.restricted} previous={pb.equity.restricted} />
          <Line label="Balanserat resultat" current={b.equity.retained} previous={pb.equity.retained} />
          <Line label="Årets resultat" current={b.equity.year_result} previous={pb.equity.year_result} />
          <Line label="Summa eget kapital" current={b.equity.total} previous={pb.equity.total} strong />
          <Line label="Obeskattade reserver" current={b.untaxed} previous={pb.untaxed} />
          <Line label="Avsättningar" current={b.provisions} previous={pb.provisions} />
          <Line label="Långfristiga skulder" current={b.long_term} previous={pb.long_term} />
          <Line label="Kortfristiga skulder" current={b.short_term} previous={pb.short_term} />
          <Line label="Summa eget kapital och skulder" current={b.total_equity_and_liabilities} previous={pb.total_equity_and_liabilities} strong />
        </Section>

        <Section title="Noter">
          <h3 className="font-medium">Not 1 Redovisningsprinciper</h3>
          <p className="mt-1 text-sm">{report.principles}</p>

          <h3 className="mt-3 font-medium">Not 2 Medelantal anställda</h3>
          <div className="mt-1 grid grid-cols-[1fr_6rem_6rem] gap-2 text-sm">
            <span>Medelantal anställda</span>
            <span className="text-right">{report.details.employees ?? "–"}</span>
            <span className="text-right text-[#6B665F]">{report.details.previous_employees ?? "–"}</span>
          </div>

          {(c.asset_values.cost > 0 || p.asset_values.cost > 0) && (
            <>
              <h3 className="mt-3 font-medium">Not 3 Inventarier, verktyg och installationer</h3>
              <Line label="Anskaffningsvärde vid årets slut" current={c.asset_values.cost} previous={p.asset_values.cost} />
              <Line label="Ackumulerade avskrivningar" current={-c.asset_values.accumulated} previous={-p.asset_values.accumulated} />
              <Line label="Redovisat värde" current={c.asset_values.cost - c.asset_values.accumulated} previous={p.asset_values.cost - p.asset_values.accumulated} strong />
            </>
          )}

          {report.details.other_notes && (
            <>
              <h3 className="mt-3 font-medium">Övriga noter</h3>
              <p className="mt-1 whitespace-pre-wrap text-sm">{report.details.other_notes}</p>
            </>
          )}
        </Section>

        <Section title="Underskrift">
          <p className="text-sm">Ort och datum: ______________________</p>
          <p className="mt-10 text-sm">______________________________</p>
          <p className="text-sm">Styrelseledamot</p>
        </Section>
      </article>
    </div>
  );
}

export default function AnnualReportPage() {
  return (
    <Suspense>
      <ReportView />
    </Suspense>
  );
}
