export type Customer = {
  id: number;
  name: string;
  org_number: string | null;
  email: string | null;
  address: string | null;
  postal_code: string | null;
  city: string | null;
};

export type SalesLine = {
  description: string;
  quantity: number;
  unit: string | null;
  unit_price: number;
  vat_rate: 25 | 12 | 6 | 0;
};

export type SalesInvoice = {
  id: number;
  status: "draft" | "booked";
  invoice_number: string | null;
  invoice_date: string | null;
  due_date: string | null;
  your_reference: string | null;
  customer: Customer | null;
  lines: (SalesLine & { id: number })[];
  vat_breakdown: { rate: number; net: number; vat: number }[];
  vat_scheme: string;
  net_amount: number;
  vat_amount: number;
  total_amount: number;
  paid: boolean;
  paid_date: string | null;
  source: string;
  has_file: boolean;
  credit_for_number: string | null;
  credited_by_id: number | null;
  is_credit: boolean;
};

export type SalesInvoiceListItem = {
  id: number;
  status: "draft" | "booked";
  invoice_number: string | null;
  invoice_date: string | null;
  due_date: string | null;
  customer_name: string | null;
  total_amount: number;
  paid: boolean;
  is_credit: boolean;
  credited: boolean;
};

export function formatKr(value: number) {
  return `${value.toLocaleString("sv-SE", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })} kr`;
}

export function invoiceState(invoice: {
  status: string;
  paid: boolean;
  due_date: string | null;
  is_credit?: boolean;
  credited?: boolean;
}) {
  if (invoice.status === "draft") return { label: "Utkast", className: "bg-[#F4F1EB] text-[#6B665F]" };
  if (invoice.is_credit) return { label: "Kreditfaktura", className: "bg-[#F4F1EB] text-[#6B665F]" };
  if (invoice.credited) return { label: "Krediterad", className: "bg-[#F4F1EB] text-[#6B665F]" };
  if (invoice.paid) return { label: "Betald", className: "bg-green-50 text-green-700" };

  const today = new Date().toISOString().slice(0, 10);

  if (invoice.due_date && invoice.due_date < today) {
    return { label: "Förfallen", className: "bg-red-50 text-red-700" };
  }

  return { label: "Skickad", className: "bg-amber-50 text-amber-700" };
}
