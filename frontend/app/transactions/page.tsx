"use client";

import { useCallback, useEffect, useState } from "react";

import Header from "@/components/layout/Header";
import Sidebar from "@/components/layout/Sidebar";
import TransactionTable, {
  type InvoiceOption,
  type Transaction,
} from "@/components/transactions/TransactionTable";
import UploadButton from "@/components/ui/UploadButton";
import { apiFetch } from "@/lib/api";

type Notice = {
  kind: "success" | "error";
  text: string;
};

export default function TransactionsPage() {
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [invoices, setInvoices] = useState<InvoiceOption[]>([]);
  const [notice, setNotice] = useState<Notice | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);

  const loadData = useCallback(async () => {
    try {
      const [transactionsRes, invoicesRes, receiptsRes] = await Promise.all([
        apiFetch("/transactions/"),
        apiFetch("/invoices/"),
        apiFetch("/receipts/"),
      ]);

      if (!transactionsRes || !invoicesRes || !receiptsRes) {
        return;
      }

      if (!transactionsRes.ok || !invoicesRes.ok || !receiptsRes.ok) {
        throw new Error("Failed to fetch transactions");
      }

      setTransactions(await transactionsRes.json());
      setInvoices([...(await invoicesRes.json()), ...(await receiptsRes.json())]);
    } catch (error) {
      console.error("Transaction fetch failed:", error);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  async function changeMatch(
    transactionId: number,
    path: string,
    body: object | undefined,
    successText: string,
  ) {
    setBusyId(transactionId);
    setNotice(null);

    try {
      const res = await apiFetch(`/transactions/${transactionId}${path}`, {
        method: "POST",
        headers: body ? { "Content-Type": "application/json" } : undefined,
        body: body ? JSON.stringify(body) : undefined,
      });

      if (!res) {
        return;
      }

      if (!res.ok) {
        const data = await res.json().catch(() => null);
        setNotice({ kind: "error", text: data?.detail ?? "Något gick fel." });
        return;
      }

      setNotice({ kind: "success", text: successText });
      await loadData();
    } finally {
      setBusyId(null);
    }
  }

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
              Transaktioner
            </h1>

            <p className="mt-2 text-[#6B665F]">
              Alla importerade banktransaktioner.
            </p>
          </div>

          <UploadButton<{ message: string }>
            endpoint="/statements/upload"
            label="Importera kontoutdrag"
            busyLabel="Importerar..."
            onUploaded={(data) => {
              setNotice({ kind: "success", text: data.message });
              loadData();
            }}
          />
        </div>

        {notice && (
          <p
            className={`mb-6 rounded-2xl border px-5 py-4 text-sm ${
              notice.kind === "success"
                ? "border-green-100 bg-green-50 text-green-800"
                : "border-red-100 bg-red-50 text-red-700"
            }`}
          >
            {notice.text}
          </p>
        )}

        <TransactionTable
          transactions={transactions}
          invoices={invoices}
          busyId={busyId}
          onMatch={(transactionId, invoiceId) =>
            changeMatch(
              transactionId,
              "/match",
              { invoice_id: invoiceId },
              "Transaktionen matchades. Ett betalningsförslag väntar under Bokföring.",
            )
          }
          onUnmatch={(transactionId) =>
            changeMatch(
              transactionId,
              "/unmatch",
              undefined,
              "Matchningen togs bort och fakturan är markerad som obetald.",
            )
          }
        />
      </main>
    </div>
  );
}
