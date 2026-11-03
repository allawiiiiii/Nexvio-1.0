"use client";

import { useEffect, useState } from "react";

import Header from "@/components/layout/Header";
import Sidebar from "@/components/layout/Sidebar";
import InvoiceTable from "@/components/invoices/InvoiceTable";
import BatchUpload from "@/components/ui/BatchUpload";
import { apiFetch } from "@/lib/api";

type Invoice = {
  id: number;
  supplier: string;
  invoice_number: string | null;
  total_amount: number;
  invoice_date?: string;
  status: string;
};

export default function InvoicesPage() {
  const [invoices, setInvoices] = useState<Invoice[]>([]);

  useEffect(() => {
    async function loadInvoices() {
      try {
        const res = await apiFetch("/invoices/");

        if (!res) {
          return;
        }

        if (!res.ok) {
          throw new Error("Failed to fetch invoices");
        }

        const data = await res.json();
        setInvoices(data);
      } catch (error) {
        console.error("Invoice fetch failed:", error);
      }
    }

    loadInvoices();
  }, []);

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
              Fakturor
            </h1>

            <p className="mt-2 text-[#6B665F]">
              Alla importerade leverantörsfakturor.
            </p>
          </div>

          <BatchUpload docType="invoice" label="Ladda upp fakturor" />
        </div>

        <InvoiceTable invoices={invoices} />
      </main>
    </div>
  );
}
