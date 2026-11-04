"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Plus } from "lucide-react";

import Header from "@/components/layout/Header";
import Sidebar from "@/components/layout/Sidebar";
import JournalTable from "@/components/journals/JournalTable";
import SieExportButton from "@/components/journals/SieExportButton";
import type { JournalListItem } from "@/components/journals/types";
import { apiFetch } from "@/lib/api";

export default function JournalsPage() {
  const [journals, setJournals] = useState<JournalListItem[]>([]);
  const [year, setYear] = useState(new Date().getFullYear());

  useEffect(() => {
    async function loadJournals() {
      try {
        const res = await apiFetch(`/journals/?year=${year}`);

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
  }, [year]);

  return (
    <div className="flex min-h-screen flex-col bg-[#FDFBF7] lg:flex-row">
      <Sidebar />

      <main className="min-w-0 flex-1 px-4 py-6 lg:p-10">
        <Header />

        <div className="mb-10 flex flex-wrap items-start justify-between gap-6">
          <div>
            <h1
              className="text-4xl lg:text-5xl text-[#201C18]"
              style={{ fontFamily: "var(--font-serif)" }}
            >
              Bokföring
            </h1>

            <p className="mt-2 text-[#6B665F]">
              Granska Nexvios bokföringsförslag och se dina bokförda verifikationer.
            </p>
          </div>

          <div className="flex flex-wrap items-start gap-3">
            <Link
              href="/journals/new"
              className="inline-flex items-center gap-2 rounded-2xl border border-[#EFE9DF] bg-white px-5 py-3 text-sm font-medium text-[#201C18] transition hover:shadow-sm"
            >
              <Plus size={16} />
              Ny verifikation
            </Link>

            <SieExportButton />
          </div>
        </div>

        <JournalTable journals={journals} year={year} onYearChange={setYear} />
      </main>
    </div>
  );
}
