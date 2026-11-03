"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft, Plus, Printer, Send, Trash2 } from "lucide-react";

import Header from "@/components/layout/Header";
import Sidebar from "@/components/layout/Sidebar";
import { apiFetch, openFile } from "@/lib/api";

import {
  type Customer,
  type SalesInvoice,
  type SalesLine,
  formatKr,
  invoiceState,
} from "./types";

type EditableLine = {
  description: string;
  quantity: string;
  unit: string;
  unit_price: string;
  vat_rate: SalesLine["vat_rate"];
};

const EMPTY_LINE: EditableLine = {
  description: "",
  quantity: "1",
  unit: "st",
  unit_price: "",
  vat_rate: 25,
};

const EMPTY_CUSTOMER = {
  name: "",
  org_number: "",
  email: "",
  address: "",
  postal_code: "",
  city: "",
};

function parseNumber(value: string) {
  const parsed = parseFloat(value.replace(/\s/g, "").replace(",", "."));
  return Number.isFinite(parsed) ? parsed : 0;
}

function toEditable(invoice: SalesInvoice): EditableLine[] {
  return invoice.lines.map((line) => ({
    description: line.description,
    quantity: String(line.quantity),
    unit: line.unit ?? "",
    unit_price: String(line.unit_price),
    vat_rate: line.vat_rate as SalesLine["vat_rate"],
  }));
}

export default function SalesInvoiceEditor({ invoiceId }: { invoiceId?: number }) {
  const router = useRouter();

  const [invoice, setInvoice] = useState<SalesInvoice | null>(null);
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [customerId, setCustomerId] = useState<number | null>(null);
  const [invoiceDate, setInvoiceDate] = useState(new Date().toISOString().slice(0, 10));
  const [yourReference, setYourReference] = useState("");
  const [lines, setLines] = useState<EditableLine[]>([{ ...EMPTY_LINE }]);

  const [newCustomer, setNewCustomer] = useState<typeof EMPTY_CUSTOMER | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const booked = invoice?.status === "booked";

  useEffect(() => {
    async function load() {
      const customersRes = await apiFetch("/customers/");

      if (customersRes?.ok) {
        setCustomers(await customersRes.json());
      }

      if (invoiceId === undefined) {
        return;
      }

      const res = await apiFetch(`/sales-invoices/${invoiceId}`);

      if (!res) {
        return;
      }

      if (!res.ok) {
        setError("Fakturan kunde inte hittas.");
        return;
      }

      const data: SalesInvoice = await res.json();

      setInvoice(data);
      setCustomerId(data.customer?.id ?? null);
      setInvoiceDate(data.invoice_date ?? new Date().toISOString().slice(0, 10));
      setYourReference(data.your_reference ?? "");
      setLines(data.lines.length ? toEditable(data) : [{ ...EMPTY_LINE }]);
    }

    load();
  }, [invoiceId]);

  // Samma beräkning som i backend: radbelopp avrundas, moms per momssats
  const totals = useMemo(() => {
    const byRate = new Map<number, number>();

    for (const line of lines) {
      const net = Math.round(parseNumber(line.quantity) * parseNumber(line.unit_price) * 100) / 100;
      byRate.set(line.vat_rate, (byRate.get(line.vat_rate) ?? 0) + net);
    }

    const rows = [...byRate.entries()]
      .sort((a, b) => b[0] - a[0])
      .map(([rate, net]) => ({ rate, net, vat: Math.round(net * rate) / 100 }));

    const net = rows.reduce((sum, row) => sum + row.net, 0);
    const vat = rows.reduce((sum, row) => sum + row.vat, 0);

    return { rows, net, vat, total: net + vat };
  }, [lines]);

  function payload() {
    return {
      customer_id: customerId,
      invoice_date: invoiceDate,
      your_reference: yourReference,
      lines: lines
        .filter((line) => line.description.trim())
        .map((line) => ({
          description: line.description.trim(),
          quantity: parseNumber(line.quantity),
          unit: line.unit.trim() || null,
          unit_price: parseNumber(line.unit_price),
          vat_rate: line.vat_rate,
        })),
    };
  }

  async function request(path: string, init: RequestInit) {
    setBusy(true);
    setError(null);

    try {
      const res = await apiFetch(path, init);

      if (!res) {
        return null;
      }

      const data = await res.json().catch(() => null);

      if (!res.ok) {
        const detail = data?.detail;
        setError(
          typeof detail === "string"
            ? detail
            : "Kontrollera fakturan. Varje rad behöver beskrivning, antal och pris.",
        );
        return null;
      }

      return data;
    } catch {
      setError("Kunde inte nå servern.");
      return null;
    } finally {
      setBusy(false);
    }
  }

  async function save(): Promise<SalesInvoice | null> {
    const init = {
      method: invoice ? "PUT" : "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload()),
    };

    const data: SalesInvoice | null = await request(
      invoice ? `/sales-invoices/${invoice.id}` : "/sales-invoices/",
      init,
    );

    if (data) {
      setInvoice(data);

      if (!invoice) {
        router.replace(`/sales-invoices/${data.id}`);
      }
    }

    return data;
  }

  async function finalize() {
    const question =
      "Skicka fakturan? Den får ett fakturanummer och bokförs direkt. Efter det kan den inte ändras.";

    if (!confirm(question)) {
      return;
    }

    const saved = await save();

    if (!saved) {
      return;
    }

    const data: SalesInvoice | null = await request(`/sales-invoices/${saved.id}/finalize`, {
      method: "POST",
    });

    if (data) {
      setInvoice(data);
      setLines(toEditable(data));
    }
  }

  async function creditInvoice() {
    if (!invoice) {
      return;
    }

    const question =
      "Kreditera hela fakturan? En kreditfaktura skapas och bokförs direkt, och den går inte att ångra.";

    if (!confirm(question)) {
      return;
    }

    const now = new Date();
    now.setMinutes(now.getMinutes() - now.getTimezoneOffset());

    const data: SalesInvoice | null = await request(`/sales-invoices/${invoice.id}/credit`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ date: now.toISOString().slice(0, 10) }),
    });

    if (data) {
      router.push(`/sales-invoices/${data.id}`);
    }
  }

  async function remove() {
    if (!invoice || !confirm("Ta bort utkastet?")) {
      return;
    }

    const data = await request(`/sales-invoices/${invoice.id}`, { method: "DELETE" });

    if (data) {
      router.push("/sales-invoices");
    }
  }

  async function createCustomer() {
    if (!newCustomer?.name.trim()) {
      setError("Kunden behöver ett namn.");
      return;
    }

    const data: Customer | null = await request("/customers/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(newCustomer),
    });

    if (data) {
      setCustomers([...customers, data].sort((a, b) => a.name.localeCompare(b.name, "sv")));
      setCustomerId(data.id);
      setNewCustomer(null);
    }
  }

  function updateLine(index: number, patch: Partial<EditableLine>) {
    setLines((current) => current.map((line, i) => (i === index ? { ...line, ...patch } : line)));
  }

  const inputClass =
    "w-full rounded-xl border border-[#EBE5DC] bg-white px-3 py-2 text-sm text-[#201C18] outline-none focus:border-[#201C18] disabled:bg-[#FAF8F4]";

  const customer = customers.find((c) => c.id === customerId) ?? invoice?.customer ?? null;
  const state = invoice ? invoiceState(invoice) : null;

  return (
    <div className="flex min-h-screen flex-col bg-[#FAF8F4] lg:flex-row">
      <Sidebar />

      <main className="min-w-0 flex-1 px-4 py-6 lg:p-10">
        <Header />

        <Link
          href="/sales-invoices"
          className="mb-6 inline-flex items-center gap-2 text-sm text-[#6B665F] hover:text-[#201C18]"
        >
          <ArrowLeft size={18} />
          Tillbaka till kundfakturor
        </Link>

        <div className="mb-8 flex flex-wrap items-center justify-between gap-4">
          <h1
            className="text-4xl text-[#201C18]"
            style={{ fontFamily: "var(--font-serif)" }}
          >
            {invoice?.invoice_number ? `Faktura ${invoice.invoice_number}` : "Ny kundfaktura"}
          </h1>

          {state && (
            <span className={`rounded-full px-4 py-2 text-sm font-medium ${state.className}`}>
              {state.label}
              {invoice?.paid && invoice.paid_date ? ` ${invoice.paid_date}` : ""}
            </span>
          )}
        </div>

        <div className="grid grid-cols-1 gap-6 xl:grid-cols-[2fr_1fr]">
          <div className="min-w-0 space-y-6">
            <section className="rounded-3xl border border-[#EBE5DC] bg-white p-6 shadow-sm">
              <div className="grid gap-5 md:grid-cols-3">
                <div className="md:col-span-1">
                  <label className="mb-2 block text-sm font-medium text-[#201C18]">Kund</label>

                  <select
                    value={customerId ?? ""}
                    disabled={booked}
                    onChange={(e) => {
                      if (e.target.value === "new") {
                        setNewCustomer({ ...EMPTY_CUSTOMER });
                      } else {
                        setCustomerId(e.target.value ? Number(e.target.value) : null);
                      }
                    }}
                    className={inputClass}
                  >
                    <option value="">Välj kund…</option>
                    {customers.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                    <option value="new">+ Ny kund</option>
                  </select>
                </div>

                <div>
                  <label className="mb-2 block text-sm font-medium text-[#201C18]">Fakturadatum</label>
                  <input
                    type="date"
                    value={invoiceDate}
                    disabled={booked}
                    onChange={(e) => setInvoiceDate(e.target.value)}
                    className={inputClass}
                  />
                </div>

                <div>
                  <label className="mb-2 block text-sm font-medium text-[#201C18]">Er referens</label>
                  <input
                    value={yourReference}
                    disabled={booked}
                    onChange={(e) => setYourReference(e.target.value)}
                    className={inputClass}
                  />
                </div>
              </div>

              {newCustomer && (
                <div className="mt-6 rounded-2xl border border-[#F0ECE5] bg-[#FCFBF8] p-5">
                  <p className="mb-4 font-medium text-[#201C18]">Ny kund</p>

                  <div className="grid gap-3 md:grid-cols-2">
                    {(
                      [
                        ["name", "Namn"],
                        ["org_number", "Organisationsnummer"],
                        ["email", "E-post"],
                        ["address", "Adress"],
                        ["postal_code", "Postnummer"],
                        ["city", "Ort"],
                      ] as const
                    ).map(([key, label]) => (
                      <input
                        key={key}
                        placeholder={label}
                        value={newCustomer[key]}
                        onChange={(e) => setNewCustomer({ ...newCustomer, [key]: e.target.value })}
                        className={inputClass}
                      />
                    ))}
                  </div>

                  <div className="mt-4 flex gap-2">
                    <button
                      onClick={createCustomer}
                      disabled={busy}
                      className="rounded-lg bg-[#201C18] px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
                    >
                      Spara kund
                    </button>
                    <button
                      onClick={() => setNewCustomer(null)}
                      className="rounded-lg border border-[#EBE5DC] px-4 py-2 text-sm font-medium text-[#6B665F]"
                    >
                      Avbryt
                    </button>
                  </div>
                </div>
              )}

              {customer && !newCustomer && (
                <p className="mt-4 text-sm text-[#6B665F]">
                  {[customer.org_number, customer.address, [customer.postal_code, customer.city].filter(Boolean).join(" ")]
                    .filter(Boolean)
                    .join(" · ") || "Inga adressuppgifter för kunden."}
                </p>
              )}
            </section>

            <section className="@container rounded-3xl border border-[#EBE5DC] bg-white p-6 shadow-sm">
              <div className="mb-3 hidden grid-cols-[1fr_5rem_4rem_7rem_5.5rem_2rem] gap-2 px-1 text-xs font-medium uppercase tracking-wider text-[#6B665F] @xl:grid">
                <span>Beskrivning</span>
                <span>Antal</span>
                <span>Enhet</span>
                <span>À-pris exkl. moms</span>
                <span>Moms</span>
                <span />
              </div>

              <div className="space-y-2">
                {lines.map((line, index) => (
                  <div
                    key={index}
                    className="grid grid-cols-2 items-end gap-2 border-b border-[#F0ECE5] pb-3 @xl:grid-cols-[1fr_5rem_4rem_7rem_5.5rem_2rem] @xl:items-center @xl:border-0 @xl:pb-0"
                  >
                    <label className="col-span-2 min-w-0 @xl:col-span-1">
                      <span className="mb-1 block text-xs text-[#6B665F] @xl:hidden">Beskrivning</span>
                      <input
                        value={line.description}
                        disabled={booked}
                        placeholder="T.ex. Konsulttjänster oktober"
                        onChange={(e) => updateLine(index, { description: e.target.value })}
                        className={inputClass}
                      />
                    </label>
                    <label className="min-w-0">
                      <span className="mb-1 block text-xs text-[#6B665F] @xl:hidden">Antal</span>
                      <input
                        value={line.quantity}
                        disabled={booked}
                        inputMode="decimal"
                        onChange={(e) => updateLine(index, { quantity: e.target.value })}
                        className={`${inputClass} text-right`}
                      />
                    </label>
                    <label className="min-w-0">
                      <span className="mb-1 block text-xs text-[#6B665F] @xl:hidden">Enhet</span>
                      <input
                        value={line.unit}
                        disabled={booked}
                        onChange={(e) => updateLine(index, { unit: e.target.value })}
                        className={inputClass}
                      />
                    </label>
                    <label className="min-w-0">
                      <span className="mb-1 block text-xs text-[#6B665F] @xl:hidden">À-pris exkl. moms</span>
                      <input
                        value={line.unit_price}
                        disabled={booked}
                        inputMode="decimal"
                        onChange={(e) => updateLine(index, { unit_price: e.target.value })}
                        className={`${inputClass} text-right`}
                      />
                    </label>
                    <label className="min-w-0">
                      <span className="mb-1 block text-xs text-[#6B665F] @xl:hidden">Moms</span>
                      <select
                        value={line.vat_rate}
                        disabled={booked}
                        onChange={(e) => updateLine(index, { vat_rate: Number(e.target.value) as SalesLine["vat_rate"] })}
                        className={inputClass}
                      >
                        <option value={25}>25 %</option>
                        <option value={12}>12 %</option>
                        <option value={6}>6 %</option>
                        <option value={0}>0 %</option>
                      </select>
                    </label>
                    {!booked && (
                      <button
                        onClick={() => setLines((current) => current.filter((_, i) => i !== index))}
                        aria-label="Ta bort rad"
                        className="col-span-2 flex h-8 w-8 items-center justify-center justify-self-end rounded-lg text-[#6B665F] hover:bg-[#FAF8F4] hover:text-red-600 @xl:col-span-1"
                      >
                        <Trash2 size={16} />
                      </button>
                    )}
                  </div>
                ))}
              </div>

              {!booked && (
                <button
                  onClick={() => setLines([...lines, { ...EMPTY_LINE }])}
                  className="mt-3 inline-flex items-center gap-2 rounded-xl px-3 py-2 text-sm font-medium text-[#6B665F] hover:bg-[#FAF8F4] hover:text-[#201C18]"
                >
                  <Plus size={16} />
                  Lägg till rad
                </button>
              )}
            </section>
          </div>

          <div className="space-y-6">
            <section className="rounded-3xl border border-[#EBE5DC] bg-white p-6 shadow-sm">
              <h2
                className="mb-4 text-2xl text-[#201C18]"
                style={{ fontFamily: "var(--font-serif)" }}
              >
                Summa
              </h2>

              <div className="space-y-2 text-sm">
                <div className="flex justify-between">
                  <span className="text-[#6B665F]">Belopp exkl. moms</span>
                  <span className="text-[#201C18]">{formatKr(totals.net)}</span>
                </div>

                {totals.rows.map((row) => (
                  <div key={row.rate} className="flex justify-between">
                    <span className="text-[#6B665F]">Moms {row.rate} %</span>
                    <span className="text-[#201C18]">{formatKr(row.vat)}</span>
                  </div>
                ))}

                <div className="flex justify-between border-t border-[#EBE5DC] pt-3 text-base">
                  <span className="font-medium text-[#201C18]">Att betala</span>
                  <span className="font-semibold text-[#201C18]">{formatKr(totals.total)}</span>
                </div>
              </div>

              {booked && invoice?.due_date && (
                <p className="mt-4 text-sm text-[#6B665F]">Förfallodag {invoice.due_date}</p>
              )}
            </section>

            {error && (
              <p className="rounded-2xl border border-red-100 bg-red-50 px-5 py-4 text-sm text-red-700">
                {error}
              </p>
            )}

            <div className="flex flex-col gap-3">
              {invoice?.source === "fortnox" ? (
                <button
                  onClick={async () => {
                    if (!(await openFile(`/invoices/${invoice.id}/file`))) {
                      setError("Originalfilen kunde inte öppnas.");
                    }
                  }}
                  disabled={!invoice.has_file}
                  className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#201C18] px-5 py-3 text-sm font-medium text-white hover:opacity-90 disabled:opacity-50"
                >
                  <Printer size={16} />
                  Visa fakturan från Fortnox
                </button>
              ) : booked && invoice ? (
                <>
                  <Link
                    href={`/sales-invoices/${invoice.id}/print`}
                    target="_blank"
                    className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#201C18] px-5 py-3 text-sm font-medium text-white hover:opacity-90"
                  >
                    <Printer size={16} />
                    Skriv ut eller spara som PDF
                  </Link>

                  {invoice.is_credit ? (
                    <p className="text-sm text-[#6B665F]">
                      Kreditfaktura för faktura {invoice.credit_for_number}.
                    </p>
                  ) : invoice.credited_by_id !== null ? (
                    <Link
                      href={`/sales-invoices/${invoice.credited_by_id}`}
                      className="text-center text-sm font-medium text-[#201C18] underline underline-offset-4"
                    >
                      Fakturan är krediterad. Visa kreditfakturan
                    </Link>
                  ) : (
                    <button
                      onClick={creditInvoice}
                      disabled={busy}
                      className="rounded-xl border border-[#EBE5DC] bg-white px-5 py-3 text-sm font-medium text-[#201C18] hover:bg-[#FAF8F4] disabled:opacity-50"
                    >
                      Kreditera fakturan
                    </button>
                  )}
                </>
              ) : (
                <>
                  <button
                    onClick={finalize}
                    disabled={busy}
                    className="inline-flex items-center justify-center gap-2 rounded-xl bg-green-600 px-5 py-3 text-sm font-medium text-white hover:bg-green-700 disabled:opacity-50"
                  >
                    <Send size={16} />
                    Skicka och bokför
                  </button>

                  <button
                    onClick={save}
                    disabled={busy}
                    className="rounded-xl border border-[#EBE5DC] bg-white px-5 py-3 text-sm font-medium text-[#201C18] hover:bg-[#FAF8F4] disabled:opacity-50"
                  >
                    {busy ? "Sparar..." : "Spara utkast"}
                  </button>

                  {invoice && (
                    <button
                      onClick={remove}
                      disabled={busy}
                      className="rounded-xl px-5 py-3 text-sm font-medium text-red-600 hover:bg-red-50"
                    >
                      Ta bort utkast
                    </button>
                  )}
                </>
              )}
            </div>

            {invoice?.source === "fortnox" && (
              <p className="text-xs text-[#6B665F]">
                Importerad från Fortnox. Fakturaraderna finns i originalet; bokföringen finns
                under Bokföring.
              </p>
            )}

            {!booked && (
              <p className="text-xs text-[#6B665F]">
                När du skickar får fakturan nästa fakturanummer och bokförs direkt (kundfordran mot
                försäljning och utgående moms). Betalningen matchas sedan automatiskt när kontoutdraget
                importeras.
              </p>
            )}
          </div>
        </div>
      </main>
    </div>
  );
}
