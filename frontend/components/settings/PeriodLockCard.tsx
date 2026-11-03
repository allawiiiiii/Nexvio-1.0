"use client";

import { useEffect, useState } from "react";

import { apiFetch } from "@/lib/api";

export default function PeriodLockCard() {
  const [lockedThrough, setLockedThrough] = useState<string | null>(null);

  useEffect(() => {
    async function load() {
      const res = await apiFetch("/company/lock");

      if (res?.ok) {
        const data = await res.json();
        setLockedThrough(data.locked_through);
      }
    }

    load().catch((error) => console.error("Lock fetch failed:", error));
  }, []);

  async function unlock() {
    if (!confirm("Lås upp bokföringen? Ändringar i en inlämnad period kan kräva en rättad momsdeklaration.")) {
      return;
    }

    const res = await apiFetch("/company/lock", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ through: null }),
    });

    if (res?.ok) {
      setLockedThrough(null);
    }
  }

  if (!lockedThrough) {
    return null;
  }

  return (
    <section className="mb-6 flex max-w-3xl flex-wrap items-center justify-between gap-4 rounded-3xl border border-[#EBE5DC] bg-white p-6 shadow-sm">
      <div>
        <h2 className="font-medium text-[#201C18]">Låst bokföring</h2>

        <p className="mt-1 text-sm text-[#6B665F]">
          Inget kan bokföras till och med {lockedThrough}.
        </p>
      </div>

      <button
        onClick={unlock}
        className="rounded-xl border border-[#EBE5DC] px-4 py-2 text-sm font-medium text-[#201C18] hover:bg-[#FAF8F4]"
      >
        Lås upp
      </button>
    </section>
  );
}
