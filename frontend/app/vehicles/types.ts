export type Vehicle = {
  id: number;
  reg_number: string;
  make_model: string;
  vin: string | null;
  purchase_type: string;
  vat_scheme: "vmb" | "normal";
  seller_name: string;
  purchase_date: string;
  purchase_price: number;
  purchase_vat: number | null;
  import_base: number | null;
  stock_value: number;
  opening_stock: boolean;
  has_file: boolean;
  status: "in_stock" | "sold";
  sale_date: string | null;
  sale_price: number | null;
  purchase_invoice_id: number | null;
  sales_invoice_id: number | null;
  margin: number | null;
  vmb_vat: number | null;
};

export const PURCHASE_TYPES = [
  {
    value: "vmb_private",
    label: "Av privatperson",
    help: "Ingen moms. Bilen kan säljas med vinstmarginalbeskattning.",
  },
  {
    value: "vmb_dealer",
    label: "Av handlare som sålde med VMB",
    help: "Ingen moms på fakturan, och fakturan hänvisar till vinstmarginalbeskattning. Gäller också handlare i andra EU-länder, men lämna inte ditt VAT-nummer vid köpet.",
  },
  {
    value: "se_vat",
    label: "Av svensk handlare, med moms på fakturan",
    help: "Du drar av momsen. Bilen säljs med vanlig moms och får inte vinstmarginalbeskattas.",
  },
  {
    value: "eu_vat",
    label: "Av EU-handlare, med ditt VAT-nummer",
    help: "Omvänd moms: du redovisar momsen själv. Bilen säljs med vanlig moms.",
  },
  {
    value: "import",
    label: "Importerad från land utanför EU",
    help: "Importmoms på underlaget från tulldeklarationen. Bilen får inte vinstmarginalbeskattas.",
  },
];

export function formatKr(value: number) {
  return `${value.toLocaleString("sv-SE", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })} kr`;
}

export function parseAmount(value: string) {
  const parsed = parseFloat(value.replace(/\s/g, "").replace(",", "."));
  return Number.isFinite(parsed) ? parsed : 0;
}

export function today() {
  const now = new Date();
  now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
  return now.toISOString().slice(0, 10);
}

export const inputClass =
  "w-full rounded-xl border border-[#EBE5DC] bg-white px-3 py-2 text-sm text-[#201C18] outline-none transition focus:border-[#201C18]";
