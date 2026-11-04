"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Sparkles } from "lucide-react";

import Sidebar from "@/components/layout/Sidebar";
import Header from "@/components/layout/Header";
import StatsCards from "@/components/dashboard/StatsCards";
import CostChart from "@/components/dashboard/CostChart";
import RecentInvoices from "@/components/dashboard/RecentInvoices";
import BatchUpload from "@/components/ui/BatchUpload";
import AIInsights from "@/components/dashboard/AIInsights";
import TodoCard from "@/components/dashboard/TodoCard";
import type { Anomaly, Dashboard } from "@/components/dashboard/types";
import { apiFetch } from "@/lib/api";

type Invoice = {
  id: number;
  supplier: string;
  invoice_number: string | null;
  total_amount: number;
  invoice_date?: string;
  status: string;
};

function greetingFor(hour: number) {
  if (hour < 10) return "God morgon!";
  if (hour < 18) return "God dag!";
  return "God kväll!";
}

export default function Home() {
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);
  const [anomalies, setAnomalies] = useState<Anomaly[]>([]);
  const [greeting, setGreeting] = useState("Hej!");
  const [firstName, setFirstName] = useState("");

  useEffect(() => {
    // Sätts i klienten så att serverns och webbläsarens klocka inte krockar
    setGreeting(greetingFor(new Date().getHours()));

    async function loadOverview() {
      try {
        const [invoicesRes, dashboardRes, anomaliesRes, userRes] = await Promise.all([
          apiFetch("/invoices/"),
          apiFetch("/dashboard/"),
          apiFetch("/assistant/anomalies"),
          apiFetch("/auth/me"),
        ]);

        if (userRes?.ok) {
          setFirstName((await userRes.json()).name.split(" ")[0]);
        }

        if (!invoicesRes || !dashboardRes || !anomaliesRes) {
          return;
        }

        if (!invoicesRes.ok || !dashboardRes.ok) {
          throw new Error("Failed to fetch overview");
        }

        setInvoices(await invoicesRes.json());
        setDashboard(await dashboardRes.json());

        if (anomaliesRes.ok) {
          setAnomalies(await anomaliesRes.json());
        }
      } catch (error) {
        console.error("Overview fetch failed:", error);
      }
    }

    loadOverview();
  }, []);

  return (
    <div className="flex min-h-screen flex-col bg-[#FDFBF7] lg:flex-row">
      <Sidebar />

      <main className="min-w-0 flex-1 px-4 py-6 lg:p-10">
        <Header />

        <div className="mb-8 flex flex-wrap items-start justify-between gap-6">
          <div>
            <p className="mb-2 text-sm text-[#6B665F]">Välkommen tillbaka{firstName ? `, ${firstName}` : ""} 👋</p>

            <h1 className="text-4xl leading-tight text-[#201C18]" style={{ fontFamily: "var(--font-serif)" }}>
              {greeting} Här är din översikt.
            </h1>

            <p className="mt-2 text-[#6B665F]">AI-driven bokföring som sparar tid och minskar fel.</p>
          </div>

          <div className="flex flex-wrap items-start gap-3">
            <BatchUpload docType="invoice" label="Ladda upp faktura" />

            <Link
              href="/assistant"
              className="inline-flex items-center gap-2 rounded-xl border border-[#EFE9DF] bg-white px-5 py-3 text-sm font-medium text-[#201C18] transition hover:bg-[#F8F0E3]"
            >
              <Sparkles size={16} />
              AI-assistent
            </Link>
          </div>
        </div>

        <StatsCards dashboard={dashboard} />

        <div className="grid grid-cols-1 gap-6 xl:grid-cols-[1fr_21rem]">
          <div className="min-w-0">
            <RecentInvoices invoices={invoices} />
          </div>

          <div className="min-w-0 space-y-6">
            <TodoCard dashboard={dashboard} />
            <CostChart dashboard={dashboard} />
            <AIInsights dashboard={dashboard} anomalies={anomalies} />
          </div>
        </div>
      </main>
    </div>
  );
}
