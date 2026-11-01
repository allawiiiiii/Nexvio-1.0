"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import Header from "@/components/layout/Header";
import Sidebar from "@/components/layout/Sidebar";
import InvoiceTable from "@/components/invoices/InvoiceTable";
import UploadButton from "@/components/ui/UploadButton";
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
  const router = useRouter();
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
    <div className="flex min-h-screen bg-[#FAF8F4]">
      <Sidebar />

      <main className="flex-1 p-10">
        <Header />

        <div className="mb-10 flex flex-wrap items-start justify-between gap-6">
          <div>
            <h1
              className="text-5xl text-[#201C18]"
              style={{ fontFamily: "var(--font-serif)" }}
            >
              Fakturor
            </h1>

            <p className="mt-2 text-[#6B665F]">
              Alla importerade leverantörsfakturor.
            </p>
          </div>

          <UploadButton<{ id: number }>
            endpoint="/invoices/upload"
            label="Ladda upp faktura"
            busyLabel="Nexvio läser fakturan..."
            onUploaded={(data) => router.push(`/invoices/${data.id}`)}
          />
        </div>

        <InvoiceTable invoices={invoices} />
      </main>
    </div>
  );
}
