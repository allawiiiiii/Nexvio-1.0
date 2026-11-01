"use client";

import { useEffect, useState } from "react";

import Header from "@/components/layout/Header";
import Sidebar from "@/components/layout/Sidebar";
import JournalTable from "@/components/journals/JournalTable";
import type { JournalListItem } from "@/components/journals/types";
import { apiFetch } from "@/lib/api";

export default function JournalsPage() {
  const [journals, setJournals] = useState<JournalListItem[]>([]);

  useEffect(() => {
    async function loadJournals() {
      try {
        const res = await apiFetch("/journals/");

        if (!res) {
          return;
        }

        if (!res.ok) {
          throw new Error("Failed to fetch journals");
        }

        setJournals(await res.json());
      } catch (error) {
        console.error("Journal fetch failed:", error);
      }
    }

    loadJournals();
  }, []);

  return (
    <div className="flex min-h-screen bg-[#FAF8F4]">
      <Sidebar />

      <main className="flex-1 p-10">
        <Header />

        <div className="mb-10">
          <h1
            className="text-5xl text-[#201C18]"
            style={{ fontFamily: "var(--font-serif)" }}
          >
            Bokföring
          </h1>

          <p className="mt-2 text-[#6B665F]">
            Granska Nexvios bokföringsförslag och se dina bokförda verifikationer.
          </p>
        </div>

        <JournalTable journals={journals} />
      </main>
    </div>
  );
}
