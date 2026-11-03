"use client";

import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";

import Header from "@/components/layout/Header";
import Sidebar from "@/components/layout/Sidebar";
import AiUsageCard from "@/components/settings/AiUsageCard";
import AutoBookCard from "@/components/settings/AutoBookCard";
import PasswordCard from "@/components/settings/PasswordCard";
import PeriodLockCard from "@/components/settings/PeriodLockCard";
import { apiFetch } from "@/lib/api";

type Company = {
  company_form: "ab" | "ef";
  name: string;
  org_number: string | null;
  vat_number: string | null;
  registered_office: string | null;
  address: string | null;
  postal_code: string | null;
  city: string | null;
  email: string | null;
  phone: string | null;
  bankgiro: string | null;
  iban: string | null;
  f_tax: boolean;
  payment_terms_days: number;
};

type CompanyResponse = Company & {
  next_invoice_number: number;
  missing_fields: string[];
};

const EMPTY: Company = {
  company_form: "ab",
  name: "",
  org_number: "",
  vat_number: "",
  registered_office: "",
  address: "",
  postal_code: "",
  city: "",
  email: "",
  phone: "",
  bankgiro: "",
  iban: "",
  f_tax: true,
  payment_terms_days: 30,
};

const FIELDS: { key: keyof Company; label: string; placeholder?: string; hint?: string }[] = [
  { key: "name", label: "Företagsnamn", placeholder: "Exempel AB" },
  { key: "org_number", label: "Organisationsnummer", placeholder: "559123-4567" },
  { key: "vat_number", label: "Momsregistreringsnummer", placeholder: "SE559123456701", hint: "SE + organisationsnummer + 01" },
  { key: "registered_office", label: "Säte", placeholder: "Stockholm", hint: "Kommunen där bolaget är registrerat" },
  { key: "address", label: "Adress", placeholder: "Storgatan 1" },
  { key: "postal_code", label: "Postnummer", placeholder: "111 22" },
  { key: "city", label: "Ort", placeholder: "Stockholm" },
  { key: "email", label: "E-post på fakturor", placeholder: "faktura@foretag.se" },
  { key: "phone", label: "Telefon" },
  { key: "bankgiro", label: "Bankgiro", placeholder: "123-4567" },
  { key: "iban", label: "IBAN", hint: "Valfritt, för utländska kunder" },
];

export default function SettingsPage() {
  const [company, setCompany] = useState<Company>(EMPTY);
  const [missing, setMissing] = useState<string[]>([]);
  const [nextNumber, setNextNumber] = useState<number | null>(null);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState<{ kind: "success" | "error"; text: string } | null>(null);

  useEffect(() => {
    async function load() {
      const res = await apiFetch("/company/");

      if (!res) {
        return;
      }

      if (res.status === 404) {
        setMissing(["företagsuppgifter"]);
        return;
      }

      if (res.ok) {
        const data: CompanyResponse = await res.json();
        setCompany(data);
        setMissing(data.missing_fields);
        setNextNumber(data.next_invoice_number);
      }
    }

    load();
  }, []);

  async function save(event: FormEvent) {
    event.preventDefault();

    setSaving(true);
    setNotice(null);

    try {
      const res = await apiFetch("/company/", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(company),
      });

      if (!res) {
        return;
      }

      const data = await res.json().catch(() => null);

      if (!res.ok) {
        setNotice({ kind: "error", text: typeof data?.detail === "string" ? data.detail : "Kunde inte spara." });
        return;
      }

      setMissing(data.missing_fields);
      setNextNumber(data.next_invoice_number);
      setNotice({ kind: "success", text: "Företagsuppgifterna är sparade." });
    } finally {
      setSaving(false);
    }
  }

  const inputClass =
    "w-full rounded-xl border border-[#DED8CF] bg-white px-4 py-3 text-[#201C18] outline-none focus:border-[#201C18]";

  return (
    <div className="flex min-h-screen flex-col bg-[#FAF8F4] lg:flex-row">
      <Sidebar />

      <main className="min-w-0 flex-1 px-4 py-6 lg:p-10">
        <Header />

        <div className="mb-10">
          <h1
            className="text-4xl lg:text-5xl text-[#201C18]"
            style={{ fontFamily: "var(--font-serif)" }}
          >
            Inställningar
          </h1>

          <p className="mt-2 text-[#6B665F]">
            Företagsuppgifterna visas på dina kundfakturor och i SIE-exporten.
          </p>

          <Link
            href="/import"
            className="mt-4 inline-block text-sm font-medium text-[#201C18] underline underline-offset-4"
          >
            Byter du från Fortnox eller ett annat program? Flytta din bokföring hit →
          </Link>
        </div>

        <AiUsageCard />

        <AutoBookCard />

        <PeriodLockCard />

        {missing.length > 0 && (
          <p className="mb-6 max-w-3xl rounded-2xl border border-amber-100 bg-amber-50 px-5 py-4 text-sm text-amber-800">
            För att kunna skicka fakturor behövs: {missing.join(", ")}.
          </p>
        )}

        <form
          onSubmit={save}
          className="max-w-3xl rounded-3xl border border-[#EBE5DC] bg-white p-8 shadow-sm"
        >
          <div className="mb-6">
            <label className="mb-2 block text-sm font-medium text-[#201C18]">Företagsform</label>

            <select
              value={company.company_form}
              onChange={(e) => setCompany({ ...company, company_form: e.target.value as Company["company_form"] })}
              className={inputClass}
            >
              <option value="ab">Aktiebolag</option>
              <option value="ef" disabled>
                Enskild firma (kommer snart)
              </option>
            </select>
          </div>

          <div className="grid gap-5 md:grid-cols-2">
            {FIELDS.map(({ key, label, placeholder, hint }) => (
              <div key={key}>
                <label className="mb-2 block text-sm font-medium text-[#201C18]">{label}</label>

                <input
                  value={(company[key] as string | null) ?? ""}
                  onChange={(e) => setCompany({ ...company, [key]: e.target.value })}
                  placeholder={placeholder}
                  required={key === "name"}
                  className={inputClass}
                />

                {hint && <p className="mt-1 text-xs text-[#6B665F]">{hint}</p>}
              </div>
            ))}

            <div>
              <label className="mb-2 block text-sm font-medium text-[#201C18]">
                Betalningsvillkor (dagar)
              </label>

              <input
                type="number"
                min={0}
                max={120}
                value={company.payment_terms_days}
                onChange={(e) => setCompany({ ...company, payment_terms_days: Number(e.target.value) })}
                className={inputClass}
              />
            </div>

            <label className="flex items-center gap-3 self-end pb-3 text-sm text-[#201C18]">
              <input
                type="checkbox"
                checked={company.f_tax}
                onChange={(e) => setCompany({ ...company, f_tax: e.target.checked })}
                className="h-4 w-4"
              />
              Godkänd för F-skatt
            </label>
          </div>

          {nextNumber !== null && (
            <p className="mt-6 text-sm text-[#6B665F]">Nästa fakturanummer: {nextNumber}</p>
          )}

          {notice && (
            <p
              className={`mt-6 rounded-xl px-4 py-3 text-sm ${
                notice.kind === "success" ? "bg-green-50 text-green-800" : "bg-red-50 text-red-700"
              }`}
            >
              {notice.text}
            </p>
          )}

          <button
            type="submit"
            disabled={saving}
            className="mt-6 rounded-xl bg-[#201C18] px-6 py-3 font-medium text-white transition hover:opacity-90 disabled:opacity-50"
          >
            {saving ? "Sparar..." : "Spara"}
          </button>
        </form>

        <PasswordCard />
      </main>
    </div>
  );
}
