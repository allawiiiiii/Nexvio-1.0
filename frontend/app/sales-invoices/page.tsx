"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Plus } from "lucide-react";

import Header from "@/components/layout/Header";
import Sidebar from "@/components/layout/Sidebar";
import { type SalesInvoiceListItem, formatKr, invoiceState } from "@/components/sales/types";
import { apiFetch } from "@/lib/api";

export default function SalesInvoicesPage() {
  const router = useRouter();
  const [invoices, setInvoices] = useState<SalesInvoiceListItem[]>([]);

  useEffect(() => {
    async function load() {
      try {
        const res = await apiFetch("/sales-invoices/");

        if (!res) {
          return;
        }

        if (!res.ok) {
          throw new Error("Failed to fetch sales invoices");
        }

        setInvoices(await res.json());
      } catch (error) {
        console.error("Sales invoice fetch failed:", error);
      }
    }

    load();
  }, []);

  const outstanding = invoices
    .filter((invoice) => invoice.status === "booked" && !invoice.paid)
    .reduce((sum, invoice) => sum + invoice.total_amount, 0);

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
              Kundfakturor
            </h1>

            <p className="mt-2 text-[#6B665F]">
              {outstanding > 0
                ? `${formatKr(outstanding)} väntar på betalning från kunder.`
                : "Fakturor du skickar till dina kunder."}
            </p>
          </div>

          <Link
            href="/sales-invoices/new"
            className="inline-flex items-center gap-2 rounded-2xl bg-[#201C18] px-5 py-3 text-sm font-medium text-white transition hover:opacity-90"
          >
            <Plus size={16} />
            Ny faktura
          </Link>
        </div>

        <div className="overflow-x-auto rounded-3xl border border-[#EBE5DC] bg-white shadow-sm">
          <table className="stack-table w-full">
            <thead>
              <tr className="border-b border-[#EBE5DC] text-left text-sm text-[#6B665F]">
                <th className="px-6 py-4 font-medium">Nr</th>
                <th className="px-6 py-4 font-medium">Kund</th>
                <th className="px-6 py-4 font-medium">Fakturadatum</th>
                <th className="px-6 py-4 font-medium">Förfaller</th>
                <th className="px-6 py-4 font-medium">Belopp</th>
                <th className="px-6 py-4 font-medium">Status</th>
              </tr>
            </thead>

            <tbody>
              {invoices.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-6 py-10 text-center text-[#6B665F]">
                    Inga kundfakturor ännu. Skapa din första med &quot;Ny faktura&quot;.
                  </td>
                </tr>
              ) : (
                invoices.map((invoice) => {
                  const state = invoiceState(invoice);

                  return (
                    <tr
                      key={invoice.id}
                      onClick={() => router.push(`/sales-invoices/${invoice.id}`)}
                      className="cursor-pointer border-b border-[#F4F1EB] transition hover:bg-[#FCFBF8]"
                    >
                      <td className="px-6 py-5 font-medium text-[#201C18]">
                        {invoice.invoice_number ?? "–"}
                      </td>
                      <td className="stack-main px-6 py-5 font-medium text-[#201C18]">
                        {invoice.customer_name ?? "Ingen kund vald"}
                      </td>
                      <td className="stack-hide px-6 py-5 text-[#6B665F]">{invoice.invoice_date ?? "-"}</td>
                      <td className="px-6 py-5 text-[#6B665F]">{invoice.due_date ?? "-"}</td>
                      <td className="stack-amount px-6 py-5 font-medium text-[#201C18]">
                        {formatKr(invoice.total_amount)}
                      </td>
                      <td className="stack-full px-6 py-5">
                        <span className={`rounded-full px-3 py-1 text-sm font-medium ${state.className}`}>
                          {state.label}
                        </span>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </main>
    </div>
  );
}
