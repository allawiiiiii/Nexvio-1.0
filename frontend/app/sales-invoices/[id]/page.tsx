"use client";

import { useParams } from "next/navigation";

import SalesInvoiceEditor from "@/components/sales/SalesInvoiceEditor";

export default function SalesInvoicePage() {
  const params = useParams();

  return <SalesInvoiceEditor invoiceId={Number(params.id)} />;
}
