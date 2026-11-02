"use client";

import BatchUpload from "@/components/ui/BatchUpload";

export default function Hero() {
  return (
    <section className="mb-10 rounded-3xl border border-[#EBE5DC] bg-white p-8 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-6">
        <div>
          <p className="text-sm text-[#6B665F]">
            AI-driven ekonomiassistent
          </p>

          <h2
            className="mt-2 text-4xl text-[#201C18]"
            style={{ fontFamily: "var(--font-serif)" }}
          >
            Håll koll på företagets ekonomi.
          </h2>

          <p className="mt-4 max-w-xl text-[#6B665F]">
            Ladda upp fakturor, granska AI:s tolkningar och skapa bokföringsförslag
            på några sekunder.
          </p>
        </div>

        <BatchUpload docType="invoice" label="Ladda upp fakturor" />
      </div>
    </section>
  );
}
