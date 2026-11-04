"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight } from "lucide-react";

type Invoice = {
  id: number;
  supplier: string;
  invoice_number: string | null;
  total_amount: number;
  invoice_date?: string;
  status: string;
};

const AVATAR_COLORS = ["bg-[#F8F0E3] text-[#8A5A1E]", "bg-[#EAF3EC] text-[#2F6B45]", "bg-[#EEF1F6] text-[#46597A]", "bg-[#F4EDF3] text-[#75507A]"];

function avatarColor(name: string) {
  const sum = [...name].reduce((total, char) => total + char.charCodeAt(0), 0);

  return AVATAR_COLORS[sum % AVATAR_COLORS.length];
}

export default function RecentInvoices({ invoices }: { invoices: Invoice[] }) {
  const router = useRouter();
  const recent = [...invoices]
    .sort((a, b) => (b.invoice_date ?? "").localeCompare(a.invoice_date ?? "") || b.id - a.id)
    .slice(0, 5);

  return (
    <section className="overflow-x-auto rounded-2xl border border-[#EFE9DF] bg-white shadow-sm">
      <div className="flex items-center justify-between gap-4 px-6 py-5">
        <h2 className="text-xl text-[#201C18]" style={{ fontFamily: "var(--font-serif)" }}>
          Senaste fakturorna
        </h2>

        <Link
          href="/invoices"
          className="whitespace-nowrap rounded-lg border border-[#EFE9DF] bg-[#FDFBF7] px-3 py-2 text-sm font-medium text-[#201C18] hover:bg-[#F8F0E3]"
        >
          Visa alla fakturor
        </Link>
      </div>

      <table className="stack-table w-full text-sm">
        <thead>
          <tr className="border-y border-[#EFE9DF] bg-[#FDFBF7] text-left text-[#6B665F]">
            <th className="px-4 py-3 font-normal">Leverantör</th>
            <th className="px-4 py-3 font-normal">Fakturanummer</th>
            <th className="px-4 py-3 font-normal">Datum</th>
            <th className="px-4 py-3 font-normal">Belopp</th>
            <th className="px-4 py-3 font-normal">Status</th>
          </tr>
        </thead>

        <tbody>
          {recent.length === 0 ? (
            <tr>
              <td colSpan={5} className="px-6 py-10 text-center text-[#6B665F]">
                Inga fakturor ännu. Ladda upp din första.
              </td>
            </tr>
          ) : (
            recent.map((invoice) => (
              <tr
                key={invoice.id}
                onClick={() => router.push(`/invoices/${invoice.id}`)}
                className="cursor-pointer border-b border-[#F4F0E8] transition hover:bg-[#FDFBF7]"
              >
                <td className="stack-main px-4 py-4 text-[#201C18]">
                  <span className="flex items-center gap-3">
                    <span className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-xs font-semibold ${avatarColor(invoice.supplier)}`}>
                      {invoice.supplier.charAt(0).toUpperCase()}
                    </span>
                    {invoice.supplier}
                  </span>
                </td>
                <td className="stack-hide px-4 py-4 text-[#201C18]">{invoice.invoice_number ?? "–"}</td>
                <td className="whitespace-nowrap px-4 py-4 text-[#6B665F]">{invoice.invoice_date?.slice(0, 10) ?? "–"}</td>
                <td className="stack-amount whitespace-nowrap px-4 py-4 text-[#201C18]">
                  {invoice.total_amount.toLocaleString("sv-SE", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} kr
                </td>
                <td className="px-4 py-4">
                  <span
                    className={`whitespace-nowrap rounded-md px-2 py-1 text-xs font-medium ${
                      invoice.status === "approved" ? "bg-[#EAF3EC] text-[#2F6B45]" : "bg-[#FBF1DE] text-[#8A5A1E]"
                    }`}
                  >
                    {invoice.status === "approved" ? "Godkänd" : "Under granskning"}
                  </span>
                </td>
              </tr>
            ))
          )}
        </tbody>
      </table>

      <Link href="/invoices" className="inline-flex items-center gap-2 px-6 py-4 text-sm font-medium text-[#8A5A1E] hover:underline">
        Visa alla fakturor
        <ArrowRight size={16} />
      </Link>
    </section>
  );
}
