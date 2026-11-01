"use client";

import { useRef, useState } from "react";
import Link from "next/link";
import { AlertTriangle, CheckCircle2, FileUp, Link2 } from "lucide-react";

import Header from "@/components/layout/Header";
import Sidebar from "@/components/layout/Sidebar";
import { apiFetch } from "@/lib/api";

type Summary = {
  company_name: string | null;
  org_number: string | null;
  program: string | null;
  financial_years: { index: number; start: string; end: string }[];
  accounts: number;
  opening_balances: number;
  vouchers_total: number;
  vouchers_new: number;
  vouchers_already_imported: number;
  vouchers_per_year: Record<string, number>;
  unbalanced: string[];
  overlapping_years: number[];
  imported: boolean;
};

export default function ImportPage() {
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [summary, setSummary] = useState<Summary | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [acceptOverlap, setAcceptOverlap] = useState(false);

  async function send(selected: File, dryRun: boolean) {
    const body = new FormData();
    body.append("file", selected);
    body.append("dry_run", String(dryRun));

    setBusy(true);
    setError(null);

    try {
      const res = await apiFetch("/import/sie", { method: "POST", body });

      if (!res) {
        return;
      }

      const data = await res.json().catch(() => null);

      if (!res.ok) {
        setError(typeof data?.detail === "string" ? data.detail : "Filen kunde inte läsas.");
        return;
      }

      setSummary(data);
    } catch {
      setError("Kunde inte nå servern.");
    } finally {
      setBusy(false);
    }
  }

  function choose(selected: File) {
    setFile(selected);
    setSummary(null);
    setAcceptOverlap(false);
    send(selected, true);
  }

  const canImport =
    summary &&
    !summary.imported &&
    summary.vouchers_new + summary.opening_balances + summary.accounts > 0 &&
    (summary.overlapping_years.length === 0 || acceptOverlap);

  return (
    <div className="flex min-h-screen bg-[#FAF8F4]">
      <Sidebar />

      <main className="flex-1 p-10">
        <Header />

        <div className="mb-10">
          <h1
            className="text-5xl text-[#201C18]"
            style={{ fontFamily: "var(--font-serif)" }}
          >
            Flytta till Nexvio
          </h1>

          <p className="mt-2 max-w-2xl text-[#6B665F]">
            Ta med din tidigare bokföring så att du kan fortsätta här: verifikationer,
            kontoplan och ingående balanser.
          </p>
        </div>

        <div className="grid max-w-5xl gap-6 lg:grid-cols-2">
          <section className="rounded-3xl border border-[#EBE5DC] bg-white p-8 shadow-sm">
            <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-2xl bg-[#F4F1EB]">
              <FileUp size={20} />
            </div>

            <h2
              className="text-2xl text-[#201C18]"
              style={{ fontFamily: "var(--font-serif)" }}
            >
              Importera SIE-fil
            </h2>

            <p className="mt-2 text-sm text-[#6B665F]">
              Fungerar från Fortnox, Visma, Bokio, Björn Lundén och de flesta andra
              bokföringsprogram. I Fortnox: <em>Bokföring → Exportera SIE → typ 4</em>, ett
              räkenskapsår i taget.
            </p>

            <input
              ref={inputRef}
              type="file"
              accept=".se,.si,.sie,.txt"
              className="hidden"
              onChange={(e) => {
                const selected = e.target.files?.[0];
                if (selected) choose(selected);
                e.target.value = "";
              }}
            />

            <button
              onClick={() => inputRef.current?.click()}
              disabled={busy}
              className="mt-6 rounded-xl bg-[#201C18] px-5 py-3 text-sm font-medium text-white hover:opacity-90 disabled:opacity-50"
            >
              {busy && !summary ? "Läser filen..." : file ? "Välj en annan fil" : "Välj SIE-fil"}
            </button>
          </section>

          <section className="rounded-3xl border border-[#EBE5DC] bg-white p-8 opacity-70 shadow-sm">
            <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-2xl bg-[#F4F1EB]">
              <Link2 size={20} />
            </div>

            <h2
              className="text-2xl text-[#201C18]"
              style={{ fontFamily: "var(--font-serif)" }}
            >
              Koppla Fortnox
            </h2>

            <p className="mt-2 text-sm text-[#6B665F]">
              Logga in med ditt Fortnox-konto och hämta även kunder, leverantörer,
              fakturor och kvittobilder automatiskt.
            </p>

            <span className="mt-6 inline-block rounded-full bg-[#F4F1EB] px-4 py-2 text-sm font-medium text-[#6B665F]">
              Kommer snart
            </span>
          </section>
        </div>

        {error && (
          <p className="mt-6 max-w-5xl rounded-2xl border border-red-100 bg-red-50 px-5 py-4 text-sm text-red-700">
            {error}
          </p>
        )}

        {summary && (
          <section className="mt-6 max-w-5xl rounded-3xl border border-[#EBE5DC] bg-white p-8 shadow-sm">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <p className="text-xs uppercase tracking-wider text-[#6B665F]">{file?.name}</p>
                <h2
                  className="mt-1 text-2xl text-[#201C18]"
                  style={{ fontFamily: "var(--font-serif)" }}
                >
                  {summary.company_name ?? "Okänt företag"}
                </h2>
                <p className="text-sm text-[#6B665F]">
                  {[summary.org_number, summary.program && `Exporterad från ${summary.program}`]
                    .filter(Boolean)
                    .join(" · ")}
                </p>
              </div>

              {summary.imported && (
                <span className="inline-flex items-center gap-2 rounded-full bg-green-50 px-4 py-2 text-sm font-medium text-green-700">
                  <CheckCircle2 size={16} />
                  Importerad
                </span>
              )}
            </div>

            <div className="mt-6 grid gap-4 text-sm sm:grid-cols-2 lg:grid-cols-4">
              <Stat label="Nya verifikationer" value={summary.vouchers_new} />
              <Stat label="Redan importerade" value={summary.vouchers_already_imported} />
              <Stat label="Konton" value={summary.accounts} />
              <Stat label="Ingående balanser" value={summary.opening_balances} />
            </div>

            {summary.financial_years.length > 0 && (
              <p className="mt-6 text-sm text-[#6B665F]">
                Räkenskapsår:{" "}
                {summary.financial_years.map((y) => `${y.start} – ${y.end}`).join(", ")}
                {Object.keys(summary.vouchers_per_year).length > 0 &&
                  ` · ${Object.entries(summary.vouchers_per_year)
                    .map(([year, count]) => `${count} verifikationer ${year}`)
                    .join(", ")}`}
              </p>
            )}

            {summary.unbalanced.length > 0 && (
              <p className="mt-4 rounded-2xl bg-amber-50 px-5 py-4 text-sm text-amber-800">
                {summary.unbalanced.length} verifikationer balanserar inte och hoppas över:{" "}
                {summary.unbalanced.join(", ")}
              </p>
            )}

            {!summary.imported && summary.overlapping_years.length > 0 && (
              <div className="mt-4 flex gap-3 rounded-2xl border border-amber-100 bg-amber-50 px-5 py-4 text-sm text-amber-800">
                <AlertTriangle size={18} className="mt-0.5 shrink-0" />
                <div>
                  <p>
                    Du har redan bokfört i Nexvio under {summary.overlapping_years.join(", ")}.
                    Om samma affärer finns i filen blir de bokförda två gånger.
                  </p>
                  <label className="mt-3 flex items-center gap-2 font-medium">
                    <input
                      type="checkbox"
                      checked={acceptOverlap}
                      onChange={(e) => setAcceptOverlap(e.target.checked)}
                    />
                    Jag förstår, importera ändå
                  </label>
                </div>
              </div>
            )}

            {summary.imported ? (
              <p className="mt-6 text-sm text-[#201C18]">
                Klart! Verifikationerna finns under{" "}
                <Link href="/journals" className="font-medium underline">
                  Bokföring
                </Link>{" "}
                och räknas med i{" "}
                <Link href="/vat" className="font-medium underline">
                  momsrapporten
                </Link>{" "}
                och SIE-exporten.
              </p>
            ) : (
              <button
                onClick={() => file && send(file, false)}
                disabled={!canImport || busy}
                className="mt-6 rounded-xl bg-green-600 px-6 py-3 text-sm font-medium text-white hover:bg-green-700 disabled:opacity-40"
              >
                {busy ? "Importerar..." : `Importera ${summary.vouchers_new} verifikationer`}
              </button>
            )}
          </section>
        )}
      </main>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-2xl bg-[#FCFBF8] p-4">
      <p className="text-[#6B665F]">{label}</p>
      <p className="mt-1 text-2xl font-semibold text-[#201C18]">{value}</p>
    </div>
  );
}
