"use client";

import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Link2, Loader2 } from "lucide-react";

import { apiFetch } from "@/lib/api";

type Status = {
  configured: boolean;
  connected: boolean;
  company_name?: string | null;
  import_status?: "idle" | "running" | "done" | "failed";
  import_step?: string | null;
  import_result?: Record<string, number | string> | null;
  import_error?: string | null;
  last_import_at?: string | null;
};

const RESULT_LABELS: Record<string, string> = {
  vouchers: "verifikationer",
  financial_years: "räkenskapsår",
  customers: "kunder",
  supplier_invoices: "leverantörsfakturor",
  supplier_invoice_files: "fakturafiler",
  sales_invoices: "kundfakturor",
  voucher_files: "kvitton och underlag",
};

export default function FortnoxCard() {
  const [status, setStatus] = useState<Status | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    const res = await apiFetch("/fortnox/status");

    if (res?.ok) {
      setStatus(await res.json());
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  // Följ importen medan den pågår
  useEffect(() => {
    if (status?.import_status !== "running") {
      return;
    }

    const timer = setInterval(load, 2000);
    return () => clearInterval(timer);
  }, [status?.import_status, load]);

  async function call(path: string, method: string) {
    setBusy(true);
    setError(null);

    try {
      const res = await apiFetch(path, { method });

      if (!res) {
        return null;
      }

      const data = await res.json().catch(() => null);

      if (!res.ok) {
        setError(typeof data?.detail === "string" ? data.detail : "Något gick fel.");
        return null;
      }

      return data;
    } finally {
      setBusy(false);
    }
  }

  async function connect() {
    const data = await call("/fortnox/authorize", "GET");

    if (data?.url) {
      window.location.href = data.url;
    }
  }

  async function reimport() {
    if (await call("/fortnox/import", "POST")) {
      load();
    }
  }

  async function disconnect() {
    if (!confirm("Koppla från Fortnox? Det du redan har importerat finns kvar i Nexvio.")) {
      return;
    }

    if (await call("/fortnox/", "DELETE")) {
      load();
    }
  }

  const running = status?.import_status === "running";

  return (
    <section className="rounded-3xl border border-[#EBE5DC] bg-white p-8 shadow-sm">
      <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-2xl bg-[#F4F1EB]">
        <Link2 size={20} />
      </div>

      <h2
        className="text-2xl text-[#201C18]"
        style={{ fontFamily: "var(--font-serif)" }}
      >
        Koppla Fortnox
      </h2>

      {!status?.connected ? (
        <>
          <p className="mt-2 text-sm text-[#6B665F]">
            Logga in med ditt Fortnox-konto så hämtar Nexvio allt: bokföringen för alla år,
            kunder, kund- och leverantörsfakturor med PDF:er samt kvitton kopplade till
            verifikationerna.
          </p>

          {status && !status.configured ? (
            <p className="mt-6 rounded-xl bg-[#F4F1EB] px-4 py-3 text-sm text-[#6B665F]">
              Fortnox-kopplingen är inte aktiverad på servern än.
            </p>
          ) : (
            <button
              onClick={connect}
              disabled={busy || !status}
              className="mt-6 rounded-xl bg-[#201C18] px-5 py-3 text-sm font-medium text-white hover:opacity-90 disabled:opacity-50"
            >
              Logga in med Fortnox
            </button>
          )}
        </>
      ) : (
        <>
          <p className="mt-2 inline-flex items-center gap-2 text-sm font-medium text-green-700">
            <CheckCircle2 size={16} />
            Kopplat{status.company_name ? ` till ${status.company_name}` : ""}
          </p>

          {running && (
            <p className="mt-4 inline-flex items-center gap-2 text-sm text-[#201C18]">
              <Loader2 size={16} className="animate-spin" />
              {status.import_step ?? "Importerar"}...
            </p>
          )}

          {status.import_status === "done" && status.import_result && (
            <div className="mt-4 text-sm text-[#6B665F]">
              <p className="font-medium text-[#201C18]">Senaste importen</p>
              <ul className="mt-1 space-y-0.5">
                {Object.entries(RESULT_LABELS)
                  .filter(([key]) => key in status.import_result!)
                  .map(([key, label]) => (
                    <li key={key}>
                      {status.import_result![key]} {label}
                    </li>
                  ))}
              </ul>
              {Number(status.import_result.sales_invoices_not_booked) > 0 && (
                <p className="mt-2">
                  {status.import_result.sales_invoices_not_booked} kundfakturor var inte bokförda i
                  Fortnox och hämtades inte.
                </p>
              )}
            </div>
          )}

          {status.import_status === "failed" && (
            <p className="mt-4 rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700">
              {status.import_error}
            </p>
          )}

          <div className="mt-6 flex flex-wrap gap-3">
            <button
              onClick={reimport}
              disabled={busy || running}
              className="rounded-xl bg-[#201C18] px-5 py-3 text-sm font-medium text-white hover:opacity-90 disabled:opacity-50"
            >
              Hämta nytt från Fortnox
            </button>

            <button
              onClick={disconnect}
              disabled={busy || running}
              className="rounded-xl px-5 py-3 text-sm font-medium text-red-600 hover:bg-red-50 disabled:opacity-50"
            >
              Koppla från
            </button>
          </div>
        </>
      )}

      {error && (
        <p className="mt-4 rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>
      )}
    </section>
  );
}
