"use client";

import { FormEvent, useState } from "react";

import { apiFetch } from "@/lib/api";

const inputClass =
  "w-full rounded-xl border border-[#DED8CF] bg-white px-4 py-3 text-[#201C18] outline-none focus:border-[#201C18]";

export default function PasswordCard() {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setMessage(null);

    try {
      const res = await apiFetch("/auth/change-password", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ current_password: current, new_password: next }),
      });

      if (!res) {
        return;
      }

      if (res.ok) {
        setCurrent("");
        setNext("");
        setMessage({ ok: true, text: "Lösenordet är bytt." });
        return;
      }

      const data = await res.json().catch(() => null);
      setMessage({
        ok: false,
        text: typeof data?.detail === "string" ? data.detail : "Det nya lösenordet måste ha minst 8 tecken.",
      });
    } catch {
      setMessage({ ok: false, text: "Kunde inte nå servern." });
    } finally {
      setBusy(false);
    }
  }

  return (
    <form
      onSubmit={onSubmit}
      className="mt-6 max-w-3xl rounded-2xl border border-[#EFE9DF] bg-white p-6 shadow-sm"
    >
      <h2 className="mb-4 font-medium text-[#201C18]">Byt lösenord</h2>

      <div className="grid gap-4 md:grid-cols-2">
        <label className="block">
          <span className="mb-2 block text-sm font-medium text-[#201C18]">Nuvarande lösenord</span>
          <input
            required
            type="password"
            autoComplete="current-password"
            value={current}
            onChange={(e) => setCurrent(e.target.value)}
            className={inputClass}
          />
        </label>

        <label className="block">
          <span className="mb-2 block text-sm font-medium text-[#201C18]">Nytt lösenord</span>
          <input
            required
            type="password"
            minLength={8}
            autoComplete="new-password"
            value={next}
            onChange={(e) => setNext(e.target.value)}
            className={inputClass}
          />
        </label>
      </div>

      {message && (
        <p className={`mt-4 text-sm ${message.ok ? "text-green-700" : "text-red-700"}`}>{message.text}</p>
      )}

      <button
        type="submit"
        disabled={busy}
        className="mt-4 rounded-xl border border-[#EFE9DF] px-5 py-3 text-sm font-medium text-[#201C18] hover:bg-[#FDFBF7] disabled:opacity-50"
      >
        Byt lösenord
      </button>
    </form>
  );
}
