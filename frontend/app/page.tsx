"use client";

import { useEffect, useState } from "react";

import Sidebar from "@/components/layout/Sidebar";
import Header from "@/components/layout/Header";
import StatsCards from "@/components/dashboard/StatsCards";
import InvoiceTable from "@/components/invoices/InvoiceTable";
import Hero from "@/components/dashboard/Hero";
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
  if (hour < 10) return "God morgon.";
  if (hour < 18) return "God dag.";
  return "God kväll.";
}

export default function Home() {
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);
  const [anomalies, setAnomalies] = useState<Anomaly[]>([]);
  const [greeting, setGreeting] = useState("Hej.");

  useEffect(() => {
    // Sätts i klienten så att serverns och webbläsarens klocka inte krockar
    setGreeting(greetingFor(new Date().getHours()));

    async function loadOverview() {
      try {
        const [invoicesRes, dashboardRes, anomaliesRes] = await Promise.all([
          apiFetch("/invoices/"),
          apiFetch("/dashboard/"),
          apiFetch("/assistant/anomalies"),
        ]);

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
    <div className="flex min-h-screen flex-col bg-[#FAF8F4] lg:flex-row">
      <Sidebar />

      <main className="min-w-0 flex-1 px-4 py-6 lg:p-10">
        <Header />

        <div className="mb-12">
          <p className="mb-3 text-sm font-medium text-[#6B665F]">
            Välkommen tillbaka 👋
          </p>

          <h1
            className="text-4xl lg:text-5xl leading-tight text-[#201C18]"
            style={{ fontFamily: "var(--font-serif)" }}
          >
            {greeting}
            <br />
            Här är din översikt.
          </h1>
        </div>

        <Hero />

        <TodoCard dashboard={dashboard} />

        <StatsCards dashboard={dashboard} />

        <div className="grid grid-cols-1 gap-8 xl:grid-cols-3">
          <div className="min-w-0 xl:col-span-2">
            <InvoiceTable invoices={invoices} />
          </div>

          <AIInsights dashboard={dashboard} anomalies={anomalies} />
        </div>
      </main>
    </div>
  );
}
