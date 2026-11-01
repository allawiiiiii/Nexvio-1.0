import Link from "next/link";
import { Sparkles, AlertCircle, CheckCircle2, Info } from "lucide-react";

import { type Dashboard, formatKr } from "./types";

type Insight = {
  tone: "warning" | "good" | "info";
  title: string;
  description: string;
  href?: string;
};

function buildInsights(dashboard: Dashboard): Insight[] {
  const insights: Insight[] = [];

  if (dashboard.invoices_total > 0 && dashboard.statements_total === 0) {
    insights.push({
      tone: "info",
      title: "Importera ett kontoutdrag",
      description: "Då kan Nexvio se vilka fakturor som är betalda och bokföra betalningarna.",
      href: "/transactions",
    });
  }

  if (dashboard.unpaid_amount > 0) {
    insights.push({
      tone: "warning",
      title: `${formatKr(dashboard.unpaid_amount)} i obetalda fakturor`,
      description: `${dashboard.invoices_unpaid} fakturor har ingen matchad betalning än.`,
      href: "/invoices",
    });
  }

  const vat = dashboard.vat_quarter_net;

  if (vat !== 0) {
    insights.push({
      tone: vat < 0 ? "good" : "warning",
      title:
        vat < 0
          ? `${formatKr(-vat)} i moms att få tillbaka`
          : `${formatKr(vat)} i moms att betala`,
      description: `Baserat på bokfört ${dashboard.vat_quarter_start} – ${dashboard.vat_quarter_end}.`,
      href: "/vat",
    });
  }

  if (dashboard.invoices_total > 0 && dashboard.transactions_total > 0 && dashboard.unpaid_amount === 0) {
    insights.push({
      tone: "good",
      title: "Alla fakturor är betalda",
      description: "Varje faktura har en matchad betalning från banken.",
    });
  }

  if (insights.length === 0) {
    insights.push({
      tone: "info",
      title: "Kom igång med Nexvio",
      description: "Ladda upp en leverantörsfaktura så tolkar Nexvio den och föreslår bokföringen.",
      href: "/invoices",
    });
  }

  return insights.slice(0, 3);
}

const icons = {
  warning: <AlertCircle className="mt-1 shrink-0 text-amber-600" size={18} />,
  good: <CheckCircle2 className="mt-1 shrink-0 text-green-600" size={18} />,
  info: <Info className="mt-1 shrink-0 text-[#6B665F]" size={18} />,
};

export default function AIInsights({ dashboard }: { dashboard: Dashboard | null }) {
  const insights = dashboard ? buildInsights(dashboard) : [];

  return (
    <div className="rounded-3xl border border-[#EBE5DC] bg-white p-6 shadow-sm">
      <div className="mb-6 flex items-center gap-3">
        <div className="rounded-2xl bg-[#F4F1EB] p-3">
          <Sparkles size={20} className="text-[#201C18]" />
        </div>

        <div>
          <h2
            className="text-2xl text-[#201C18]"
            style={{ fontFamily: "var(--font-serif)" }}
          >
            Nexvio
          </h2>

          <p className="text-sm text-[#6B665F]">Läget just nu</p>
        </div>
      </div>

      <div className="space-y-4">
        {insights.map((insight) => {
          const content = (
            <>
              {icons[insight.tone]}
              <div>
                <p className="font-medium text-[#201C18]">{insight.title}</p>
                <p className="text-sm text-[#6B665F]">{insight.description}</p>
              </div>
            </>
          );

          return insight.href ? (
            <Link
              key={insight.title}
              href={insight.href}
              className="flex gap-3 rounded-2xl bg-[#FCFBF8] p-4 transition hover:bg-[#F4F1EB]"
            >
              {content}
            </Link>
          ) : (
            <div key={insight.title} className="flex gap-3 rounded-2xl bg-[#FCFBF8] p-4">
              {content}
            </div>
          );
        })}
      </div>
    </div>
  );
}
