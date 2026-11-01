export function documentHref(docType: string | undefined, id: number) {
  return docType === "sales_invoice" ? `/sales-invoices/${id}` : `/invoices/${id}`;
}
