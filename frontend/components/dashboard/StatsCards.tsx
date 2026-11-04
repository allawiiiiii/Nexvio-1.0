import { ArrowDown, ArrowUp, Check, FileText, TrendingUp, Wallet } from "lucide-react";

import { type Dashboard, formatKr } from "./types";

function Change({ text, direction, good }: { text: string; direction: "up" | "down" | "none"; good?: boolean }) {
  const color = good === undefined ? "text-[#6B665F]" : good ? "text-[#2F6B45]" : "text-[#B3402E]";

  return (
    <p className="mt-2 flex items-center gap-1 text-sm text-[#6B665F]">
      {direction === "up" && <ArrowUp size={14} className={color} />}
      {direction === "down" && <ArrowDown size={14} className={color} />}
      {text}
    </p>
  );
}

export default function StatsCards({ dashboard }: { dashboard: Dashboard | null }) {
  const review = dashboard ? dashboard.invoices_review_required + dashboard.receipts_review_required : null;
  const booked = dashboard?.booked_this_month ?? null;
  const bookedChange = dashboard ? dashboard.booked_this_month - dashboard.booked_last_month : 0;
  const costs = dashboard?.costs_this_month ?? null;
  const lastCosts = dashboard?.costs_last_month ?? 0;
  const costChange = costs !== null && lastCosts > 0 ? Math.round(((costs - lastCosts) / lastCosts) * 100) : null;
  const vat = dashboard?.vat_quarter_net ?? 0;

  return (
    <div className="mb-6 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <StatCard icon={<FileText size={20} />} tint="bg-[#F8F0E3] text-[#8A5A1E]" title="Underlag att granska" value={review ?? "–"}>
        <Change text={dashboard ? `${dashboard.journal_drafts} förslag väntar` : ""} direction="none" />
      </StatCard>

      <StatCard icon={<Check size={20} />} tint="bg-[#EAF3EC] text-[#2F6B45]" title="Bokförda denna månad" value={booked ?? "–"}>
        <Change
          text={`${bookedChange > 0 ? "+" : ""}${bookedChange} sedan förra månaden`}
          direction={bookedChange > 0 ? "up" : bookedChange < 0 ? "down" : "none"}
          good={bookedChange > 0 ? true : undefined}
        />
      </StatCard>

      <StatCard icon={<Wallet size={20} />} tint="bg-[#F8F0E3] text-[#8A5A1E]" title="Kostnader denna månad" value={costs === null ? "–" : formatKr(costs)}>
        {costChange === null ? (
          <Change text="Inget att jämföra med" direction="none" />
        ) : (
          <Change
            text={`${Math.abs(costChange)} % sedan förra månaden`}
            direction={costChange > 0 ? "up" : costChange < 0 ? "down" : "none"}
            good={costChange <= 0}
          />
        )}
      </StatCard>

      <StatCard
        icon={<TrendingUp size={20} />}
        tint="bg-[#EEF1F6] text-[#46597A]"
        title={vat < 0 ? "Moms att få tillbaka" : "Moms att betala"}
        value={dashboard ? formatKr(Math.abs(vat)) : "–"}
      >
        <Change text={dashboard ? `Förfaller ${dashboard.vat_quarter_due}` : ""} direction="none" />
      </StatCard>
    </div>
  );
}

function StatCard({
  icon,
  tint,
  title,
  value,
  children,
}: {
  icon: React.ReactNode;
  tint: string;
  title: string;
  value: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <div className="flex gap-4 rounded-2xl border border-[#EFE9DF] bg-white p-5 shadow-sm">
      <div className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-full ${tint}`}>{icon}</div>

      <div className="min-w-0">
        <p className="text-sm text-[#201C18]">{title}</p>

        <p className="mt-1 text-3xl whitespace-nowrap text-[#201C18]" style={{ fontFamily: "var(--font-serif)" }}>
          {value}
        </p>

        {children}
      </div>
    </div>
  );
}
