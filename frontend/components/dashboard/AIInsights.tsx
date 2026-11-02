import Link from "next/link";
import { Sparkles, AlertCircle, ArrowRight, CheckCircle2, Info } from "lucide-react";

import { type Anomaly, type Dashboard, formatKr } from "./types";

type Insight = {
  tone: "warning" | "good" | "info";
  title: string;
  description: string;
  href?: string;
};

function buildInsights(dashboard: Dashboard, anomalies: Anomaly[]): Insight[] {
  // Avvikelser är viktigast och visas först
  const insights: Insight[] = anomalies.map((anomaly) => ({
    tone: anomaly.severity === "warning" ? "warning" : "info",
    title: anomaly.title,
    description: anomaly.description,
    href: anomaly.href,
  }));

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

  if (dashboard.receivables_amount > 0) {
    insights.push({
      tone: "info",
      title: `${formatKr(dashboard.receivables_amount)} att få in från kunder`,
      description: "Skickade kundfakturor som inte är betalda än.",
      href: "/sales-invoices",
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
      href: "/moms",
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

export default function AIInsights({
  dashboard,
  anomalies,
}: {
  dashboard: Dashboard | null;
  anomalies: Anomaly[];
}) {
  const insights = dashboard ? buildInsights(dashboard, anomalies) : [];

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
        {insights.map((insight, index) => {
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
              key={index}
              href={insight.href}
              className="flex gap-3 rounded-2xl bg-[#FCFBF8] p-4 transition hover:bg-[#F4F1EB]"
            >
              {content}
            </Link>
          ) : (
            <div key={index} className="flex gap-3 rounded-2xl bg-[#FCFBF8] p-4">
              {content}
            </div>
          );
        })}
      </div>

      <Link
        href="/assistant"
        className="mt-5 inline-flex items-center gap-2 text-sm font-medium text-[#201C18] hover:underline"
      >
        Fråga assistenten
        <ArrowRight size={16} />
      </Link>
    </div>
  );
}
