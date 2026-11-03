"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { Printer } from "lucide-react";

import { type SalesInvoice, formatKr } from "@/components/sales/types";
import { apiFetch } from "@/lib/api";

type Company = {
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
};

function amount(value: number) {
  return value.toLocaleString("sv-SE", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export default function PrintSalesInvoicePage() {
  const params = useParams();

  const [invoice, setInvoice] = useState<SalesInvoice | null>(null);
  const [company, setCompany] = useState<Company | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function load() {
      const [invoiceRes, companyRes] = await Promise.all([
        apiFetch(`/sales-invoices/${params.id}`),
        apiFetch("/company/"),
      ]);

      if (!invoiceRes || !companyRes) {
        return;
      }

      if (!invoiceRes.ok || !companyRes.ok) {
        setError("Fakturan eller företagsuppgifterna kunde inte hämtas.");
        return;
      }

      setInvoice(await invoiceRes.json());
      setCompany(await companyRes.json());
    }

    load();
  }, [params.id]);

  if (error) {
    return <p className="p-10 text-red-700">{error}</p>;
  }

  if (!invoice || !company) {
    return <p className="p-10 text-[#6B665F]">Laddar faktura...</p>;
  }

  const customer = invoice.customer;
  const isDraft = invoice.status === "draft";
  const isVmb = invoice.vat_scheme === "vmb";

  return (
    <div className="min-h-screen bg-[#F4F1EB] py-4 sm:py-10 print:bg-white print:py-0">
      <div className="mx-auto mb-6 flex max-w-[210mm] justify-end px-4 sm:px-0 print:hidden">
        <button
          onClick={() => window.print()}
          className="inline-flex items-center gap-2 rounded-xl bg-[#201C18] px-5 py-3 text-sm font-medium text-white hover:opacity-90"
        >
          <Printer size={16} />
          Skriv ut / spara som PDF
        </button>
      </div>

      <article className="mx-auto min-h-[297mm] max-w-[210mm] bg-white p-5 text-[13px] sm:p-[18mm] print:p-[18mm] leading-relaxed text-[#201C18] shadow-sm print:shadow-none">
        {isDraft && (
          <p className="mb-6 rounded-lg bg-amber-50 px-4 py-2 text-center font-medium text-amber-800">
            UTKAST – inte en giltig faktura
          </p>
        )}

        <header className="flex flex-wrap items-start justify-between gap-8 print:flex-nowrap">
          <div>
            <p className="text-2xl font-semibold">{company.name}</p>
            <p className="mt-1 text-[#6B665F]">
              {company.address}
              <br />
              {company.postal_code} {company.city}
            </p>
          </div>

          <div className="text-right">
            <p className="text-3xl font-semibold tracking-tight">
              {invoice.is_credit ? "Kreditfaktura" : "Faktura"}
            </p>
            <table className="mt-3 ml-auto text-left">
              <tbody>
                <tr>
                  <td className="pr-4 text-[#6B665F]">Fakturanummer</td>
                  <td className="font-medium">{invoice.invoice_number ?? "–"}</td>
                </tr>
                <tr>
                  <td className="pr-4 text-[#6B665F]">Fakturadatum</td>
                  <td>{invoice.invoice_date}</td>
                </tr>
                {invoice.is_credit && (
                  <tr>
                    <td className="pr-4 text-[#6B665F]">Krediterar faktura</td>
                    <td className="font-medium">{invoice.credit_for_number}</td>
                  </tr>
                )}
                <tr>
                  <td className="pr-4 text-[#6B665F]">Förfallodag</td>
                  <td className="font-medium">{invoice.due_date ?? "–"}</td>
                </tr>
                {invoice.your_reference && (
                  <tr>
                    <td className="pr-4 text-[#6B665F]">Er referens</td>
                    <td>{invoice.your_reference}</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </header>

        <section className="mt-12">
          <p className="text-xs uppercase tracking-wider text-[#6B665F]">Faktureras till</p>
          <p className="mt-1 font-medium">{customer?.name}</p>
          <p className="text-[#6B665F]">
            {customer?.address}
            {customer?.address && <br />}
            {customer?.postal_code} {customer?.city}
            {customer?.org_number && (
              <>
                <br />
                Org.nr {customer.org_number}
              </>
            )}
          </p>
        </section>

        <table className="mt-10 w-full">
          <thead>
            <tr className="border-b-2 border-[#201C18] text-left text-xs uppercase tracking-wider">
              <th className="py-2">Beskrivning</th>
              <th className="py-2 pl-3 text-right">Antal</th>
              <th className="py-2 pl-3 text-right">À-pris</th>
              {!isVmb && <th className="py-2 pl-3 text-right">Moms</th>}
              <th className="py-2 pl-3 text-right">Belopp</th>
            </tr>
          </thead>
          <tbody>
            {invoice.lines.map((line) => (
              <tr key={line.id} className="border-b border-[#EBE5DC]">
                <td className="py-2 pr-4">{line.description}</td>
                <td className="py-2 pl-3 text-right whitespace-nowrap">
                  {line.quantity.toLocaleString("sv-SE")} {line.unit}
                </td>
                <td className="py-2 pl-3 text-right whitespace-nowrap">{amount(line.unit_price)}</td>
                {!isVmb && <td className="py-2 pl-3 text-right">{line.vat_rate} %</td>}
                <td className="py-2 pl-3 text-right whitespace-nowrap">
                  {amount(Math.round(line.quantity * line.unit_price * 100) / 100)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>

        {isVmb && (
          <p className="mt-6 font-medium">Vinstmarginalbeskattning för begagnade varor</p>
        )}

        <section className="mt-6 ml-auto w-72">
          {!isVmb && (
            <div className="flex justify-between py-1">
              <span className="text-[#6B665F]">Summa exkl. moms</span>
              <span>{formatKr(invoice.net_amount)}</span>
            </div>
          )}

          {invoice.vat_breakdown.map((row) => (
            <div key={row.rate} className="flex justify-between py-1">
              <span className="text-[#6B665F]">
                Moms {row.rate} % på {amount(row.net)}
              </span>
              <span>{formatKr(row.vat)}</span>
            </div>
          ))}

          <div className="mt-2 flex justify-between border-t-2 border-[#201C18] pt-2 text-base font-semibold">
            <span>{invoice.is_credit ? "Krediterat belopp" : "Att betala"}</span>
            <span>{formatKr(invoice.total_amount)}</span>
          </div>
        </section>

        {!invoice.is_credit && (
          <section className="mt-10 rounded-lg bg-[#FAF8F4] p-4">
            <p className="font-medium">Betalningsinformation</p>
            <p className="mt-1 text-[#6B665F]">
              {company.bankgiro && <>Bankgiro {company.bankgiro} · </>}
              {company.iban && <>IBAN {company.iban} · </>}
              Ange fakturanummer {invoice.invoice_number ?? "–"} som referens.
            </p>
          </section>
        )}

        <footer className="mt-16 grid grid-cols-1 gap-6 sm:grid-cols-3 print:grid-cols-3 border-t border-[#EBE5DC] pt-4 text-[11px] text-[#6B665F]">
          <div>
            <p className="font-medium text-[#201C18]">{company.name}</p>
            <p>
              {company.address}, {company.postal_code} {company.city}
            </p>
            <p>Säte: {company.registered_office}</p>
          </div>
          <div>
            <p>Org.nr {company.org_number}</p>
            <p>Momsreg.nr {company.vat_number}</p>
            {company.f_tax && <p>Godkänd för F-skatt</p>}
          </div>
          <div>
            {company.email && <p>{company.email}</p>}
            {company.phone && <p>{company.phone}</p>}
          </div>
        </footer>
      </article>
    </div>
  );
}
