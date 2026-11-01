import Link from "next/link";
import { ArrowLeft } from "lucide-react";

type InvoiceHeaderProps = {
  supplier: string;
  status: string;
  paid: boolean;
  paidDate: string | null;
};

export default function InvoiceHeader({
  supplier,
  status,
  paid,
  paidDate,
}: InvoiceHeaderProps) {
  const approved = status === "approved";

  return (
    <header className="mb-8">
      <Link
        href="/invoices"
        className="mb-6 inline-flex items-center gap-2 text-sm text-[#6B665F] transition-colors hover:text-[#201C18]"
      >
        <ArrowLeft size={18} />
        Tillbaka till fakturor
      </Link>

      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1
          className="text-4xl text-[#201C18]"
          style={{ fontFamily: "var(--font-serif)" }}
        >
          {supplier}
        </h1>

        <div className="flex gap-2">
          <span
            className={`rounded-full px-4 py-2 text-sm font-medium ${
              approved
                ? "bg-green-50 text-green-700"
                : "bg-amber-50 text-amber-700"
            }`}
          >
            {approved ? "Godkänd" : "Behöver granskas"}
          </span>

          <span
            className={`rounded-full px-4 py-2 text-sm font-medium ${
              paid ? "bg-green-50 text-green-700" : "bg-[#F4F1EB] text-[#6B665F]"
            }`}
          >
            {paid ? `Betald ${paidDate?.slice(0, 10) ?? ""}` : "Obetald"}
          </span>
        </div>
      </div>
    </header>
  );
}
