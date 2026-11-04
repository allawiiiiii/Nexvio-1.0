"use client";

import { FormEvent, ReactNode, useEffect, useState } from "react";
import Link from "next/link";
import { CheckCircle2, Circle, Plus, Trash2 } from "lucide-react";

import Header from "@/components/layout/Header";
import Sidebar from "@/components/layout/Sidebar";
import { apiFetch } from "@/lib/api";

type Asset = {
  id: number;
  name: string;
  acquired_on: string;
  cost: number;
  useful_years: number;
  depreciation: number;
};

type Status = {
  year: number;
  done: string[];
  check: { problems: number; warnings: number };
  stock: number;
  assets: Asset[];
  tax: {
    result_before_tax: number;
    non_deductible: number;
    taxable: number;
    rounded: number;
    tax: number;
  };
  result: number;
  difference: number;
};

type Accrual = {
  kind: "prepaid" | "accrued";
  description: string;
  account: string;
  amount: string;
};

const EMPTY_ACCRUAL: Accrual = { kind: "prepaid", description: "", account: "", amount: "" };

const inputClass =
  "w-full rounded-xl border border-[#EFE9DF] bg-white px-3 py-2 text-sm text-[#201C18] outline-none focus:border-[#201C18]";

const primaryClass =
  "rounded-lg bg-[#3A281B] px-5 py-2.5 text-sm font-medium text-white hover:opacity-90 disabled:opacity-50";

function formatKr(value: number) {
  return `${value.toLocaleString("sv-SE", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })} kr`;
}

function parseAmount(value: string) {
  const parsed = parseFloat(value.replace(/\s/g, "").replace(",", "."));
  return Number.isFinite(parsed) ? parsed : 0;
}

function today() {
  const now = new Date();
  now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
  return now.toISOString().slice(0, 10);
}

function Row({ label, value, strong }: { label: string; value: string; strong?: boolean }) {
  return (
    <div className={`flex justify-between gap-4 py-1 text-sm ${strong ? "font-semibold text-[#201C18]" : "text-[#6B665F]"}`}>
      <span>{label}</span>
      <span className="whitespace-nowrap">{value}</span>
    </div>
  );
}

function Step({
  number,
  title,
  done,
  onUndo,
  children,
}: {
  number: number;
  title: string;
  done: boolean;
  onUndo?: () => void;
  children: ReactNode;
}) {
  return (
    <section className="rounded-2xl border border-[#EFE9DF] bg-white p-6 shadow-sm">
      <div className="mb-3 flex items-center justify-between gap-4">
        <h2 className="flex items-center gap-2 font-semibold text-[#201C18]">
          {done ? <CheckCircle2 size={20} className="text-green-600" /> : <Circle size={20} className="text-[#CFC8BC]" />}
          {number}. {title}
        </h2>

        {done && onUndo && (
          <button onClick={onUndo} className="text-sm font-medium text-[#6B665F] underline underline-offset-4">
            Ångra
          </button>
        )}
      </div>

      {children}
    </section>
  );
}

export default function YearEndPage() {
  const currentYear = new Date().getFullYear();

  const [year, setYear] = useState(currentYear);
  const [status, setStatus] = useState<Status | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [stockValue, setStockValue] = useState("");
  const [accruals, setAccruals] = useState<Accrual[]>([{ ...EMPTY_ACCRUAL }]);
  const [adjustment, setAdjustment] = useState("");
  const [assetName, setAssetName] = useState("");
  const [assetDate, setAssetDate] = useState("");
  const [assetCost, setAssetCost] = useState("");

  const [reloads, setReloads] = useState(0);

  useEffect(() => {
    async function load() {
      const res = await apiFetch(`/year-end/${year}`);

      if (res?.ok) {
        setStatus(await res.json());
      } else if (res) {
        setError("Bokslutet kunde inte hämtas.");
      }
    }

    load().catch(() => setError("Kunde inte nå servern."));
  }, [year, reloads]);

  async function post(path: string, body: object = {}) {
    setBusy(true);
    setError(null);

    try {
      const res = await apiFetch(path, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });

      if (!res) {
        return false;
      }

      if (!res.ok) {
        const data = await res.json().catch(() => null);
        setError(typeof data?.detail === "string" ? data.detail : "Det gick inte att bokföra.");
        return false;
      }

      setReloads((current) => current + 1);
      return true;
    } catch {
      setError("Kunde inte nå servern.");
      return false;
    } finally {
      setBusy(false);
    }
  }

  function undo(step: string) {
    if (confirm("Ångra steget? En rättelse bokförs, och den gamla verifikationen ligger kvar.")) {
      post(`/year-end/${year}/undo/${step}`, { date: today() });
    }
  }

  async function addAsset(e: FormEvent) {
    e.preventDefault();

    const saved = await post("/year-end/assets", {
      name: assetName,
      acquired_on: assetDate,
      cost: parseAmount(assetCost),
      useful_years: 5,
    });

    if (saved) {
      setAssetName("");
      setAssetDate("");
      setAssetCost("");
    }
  }

  async function removeAsset(id: number) {
    if (!confirm("Ta bort tillgången ur registret?")) {
      return;
    }

    const res = await apiFetch(`/year-end/assets/${id}`, { method: "DELETE" });

    if (res?.ok) {
      setReloads((current) => current + 1);
    }
  }

  function updateAccrual(index: number, change: Partial<Accrual>) {
    setAccruals((current) => current.map((row, i) => (i === index ? { ...row, ...change } : row)));
  }

  const done = status?.done ?? [];
  const depreciation = status?.assets.reduce((sum, asset) => sum + asset.depreciation, 0) ?? 0;
  const adjustmentValue = parseAmount(adjustment);
  const taxable = (status?.tax.taxable ?? 0) + adjustmentValue;
  const rounded = Math.max(0, Math.floor(taxable / 100) * 100);
  const expectedTax = Math.round(rounded * 0.206);

  return (
    <div className="flex min-h-screen flex-col bg-[#FDFBF7] lg:flex-row">
      <Sidebar />

      <main className="min-w-0 flex-1 px-4 py-6 lg:p-10">
        <Header />

        <div className="mb-8 flex flex-wrap items-start justify-between gap-6">
          <div className="max-w-2xl">
            <h1 className="text-4xl text-[#201C18] lg:text-5xl" style={{ fontFamily: "var(--font-serif)" }}>
              Bokslut
            </h1>

            <p className="mt-2 text-[#6B665F]">
              Justera årets siffror steg för steg. Nexvio föreslår bokningarna, men du ansvarar för dem.
              Bokslutet och årsredovisningen bör granskas av en redovisningskonsult innan de används.
            </p>
          </div>

          <select
            value={year}
            onChange={(e) => setYear(Number(e.target.value))}
            className="rounded-2xl border border-[#EFE9DF] bg-white px-4 py-3 text-sm font-medium text-[#201C18] outline-none"
          >
            {[currentYear, currentYear - 1, currentYear - 2].map((y) => (
              <option key={y} value={y}>
                {y}
              </option>
            ))}
          </select>
        </div>

        {error && (
          <p className="mb-6 max-w-3xl rounded-2xl border border-red-100 bg-red-50 px-5 py-4 text-sm text-red-700">
            {error}
          </p>
        )}

        {status && (
          <div className="max-w-3xl space-y-6">
            <section className="rounded-2xl border border-[#EFE9DF] bg-white p-6 shadow-sm">
              <h2 className="font-semibold text-[#201C18]">Kontrollera året först</h2>

              <p className="mt-1 text-sm text-[#6B665F]">
                {status.check.problems > 0
                  ? `${status.check.problems} ${status.check.problems === 1 ? "sak behöver" : "saker behöver"} åtgärdas innan bokslutet stämmer.`
                  : status.check.warnings > 0
                    ? `${status.check.warnings} ${status.check.warnings === 1 ? "sak" : "saker"} att kontrollera.`
                    : "Kontrollen hittade inga problem."}
              </p>

              <Link href="/closing" className="mt-2 inline-block text-sm font-medium text-[#201C18] underline underline-offset-4">
                Öppna kontrollen
              </Link>
            </section>

            <Step number={1} title="Lager" done={done.includes("inventory")} onUndo={() => undo("inventory")}>
              <p className="mb-3 text-sm text-[#6B665F]">
                Räkna varulagret per 31 december och ange värdet till inköpspris. Bokföringen visar{" "}
                {formatKr(status.stock)}. Har du inget lager kan du hoppa över steget.
              </p>

              {!done.includes("inventory") && (
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    post(`/year-end/${year}/inventory`, { value: parseAmount(stockValue) });
                  }}
                  className="flex flex-wrap gap-3"
                >
                  <input
                    required
                    inputMode="decimal"
                    placeholder="Lagrets värde"
                    value={stockValue}
                    onChange={(e) => setStockValue(e.target.value)}
                    className={`${inputClass} max-w-xs`}
                  />
                  <button disabled={busy} className={primaryClass}>
                    Bokför lagret
                  </button>
                </form>
              )}
            </Step>

            <Step number={2} title="Avskrivningar" done={done.includes("depreciation")} onUndo={() => undo("depreciation")}>
              <p className="mb-3 text-sm text-[#6B665F]">
                Större inköp fördelas över flera år. Här räknar Nexvio linjärt över fem år enligt K2:s
                förenklingsregel. Köpet ska redan vara bokfört på konto 1220.
              </p>

              {status.assets.map((asset) => (
                <div key={asset.id} className="flex items-center justify-between gap-3 border-t border-[#F0ECE5] py-2 text-sm">
                  <span className="min-w-0 text-[#201C18]">
                    {asset.name}
                    <span className="block text-[#6B665F]">
                      {asset.acquired_on}, {formatKr(asset.cost)}
                    </span>
                  </span>

                  <span className="flex items-center gap-2 whitespace-nowrap font-medium text-[#201C18]">
                    {formatKr(asset.depreciation)}
                    {!done.includes("depreciation") && (
                      <button onClick={() => removeAsset(asset.id)} aria-label="Ta bort tillgång" className="text-[#6B665F] hover:text-red-600">
                        <Trash2 size={16} />
                      </button>
                    )}
                  </span>
                </div>
              ))}

              {!done.includes("depreciation") && (
                <>
                  <form onSubmit={addAsset} className="mt-3 grid gap-2 md:grid-cols-[1fr_10rem_8rem_auto]">
                    <input required placeholder="Vad köptes?" value={assetName} onChange={(e) => setAssetName(e.target.value)} className={inputClass} />
                    <input required type="date" aria-label="Inköpsdatum" value={assetDate} onChange={(e) => setAssetDate(e.target.value)} className={inputClass} />
                    <input required inputMode="decimal" placeholder="Pris utan moms" value={assetCost} onChange={(e) => setAssetCost(e.target.value)} className={inputClass} />
                    <button disabled={busy} className="rounded-lg border border-[#EFE9DF] px-4 py-2 text-sm font-medium text-[#201C18] hover:bg-[#FDFBF7]">
                      Lägg till
                    </button>
                  </form>

                  {depreciation > 0 && (
                    <button disabled={busy} onClick={() => post(`/year-end/${year}/depreciation`)} className={`${primaryClass} mt-4`}>
                      Bokför {formatKr(depreciation)}
                    </button>
                  )}
                </>
              )}
            </Step>

            <Step number={3} title="Periodiseringar" done={done.includes("accruals")} onUndo={() => undo("accruals")}>
              <p className="mb-3 text-sm text-[#6B665F]">
                Flytta kostnader till rätt år, till exempel en försäkring betald i år för nästa år, eller en
                faktura för december som kommer i januari. Enligt K2 behöver du normalt inte periodisera
                fakturor under 5 000 kr. Posterna återförs automatiskt 1 januari.
              </p>

              {!done.includes("accruals") && (
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    post(`/year-end/${year}/accruals`, {
                      items: accruals.map((row) => ({ ...row, amount: parseAmount(row.amount) })),
                    });
                  }}
                  className="space-y-3"
                >
                  {accruals.map((row, index) => (
                    <div key={index} className="grid gap-2 border-b border-[#F0ECE5] pb-3 md:grid-cols-[11rem_1fr_5rem_7rem_2rem]">
                      <select
                        aria-label="Typ"
                        value={row.kind}
                        onChange={(e) => updateAccrual(index, { kind: e.target.value as Accrual["kind"] })}
                        className={inputClass}
                      >
                        <option value="prepaid">Betalt, hör till nästa år</option>
                        <option value="accrued">Hör till i år, betalas senare</option>
                      </select>
                      <input required placeholder="Beskrivning" value={row.description} onChange={(e) => updateAccrual(index, { description: e.target.value })} className={inputClass} />
                      <input required placeholder="Konto" inputMode="numeric" maxLength={4} value={row.account} onChange={(e) => updateAccrual(index, { account: e.target.value })} className={inputClass} />
                      <input required placeholder="Belopp" inputMode="decimal" value={row.amount} onChange={(e) => updateAccrual(index, { amount: e.target.value })} className={inputClass} />
                      <button
                        type="button"
                        aria-label="Ta bort rad"
                        onClick={() => setAccruals((current) => current.filter((_, i) => i !== index))}
                        className="flex h-9 w-8 items-center justify-center text-[#6B665F] hover:text-red-600"
                      >
                        <Trash2 size={16} />
                      </button>
                    </div>
                  ))}

                  <button
                    type="button"
                    onClick={() => setAccruals((current) => [...current, { ...EMPTY_ACCRUAL }])}
                    className="inline-flex items-center gap-2 text-sm font-medium text-[#6B665F] hover:text-[#201C18]"
                  >
                    <Plus size={16} />
                    Lägg till rad
                  </button>

                  <div>
                    <button disabled={busy || accruals.length === 0} className={primaryClass}>
                      Bokför periodiseringarna
                    </button>
                  </div>
                </form>
              )}
            </Step>

            <Step number={4} title="Bolagsskatt" done={done.includes("tax")} onUndo={() => undo("tax")}>
              <Row label="Resultat före skatt" value={formatKr(status.tax.result_before_tax)} />
              <Row label="Ej avdragsgilla kostnader" value={formatKr(status.tax.non_deductible)} />

              {!done.includes("tax") && (
                <label className="my-2 block text-sm text-[#6B665F]">
                  Andra skattemässiga justeringar, plus eller minus (lämna tomt om du är osäker och fråga din konsult)
                  <input inputMode="decimal" value={adjustment} onChange={(e) => setAdjustment(e.target.value)} className={`${inputClass} mt-1 max-w-xs`} />
                </label>
              )}

              {done.includes("tax") ? (
                <p className="mt-1 text-sm text-[#6B665F]">Skatten är bokförd på konto 8910.</p>
              ) : (
                <>
                  <Row label="Skattepliktigt, avrundat nedåt" value={formatKr(rounded)} />
                  <Row label="Bolagsskatt 20,6 %" value={formatKr(expectedTax)} strong />
                </>
              )}

              {!done.includes("tax") && (
                <button disabled={busy || expectedTax <= 0} onClick={() => post(`/year-end/${year}/tax`, { adjustment: adjustmentValue })} className={`${primaryClass} mt-3`}>
                  Bokför skatten
                </button>
              )}
            </Step>

            <Step number={5} title="Årets resultat" done={done.includes("result")} onUndo={() => undo("result")}>
              <Row label="Årets resultat" value={formatKr(status.result)} strong />

              {!done.includes("result") && (
                <button disabled={busy || status.result === 0} onClick={() => post(`/year-end/${year}/result`)} className={`${primaryClass} mt-3`}>
                  För över till eget kapital
                </button>
              )}

              {done.includes("result") && (
                <p className="mt-2 text-sm text-[#6B665F]">
                  Klart. Kontrollera <Link href="/reports" className="underline underline-offset-4">rapporterna</Link> och lås året under{" "}
                  <Link href="/moms" className="underline underline-offset-4">Moms</Link> när allt är inlämnat.
                </p>
              )}
            </Step>

            <section className="rounded-2xl border border-[#EFE9DF] bg-white p-6 shadow-sm">
              <h2 className="font-semibold text-[#201C18]">Årsredovisning och deklaration</h2>

              <p className="mt-1 text-sm text-[#6B665F]">
                Fyll i det som inte finns i bokföringen och skriv ut ett utkast enligt K2, med underlag till INK2.
                Låt gärna en redovisningskonsult granska det innan du skickar in.
              </p>

              <Link href={`/year-end/report?year=${year}`} className={`${primaryClass} mt-3 inline-block`}>
                Öppna årsredovisningen
              </Link>
            </section>

            {Math.abs(status.difference) >= 0.01 && (
              <p className="rounded-2xl border border-red-100 bg-red-50 px-5 py-4 text-sm text-red-700">
                Balansräkningen skiljer {formatKr(status.difference)}. Kontrollera de ingående balanserna.
              </p>
            )}
          </div>
        )}
      </main>
    </div>
  );
}
