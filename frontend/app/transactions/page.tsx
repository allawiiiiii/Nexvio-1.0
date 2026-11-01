"use client";

import { useCallback, useEffect, useState } from "react";

import Header from "@/components/layout/Header";
import Sidebar from "@/components/layout/Sidebar";
import TransactionTable from "@/components/transactions/TransactionTable";
import UploadButton from "@/components/ui/UploadButton";
import { apiFetch } from "@/lib/api";

type Transaction = {
  id: number;
  date: string;
  description: string;
  amount: number;
  balance: number;
  currency: string;
  status: string;
  matched_invoice_id: number | null;
};

export default function TransactionsPage() {
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [message, setMessage] = useState<string | null>(null);

  const loadTransactions = useCallback(async () => {
    try {
      const res = await apiFetch("/transactions/");

      if (!res) {
        return;
      }

      if (!res.ok) {
        throw new Error("Failed to fetch transactions");
      }

      setTransactions(await res.json());
    } catch (error) {
      console.error("Transaction fetch failed:", error);
    }
  }, []);

  useEffect(() => {
    loadTransactions();
  }, [loadTransactions]);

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
              setMessage(data.message);
              loadTransactions();
            }}
          />
        </div>

        {message && (
          <p className="mb-6 rounded-2xl border border-green-100 bg-green-50 px-5 py-4 text-sm text-green-800">
            {message}
          </p>
        )}

        <TransactionTable transactions={transactions} />
      </main>
    </div>
  );
}
