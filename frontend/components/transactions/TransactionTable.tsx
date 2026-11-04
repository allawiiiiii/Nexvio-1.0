"use client";

import Link from "next/link";

import { documentHref } from "@/lib/documents";

export type Transaction = {
  id: number;
  date: string;
  description: string;
  amount: number;
  balance: number | null;
  currency: string;
  status: string;
  matched_invoice_id: number | null;
};

export type InvoiceOption = {
  id: number;
  supplier: string;
  invoice_number: string | null;
  total_amount: number;
  paid: boolean;
  doc_type: "invoice" | "receipt" | "sales_invoice";
};

type Props = {
  transactions: Transaction[];
  invoices: InvoiceOption[];
  busyId: number | null;
  onMatch: (transactionId: number, invoiceId: number) => void;
  onUnmatch: (transactionId: number) => void;
};

export default function TransactionTable({
  transactions,
  invoices,
  busyId,
  onMatch,
  onUnmatch,
}: Props) {
  const formatAmount = (amount: number) =>
    new Intl.NumberFormat("sv-SE", {
      style: "currency",
      currency: "SEK",
    }).format(amount);

  const formatDate = (date: string) =>
    new Date(date).toLocaleDateString("sv-SE");

  const invoiceById = new Map(invoices.map((invoice) => [invoice.id, invoice]));

  // Kvitton som redan har en banktransaktion kopplad
  const linkedIds = new Set(
    transactions
      .map((transaction) => transaction.matched_invoice_id)
      .filter((id): id is number => id !== null),
  );

  // Utbetalningar: obetalda leverantörsfakturor och okopplade kvitton.
  // Inbetalningar: obetalda kundfakturor. Beloppet måste stämma.
  const candidatesFor = (transaction: Transaction) =>
    invoices.filter((invoice) => {
      const incoming = invoice.doc_type === "sales_invoice";

      if (incoming !== transaction.amount > 0) return false;

      const open = invoice.doc_type === "receipt" ? !linkedIds.has(invoice.id) : !invoice.paid;

      return open && Math.abs(Math.abs(transaction.amount) - invoice.total_amount) <= 0.01;
    });

  return (
    <div className="overflow-x-auto rounded-2xl border border-[#EFE9DF] bg-white shadow-sm">
      <table className="stack-table min-w-full">
        <thead className="border-b border-[#EFE9DF] bg-[#F8F5F0]">
          <tr>
            <th className="px-6 py-4 text-left text-sm font-semibold text-[#6B665F]">
              Datum
            </th>

            <th className="px-6 py-4 text-left text-sm font-semibold text-[#6B665F]">
              Beskrivning
            </th>

            <th className="px-6 py-4 text-right text-sm font-semibold text-[#6B665F]">
              Belopp
            </th>

            <th className="px-6 py-4 text-right text-sm font-semibold text-[#6B665F]">
              Saldo
            </th>

            <th className="px-6 py-4 text-left text-sm font-semibold text-[#6B665F]">
              Faktura
            </th>
          </tr>
        </thead>

        <tbody>
          {transactions.length === 0 && (
            <tr>
              <td colSpan={5} className="px-6 py-10 text-center text-[#6B665F]">
                Inga transaktioner ännu. Importera ett kontoutdrag för att komma igång.
              </td>
            </tr>
          )}

          {transactions.map((transaction) => {
            const matched =
              transaction.matched_invoice_id !== null
                ? invoiceById.get(transaction.matched_invoice_id)
                : undefined;

            const candidates =
              transaction.status === "unmatched" ? candidatesFor(transaction) : [];

            const busy = busyId === transaction.id;

            return (
              <tr
                key={transaction.id}
                className="border-b border-[#F2EEE8] transition hover:bg-[#FDFBF7]"
              >
                <td className="px-6 py-4">{formatDate(transaction.date)}</td>

                <td className="stack-main px-6 py-4 max-w-[16rem] truncate xl:max-w-md">
                  {transaction.description}
                </td>

                <td
                  className={`stack-amount px-6 py-4 text-right font-medium ${
                    transaction.amount < 0 ? "text-red-600" : "text-green-600"
                  }`}
                >
                  {formatAmount(transaction.amount)}
                </td>

                <td className="px-6 py-4 text-right">
                  {transaction.balance === null ? "–" : formatAmount(transaction.balance)}
                </td>

                <td className="stack-full px-6 py-4 text-sm">
                  {transaction.status === "matched" ? (
                    <div className="flex flex-wrap items-center gap-3">
                      <span className="rounded-full bg-green-100 px-3 py-1 text-xs font-semibold text-green-700">
                        Matchad
                      </span>

                      {transaction.matched_invoice_id !== null && (
                        <Link
                          href={documentHref(matched?.doc_type, transaction.matched_invoice_id)}
                          className="font-medium text-[#201C18] underline-offset-4 hover:underline"
                        >
                          {matched?.supplier ?? `Faktura ${transaction.matched_invoice_id}`}
                        </Link>
                      )}

                      <button
                        onClick={() => onUnmatch(transaction.id)}
                        disabled={busy}
                        className="text-[#6B665F] transition hover:text-red-600 disabled:opacity-50"
                      >
                        Koppla bort
                      </button>
                    </div>
                  ) : candidates.length > 0 ? (
                    <select
                      defaultValue=""
                      disabled={busy}
                      onChange={(e) => onMatch(transaction.id, Number(e.target.value))}
                      className="w-full rounded-xl border border-[#EFE9DF] bg-white px-3 py-2 text-sm text-[#201C18] outline-none focus:border-[#201C18] lg:w-56"
                    >
                      <option value="" disabled>
                        Matcha mot faktura eller kvitto…
                      </option>

                      {candidates.map((invoice) => (
                        <option key={invoice.id} value={invoice.id}>
                          {invoice.doc_type === "receipt"
                            ? "Kvitto: "
                            : invoice.doc_type === "sales_invoice"
                              ? "Kundfaktura: "
                              : ""}
                          {invoice.supplier}
                          {invoice.invoice_number ? ` #${invoice.invoice_number}` : ""}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <span className="text-[#6B665F]">–</span>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
