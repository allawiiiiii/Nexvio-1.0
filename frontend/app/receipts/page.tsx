"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { CheckCircle2, Clock3 } from "lucide-react";

import Header from "@/components/layout/Header";
import Sidebar from "@/components/layout/Sidebar";
import UploadButton from "@/components/ui/UploadButton";
import { apiFetch } from "@/lib/api";

type Receipt = {
  id: number;
  supplier: string;
  invoice_date: string | null;
  total_amount: number;
  vat_amount: number;
  status: string;
};

export default function ReceiptsPage() {
  const router = useRouter();
  const [receipts, setReceipts] = useState<Receipt[]>([]);

  useEffect(() => {
    async function loadReceipts() {
      try {
        const res = await apiFetch("/receipts/");

        if (!res) {
          return;
        }

        if (!res.ok) {
          throw new Error("Failed to fetch receipts");
        }

        setReceipts(await res.json());
      } catch (error) {
        console.error("Receipt fetch failed:", error);
      }
    }

    loadReceipts();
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
              Kvitton
            </h1>

            <p className="mt-2 text-[#6B665F]">
              Inköp som redan är betalda med företagets kort eller konto.
            </p>
          </div>

          <UploadButton<{ id: number }>
            endpoint="/receipts/upload"
            label="Ladda upp kvitto"
            busyLabel="Nexvio läser kvittot..."
            accept="application/pdf,image/jpeg,image/png,image/webp"
            onUploaded={(data) => router.push(`/invoices/${data.id}`)}
          />
        </div>

        <div className="overflow-hidden rounded-3xl border border-[#EBE5DC] bg-white shadow-sm">
          <table className="w-full">
            <thead>
              <tr className="border-b border-[#EBE5DC] text-left text-sm text-[#6B665F]">
                <th className="px-6 py-4 font-medium">Butik</th>
                <th className="px-6 py-4 font-medium">Datum</th>
                <th className="px-6 py-4 font-medium">Belopp</th>
                <th className="px-6 py-4 font-medium">Moms</th>
                <th className="px-6 py-4 font-medium">Status</th>
              </tr>
            </thead>

            <tbody>
              {receipts.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-6 py-10 text-center text-[#6B665F]">
                    Inga kvitton ännu. Ladda upp ett foto eller en PDF av ett kvitto.
                  </td>
                </tr>
              ) : (
                receipts.map((receipt) => (
                  <tr
                    key={receipt.id}
                    onClick={() => router.push(`/invoices/${receipt.id}`)}
                    className="cursor-pointer border-b border-[#F4F1EB] transition hover:bg-[#FCFBF8]"
                  >
                    <td className="px-6 py-5 font-medium text-[#201C18]">
                      {receipt.supplier}
                    </td>

                    <td className="px-6 py-5 text-[#6B665F]">
                      {receipt.invoice_date?.slice(0, 10) ?? "-"}
                    </td>

                    <td className="px-6 py-5 font-medium text-[#201C18]">
                      {receipt.total_amount.toLocaleString("sv-SE")} kr
                    </td>

                    <td className="px-6 py-5 text-[#6B665F]">
                      {receipt.vat_amount.toLocaleString("sv-SE")} kr
                    </td>

                    <td className="px-6 py-5">
                      {receipt.status === "approved" ? (
                        <span className="inline-flex items-center gap-2 rounded-full bg-green-50 px-3 py-1 text-sm font-medium text-green-700">
                          <CheckCircle2 size={16} />
                          Godkänt
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-2 rounded-full bg-amber-50 px-3 py-1 text-sm font-medium text-amber-700">
                          <Clock3 size={16} />
                          Behöver granskas
                        </span>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </main>
    </div>
  );
}
