type InvoiceSummaryProps = {
  summary: string | null;
};

export default function InvoiceSummary({
  summary,
}: InvoiceSummaryProps) {
  return (
    <div className="rounded-2xl border border-[#EFE9DF] bg-white p-6 shadow-sm">
      <h2 className="mb-4 text-2xl font-semibold text-[#201C18]">
        Sammanfattning
      </h2>

      <p className="leading-7 text-[#6B665F]">
        {summary || "Ingen sammanfattning finns."}
      </p>
    </div>
  );
}