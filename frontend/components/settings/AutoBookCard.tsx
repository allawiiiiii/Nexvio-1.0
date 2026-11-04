"use client";

import { useEffect, useState } from "react";

import { apiFetch } from "@/lib/api";

export default function AutoBookCard() {
  const [enabled, setEnabled] = useState<boolean | null>(null);

  useEffect(() => {
    async function load() {
      const res = await apiFetch("/company/automation");

      if (res?.ok) {
        setEnabled((await res.json()).auto_book);
      }
    }

    load().catch((error) => console.error("Automation fetch failed:", error));
  }, []);

  async function toggle(next: boolean) {
    const res = await apiFetch("/company/automation", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ auto_book: next }),
    });

    if (res?.ok) {
      setEnabled((await res.json()).auto_book);
    }
  }

  if (enabled === null) {
    return null;
  }

  return (
    <section className="mb-6 max-w-3xl rounded-2xl border border-[#EFE9DF] bg-white p-6 shadow-sm">
      <label className="flex items-start justify-between gap-4">
        <span>
          <span className="block font-medium text-[#201C18]">Bokför säkra köp automatiskt</span>

          <span className="mt-1 block text-sm text-[#6B665F]">
            Gäller bara leverantörer du redan har bokfört, med samma konto och moms som stämmer.
            Ny leverantör, representation, utländsk valuta och annat osäkert väntar på dig. Du
            ansvarar för bokföringen och kan rätta en verifikation under Bokföring.
          </span>
        </span>

        <input
          type="checkbox"
          checked={enabled}
          onChange={(e) => toggle(e.target.checked)}
          className="mt-1 h-5 w-5 shrink-0"
        />
      </label>
    </section>
  );
}
