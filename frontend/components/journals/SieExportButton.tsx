"use client";

import { useState } from "react";
import { Download } from "lucide-react";

import { apiFetch } from "@/lib/api";

export default function SieExportButton() {
  const currentYear = new Date().getFullYear();

  const [year, setYear] = useState(currentYear);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function exportSie() {
    setBusy(true);
    setError(null);

    try {
      const res = await apiFetch(`/sie/export?year=${year}`);

      if (!res) {
        return;
      }

      if (!res.ok) {
        const data = await res.json().catch(() => null);
        setError(data?.detail ?? "Exporten misslyckades.");
        return;
      }

      const url = URL.createObjectURL(await res.blob());
      const link = document.createElement("a");

      link.href = url;
      link.download = `nexvio_${year}.se`;
      link.click();

      URL.revokeObjectURL(url);
    } catch (err) {
      console.error("SIE export failed:", err);
      setError("Kunde inte nå servern.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex flex-col items-end gap-2">
      <div className="flex gap-3">
        <select
          value={year}
          onChange={(e) => setYear(Number(e.target.value))}
          className="rounded-2xl border border-[#EBE5DC] bg-white px-4 py-3 text-sm font-medium text-[#201C18] outline-none focus:border-[#201C18]"
        >
          {[currentYear, currentYear - 1, currentYear - 2].map((y) => (
            <option key={y} value={y}>
              {y}
            </option>
          ))}
        </select>

        <button
          onClick={exportSie}
          disabled={busy}
          className="inline-flex items-center gap-2 rounded-2xl bg-[#201C18] px-5 py-3 text-sm font-medium text-white transition hover:opacity-90 disabled:opacity-50"
        >
          <Download size={16} />
          {busy ? "Exporterar..." : "Exportera SIE"}
        </button>
      </div>

      {error && <p className="max-w-xs text-right text-sm text-red-600">{error}</p>}
    </div>
  );
}
