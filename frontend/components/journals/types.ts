export type JournalLine = {
  id: number;
  account: string;
  description: string | null;
  debit: number;
  credit: number;
};

type JournalKind = "purchase" | "payment" | "sale" | "imported" | "manual" | "correction" | "closing";

export type JournalEntry = {
  id: number;
  invoice_id: number | null;
  has_file: boolean;
  status: string;
  kind: JournalKind;
  transaction_id: number | null;
  corrected_by_id: number | null;
  series: string;
  verification_number: number | null;
  created_at: string | null;
  approved_at: string | null;
  lines: JournalLine[];
};

export type JournalListItem = {
  id: number;
  invoice_id: number | null;
  status: string;
  kind: JournalKind;
  transaction_id: number | null;
  corrected_by_id: number | null;
  auto_booked: boolean;
  series: string;
  verification_number: number | null;
  created_at: string | null;
  approved_at: string | null;
  date: string | null;
  supplier: string;
  text: string | null;
  source: string;
  invoice_number: string | null;
  invoice_date: string | null;
  doc_type: string | null;
  total: number;
};
