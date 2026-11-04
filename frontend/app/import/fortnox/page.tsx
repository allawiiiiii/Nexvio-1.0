"use client";

import { Suspense, useEffect, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";

import { apiFetch } from "@/lib/api";

// Fortnox skickar tillbaka användaren hit efter inloggningen
function FortnoxCallback() {
  const router = useRouter();
  const params = useSearchParams();
  const [error, setError] = useState<string | null>(null);
  const sent = useRef(false);

  useEffect(() => {
    // Koden får bara användas en gång
    if (sent.current) {
      return;
    }

    sent.current = true;

    const code = params.get("code");
    const state = params.get("state");

    if (params.get("error") || !code || !state) {
      setError("Inloggningen hos Fortnox avbröts.");
      return;
    }

    async function finish() {
      const res = await apiFetch("/fortnox/callback", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ code, state }),
      });

      if (!res) {
        return;
      }

      if (!res.ok) {
        const data = await res.json().catch(() => null);
        setError(typeof data?.detail === "string" ? data.detail : "Kopplingen misslyckades.");
        return;
      }

      router.replace("/import");
    }

    finish();
  }, [params, router]);

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#FDFBF7] px-6">
      <div className="max-w-md rounded-2xl border border-[#EFE9DF] bg-white p-10 text-center shadow-sm">
        {error ? (
          <>
            <p className="text-[#201C18]">{error}</p>
            <button
              onClick={() => router.replace("/import")}
              className="mt-6 rounded-xl bg-[#3A281B] px-5 py-3 text-sm font-medium text-white"
            >
              Tillbaka
            </button>
          </>
        ) : (
          <p className="text-[#6B665F]">Kopplar Fortnox...</p>
        )}
      </div>
    </main>
  );
}

export default function FortnoxCallbackPage() {
  return (
    <Suspense fallback={null}>
      <FortnoxCallback />
    </Suspense>
  );
}
