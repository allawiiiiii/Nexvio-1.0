"use client";

import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { CheckCircle2, Clock3 } from "lucide-react";

import { documentHref } from "@/lib/documents";

import type { JournalListItem } from "./types";

type Filter = "all" | "draft" | "approved";

const filters: { value: Filter; label: string }[] = [
  { value: "all", label: "Alla" },
  { value: "draft", label: "Att granska" },
  { value: "approved", label: "Bokförda" },
];

type JournalTableProps = {
  journals: JournalListItem[];
};

export default function JournalTable({ journals }: JournalTableProps) {
  const router = useRouter();
  const [filter, setFilter] = useState<Filter>("all");

  const filteredJournals = useMemo(
    () =>
      filter === "all"
        ? journals
        : journals.filter((journal) => journal.status === filter),
    [journals, filter],
  );

  const draftCount = journals.filter((j) => j.status === "draft").length;

  return (
    <div className="overflow-hidden rounded-3xl border border-[#EBE5DC] bg-white shadow-sm">
      <div className="flex flex-col gap-4 border-b border-[#EBE5DC] px-6 py-6 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <h2
            className="text-2xl text-[#201C18]"
            style={{ fontFamily: "var(--font-serif)" }}
          >
            Verifikationer
          </h2>

          <p className="mt-1 text-sm text-[#6B665F]">
            {draftCount > 0
              ? `${draftCount} förslag väntar på ditt godkännande.`
              : "Alla förslag är granskade."}
          </p>
        </div>

        <div className="flex gap-2 rounded-2xl bg-[#FAF8F4] p-1">
          {filters.map(({ value, label }) => (
            <button
              key={value}
              onClick={() => setFilter(value)}
              className={`rounded-xl px-4 py-2 text-sm font-medium transition ${
                filter === value
                  ? "bg-white text-[#201C18] shadow-sm"
                  : "text-[#6B665F] hover:text-[#201C18]"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      <table className="w-full">
        <thead>
          <tr className="border-b border-[#EBE5DC] text-left text-sm text-[#6B665F]">
            <th className="px-6 py-4 font-medium">Ver.nr</th>
            <th className="px-6 py-4 font-medium">Typ</th>
            <th className="px-6 py-4 font-medium">Motpart</th>
            <th className="px-6 py-4 font-medium">Fakturadatum</th>
            <th className="px-6 py-4 font-medium">Belopp</th>
            <th className="px-6 py-4 font-medium">Status</th>
          </tr>
        </thead>

        <tbody>
          {filteredJournals.length === 0 ? (
            <tr>
              <td colSpan={6} className="px-6 py-10 text-center text-[#6B665F]">
                Inga verifikationer att visa.
              </td>
            </tr>
          ) : (
            filteredJournals.map((journal) => (
              <tr
                key={journal.id}
                onClick={() => router.push(documentHref(journal.doc_type, journal.invoice_id))}
                className="cursor-pointer border-b border-[#F4F1EB] transition hover:bg-[#FCFBF8]"
              >
                <td className="px-6 py-5 font-medium text-[#201C18]">
                  {journal.verification_number ?? "–"}
                </td>

                <td className="px-6 py-5 text-[#6B665F]">
                  {journal.kind === "payment"
                    ? journal.doc_type === "sales_invoice"
                      ? "Inbetalning"
                      : "Betalning"
                    : journal.kind === "sale"
                      ? "Försäljning"
                      : "Inköp"}
                </td>

                <td className="px-6 py-5 font-medium text-[#201C18]">
                  {journal.supplier}
                  {journal.invoice_number && (
                    <span className="ml-2 text-sm font-normal text-[#6B665F]">
                      #{journal.invoice_number}
                    </span>
                  )}
                </td>

                <td className="px-6 py-5 text-[#6B665F]">
                  {journal.invoice_date ? journal.invoice_date.slice(0, 10) : "-"}
                </td>

                <td className="px-6 py-5 font-medium text-[#201C18]">
                  {journal.total.toLocaleString("sv-SE")} kr
                </td>

                <td className="px-6 py-5">
                  {journal.status === "approved" ? (
                    <span className="inline-flex items-center gap-2 rounded-full bg-green-50 px-3 py-1 text-sm font-medium text-green-700">
                      <CheckCircle2 size={16} />
                      Bokförd
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-2 rounded-full bg-amber-50 px-3 py-1 text-sm font-medium text-amber-700">
                      <Clock3 size={16} />
                      Att granska
                    </span>
                  )}
                </td>
              </tr>
            ))
          )}
        </tbody>
      </table>
    </div>
  );
}
