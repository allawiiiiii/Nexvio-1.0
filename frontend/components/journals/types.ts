export type JournalLine = {
  id: number;
  account: string;
  description: string | null;
  debit: number;
  credit: number;
};

export type JournalEntry = {
  id: number;
  invoice_id: number;
  status: string;
  kind: "purchase" | "payment" | "sale";
  transaction_id: number | null;
  verification_number: number | null;
  created_at: string | null;
  approved_at: string | null;
  lines: JournalLine[];
};

export type JournalListItem = {
  id: number;
  invoice_id: number;
  status: string;
  kind: "purchase" | "payment" | "sale";
  transaction_id: number | null;
  verification_number: number | null;
  created_at: string | null;
  approved_at: string | null;
  supplier: string;
  invoice_number: string | null;
  invoice_date: string | null;
  doc_type: string;
  total: number;
};
