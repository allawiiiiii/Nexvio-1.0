export type Dashboard = {
  invoices_total: number;
  invoices_paid: number;
  invoices_unpaid: number;

  transactions_total: number;
  transactions_matched: number;
  transactions_unmatched: number;

  journal_entries_total: number;

  invoices_review_required: number;
  invoices_without_journal: number;
  receipts_review_required: number;
  receipts_without_journal: number;
  unpaid_amount: number;
  receivables_amount: number;

  journal_drafts: number;
  transactions_unmatched_outgoing: number;
  statements_total: number;

  vat_quarter_start: string;
  vat_quarter_end: string;
  vat_quarter_net: number;
  vat_quarter_due: string;

  booked_this_month: number;
  booked_last_month: number;
  costs_this_month: number;
  costs_last_month: number;
  cost_breakdown: { label: string; amount: number }[];
};

export type Anomaly = {
  type: string;
  severity: "warning" | "info";
  title: string;
  description: string;
  href: string;
};

export function formatKr(value: number) {
  return `${value.toLocaleString("sv-SE", {
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  })} kr`;
}
