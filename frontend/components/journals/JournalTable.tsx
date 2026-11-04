"use client";

import { Fragment, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { CheckCircle2, Clock3, FileText } from "lucide-react";

import { apiFetch, openFile } from "@/lib/api";
import { documentHref } from "@/lib/documents";

import type { JournalEntry, JournalListItem } from "./types";

type Filter = "all" | "draft" | "approved";

const filters: { value: Filter; label: string }[] = [
  { value: "all", label: "Alla" },
  { value: "draft", label: "Att granska" },
  { value: "approved", label: "Bokförda" },
];

type JournalTableProps = {
  journals: JournalListItem[];
  year: number;
  onYearChange: (year: number) => void;
};

function kindLabel(journal: JournalListItem) {
  if (journal.kind === "imported") return "Importerad";
  if (journal.kind === "sale") return "Försäljning";
  if (journal.kind === "manual") return "Manuell";
  if (journal.kind === "correction") return "Rättelse";
  if (journal.kind === "closing") return "Bokslut";

  if (journal.kind === "payment") {
    return journal.doc_type === "sales_invoice" ? "Inbetalning" : "Betalning";
  }

  return "Inköp";
}

export default function JournalTable({ journals, year, onYearChange }: JournalTableProps) {
  const router = useRouter();
  const [filter, setFilter] = useState<Filter>("all");
  const [expanded, setExpanded] = useState<number | null>(null);
  const [details, setDetails] = useState<Record<number, JournalEntry>>({});

  const filteredJournals = useMemo(
    () =>
      filter === "all"
        ? journals
        : journals.filter((journal) => journal.status === filter),
    [journals, filter],
  );

  const draftCount = journals.filter((j) => j.status === "draft").length;
  const currentYear = new Date().getFullYear();

  // Verifikationer med underlag öppnar underlaget; övriga (t.ex. importerade)
  // fälls ut och visar sina rader
  async function open(journal: JournalListItem) {
    if (journal.invoice_id !== null) {
      router.push(documentHref(journal.doc_type ?? undefined, journal.invoice_id));
      return;
    }

    if (expanded === journal.id) {
      setExpanded(null);
      return;
    }

    setExpanded(journal.id);

    if (!details[journal.id]) {
      const res = await apiFetch(`/journals/${journal.id}`);

      if (res?.ok) {
        const data: JournalEntry = await res.json();
        setDetails((current) => ({ ...current, [journal.id]: data }));
      }
    }
  }

  return (
    <div className="overflow-x-auto rounded-2xl border border-[#EFE9DF] bg-white shadow-sm">
      <div className="flex flex-col gap-4 border-b border-[#EFE9DF] px-6 py-6 lg:flex-row lg:items-center lg:justify-between">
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

        <div className="flex flex-wrap gap-3">
          <select
            value={year}
            onChange={(e) => onYearChange(Number(e.target.value))}
            className="rounded-2xl border border-[#EFE9DF] bg-white px-4 py-2 text-sm font-medium text-[#201C18] outline-none"
          >
            {Array.from({ length: 6 }, (_, i) => currentYear - i).map((y) => (
              <option key={y} value={y}>
                {y}
              </option>
            ))}
          </select>

          <div className="flex gap-1 rounded-2xl bg-[#FDFBF7] p-1 md:gap-2">
            {filters.map(({ value, label }) => (
              <button
                key={value}
                onClick={() => setFilter(value)}
                className={`rounded-xl px-3 py-2 text-sm font-medium transition md:px-4 ${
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
      </div>

      <table className="stack-table w-full">
        <thead>
          <tr className="border-b border-[#EFE9DF] text-left text-sm text-[#6B665F]">
            <th className="px-6 py-4 font-medium">Ver.nr</th>
            <th className="px-6 py-4 font-medium">Datum</th>
            <th className="px-6 py-4 font-medium">Typ</th>
            <th className="px-6 py-4 font-medium">Motpart / text</th>
            <th className="px-6 py-4 font-medium">Belopp</th>
            <th className="px-6 py-4 font-medium">Status</th>
          </tr>
        </thead>

        <tbody>
          {filteredJournals.length === 0 ? (
            <tr>
              <td colSpan={6} className="px-6 py-10 text-center text-[#6B665F]">
                Inga verifikationer för {year}.
              </td>
            </tr>
          ) : (
            filteredJournals.map((journal) => (
              <Fragment key={journal.id}>
                <tr
                  onClick={() => open(journal)}
                  className="cursor-pointer border-b border-[#F4F1EB] transition hover:bg-[#FCFBF8]"
                >
                  <td className="px-6 py-5 font-medium text-[#201C18]">
                    {journal.verification_number !== null
                      ? `${journal.series}${journal.verification_number}`
                      : "–"}
                  </td>

                  <td className="px-6 py-5 text-[#6B665F]">{journal.date ?? "-"}</td>

                  <td className="stack-hide px-6 py-5 text-[#6B665F]">{kindLabel(journal)}</td>

                  <td className="stack-main max-w-xs truncate px-6 py-5 font-medium text-[#201C18]">
                    {journal.supplier || "–"}
                    {journal.invoice_number && (
                      <span className="ml-2 text-sm font-normal text-[#6B665F]">
                        #{journal.invoice_number}
                      </span>
                    )}
                  </td>

                  <td className="stack-amount px-6 py-5 font-medium text-[#201C18]">
                    {journal.total.toLocaleString("sv-SE")} kr
                  </td>

                  <td className="stack-full px-6 py-5">
                    {journal.corrected_by_id !== null ? (
                      <span className="inline-flex items-center gap-2 rounded-full bg-[#F4F1EB] px-3 py-1 text-sm font-medium text-[#6B665F]">
                        Rättad
                      </span>
                    ) : journal.status === "approved" ? (
                      <span className="inline-flex items-center gap-2 rounded-full bg-green-50 px-3 py-1 text-sm font-medium text-green-700">
                        <CheckCircle2 size={16} />
                        {journal.auto_booked ? "Bokförd automatiskt" : "Bokförd"}
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-2 rounded-full bg-amber-50 px-3 py-1 text-sm font-medium text-amber-700">
                        <Clock3 size={16} />
                        Att granska
                      </span>
                    )}
                  </td>
                </tr>

                {expanded === journal.id && (
                  <tr className="border-b border-[#F4F1EB] bg-[#FCFBF8]">
                    <td colSpan={6} className="px-6 py-4">
                      {details[journal.id]?.has_file && (
                        <button
                          onClick={() => openFile(`/journals/${journal.id}/file`)}
                          className="mb-3 inline-flex items-center gap-2 rounded-lg border border-[#EFE9DF] bg-white px-3 py-2 text-sm font-medium text-[#201C18] hover:bg-[#FDFBF7]"
                        >
                          <FileText size={16} />
                          Visa underlag
                        </button>
                      )}

                      {journal.status === "approved" &&
                        journal.kind !== "correction" &&
                        journal.corrected_by_id === null && (
                          <Link
                            href={`/journals/new?correct=${journal.id}`}
                            className="mb-3 ml-2 inline-flex items-center rounded-lg border border-[#EFE9DF] bg-white px-3 py-2 text-sm font-medium text-[#201C18] hover:bg-[#FDFBF7]"
                          >
                            Rätta
                          </Link>
                        )}

                      {details[journal.id] ? (
                        <table className="w-full text-sm">
                          <tbody>
                            {details[journal.id].lines.map((line) => (
                              <tr key={line.id}>
                                <td className="w-14 py-1 font-medium text-[#201C18] md:w-20">{line.account}</td>
                                <td className="py-1 text-[#6B665F]">{line.description}</td>
                                <td className="w-20 py-1 text-right text-[#201C18] md:w-32">
                                  {line.debit ? line.debit.toLocaleString("sv-SE") : ""}
                                </td>
                                <td className="w-20 py-1 text-right text-[#201C18] md:w-32">
                                  {line.credit ? line.credit.toLocaleString("sv-SE") : ""}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      ) : (
                        <p className="text-sm text-[#6B665F]">Laddar...</p>
                      )}
                    </td>
                  </tr>
                )}
              </Fragment>
            ))
          )}
        </tbody>
      </table>
    </div>
  );
}
