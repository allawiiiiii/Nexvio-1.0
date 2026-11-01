import { FileText, Clock3, Percent, Wallet } from "lucide-react";

import { type Dashboard, formatKr } from "./types";

export default function StatsCards({ dashboard }: { dashboard: Dashboard | null }) {
  const vat = dashboard?.vat_quarter_net ?? 0;

  return (
    <div className="mb-10 grid grid-cols-1 gap-6 lg:grid-cols-4">
      <StatCard
        ikon={<FileText size={20} />}
        titel="Fakturor"
        värde={dashboard?.invoices_total ?? "–"}
        detalj={dashboard ? `${dashboard.invoices_paid} betalda` : undefined}
      />

      <StatCard
        ikon={<Wallet size={20} />}
        titel="Obetalt"
        värde={dashboard ? formatKr(dashboard.unpaid_amount) : "–"}
        detalj={dashboard ? `${dashboard.invoices_unpaid} fakturor` : undefined}
      />

      <StatCard
        ikon={<Clock3 size={20} />}
        titel="Att bokföra"
        värde={dashboard?.journal_drafts ?? "–"}
        detalj="förslag väntar"
      />

      <StatCard
        ikon={<Percent size={20} />}
        titel="Moms detta kvartal"
        värde={dashboard ? formatKr(Math.abs(vat)) : "–"}
        detalj={vat > 0 ? "att betala" : vat < 0 ? "att få tillbaka" : "inget att redovisa"}
      />
    </div>
  );
}

function StatCard({
  ikon,
  titel,
  värde,
  detalj,
}: {
  ikon: React.ReactNode;
  titel: string;
  värde: React.ReactNode;
  detalj?: string;
}) {
  return (
    <div className="rounded-3xl border border-[#EBE5DC] bg-white p-6 shadow-sm transition hover:-translate-y-1 hover:shadow-md">
      <div className="mb-5 flex h-11 w-11 items-center justify-center rounded-2xl bg-[#F4F1EB] text-[#201C18]">
        {ikon}
      </div>

      <p className="text-sm text-[#6B665F]">{titel}</p>

      <h2 className="mt-2 text-3xl font-semibold text-[#201C18]">{värde}</h2>

      {detalj && <p className="mt-1 text-sm text-[#6B665F]">{detalj}</p>}
    </div>
  );
}
