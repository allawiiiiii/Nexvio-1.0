"use client";

import { useEffect, useState } from "react";

import { apiFetch } from "@/lib/api";

type Usage = {
  plan: string;
  used: number;
  limit: number;
};

export default function AiUsageCard() {
  const [usage, setUsage] = useState<Usage | null>(null);

  useEffect(() => {
    async function load() {
      const res = await apiFetch("/auth/usage");

      if (res?.ok) {
        setUsage(await res.json());
      }
    }

    load().catch((error) => console.error("Usage fetch failed:", error));
  }, []);

  if (!usage) {
    return null;
  }

  if (usage.limit <= 0) {
    return (
      <section className="mb-6 max-w-3xl rounded-3xl border border-[#EBE5DC] bg-white p-6 shadow-sm">
        <h2 className="font-medium text-[#201C18]">Inget paket</h2>

        <p className="mt-2 text-sm text-[#6B665F]">
          AI-funktionerna är låsta: att läsa underlag, föreslå bokföring och svara i
          assistenten. De öppnas när kontot har ett paket.
        </p>
      </section>
    );
  }

  const percent = Math.min(100, Math.round((usage.used / usage.limit) * 100));

  return (
    <section className="mb-6 max-w-3xl rounded-3xl border border-[#EBE5DC] bg-white p-6 shadow-sm">
      <div className="flex items-baseline justify-between gap-4">
        <h2 className="font-medium text-[#201C18]">Betalt paket</h2>

        <p className="text-sm text-[#6B665F]">{percent} % använt</p>
      </div>

      <div className="mt-3 h-2 overflow-hidden rounded-full bg-[#F4F1EB]">
        <div
          className={`h-full rounded-full ${percent >= 100 ? "bg-red-600" : "bg-[#201C18]"}`}
          style={{ width: `${percent}%` }}
        />
      </div>

      <p className="mt-3 text-sm text-[#6B665F]">
        Månadens AI-användning för att läsa underlag, föreslå bokföring och svara i
        assistenten. Den återställs den 1:a varje månad.
      </p>
    </section>
  );
}
