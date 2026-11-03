"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Plus } from "lucide-react";

import Header from "@/components/layout/Header";
import Sidebar from "@/components/layout/Sidebar";
import { apiFetch } from "@/lib/api";

import { formatKr, type Vehicle } from "./types";

export default function VehiclesPage() {
  const router = useRouter();
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function load() {
      const res = await apiFetch("/vehicles/");

      if (res?.ok) {
        setVehicles(await res.json());
      } else if (res) {
        setError("Bilarna kunde inte hämtas.");
      }
    }

    load().catch(() => setError("Kunde inte nå servern."));
  }, []);

  const inStock = vehicles.filter((vehicle) => vehicle.status === "in_stock");
  const stockValue = inStock.reduce((sum, vehicle) => sum + vehicle.stock_value, 0);

  return (
    <div className="flex min-h-screen flex-col bg-[#FAF8F4] lg:flex-row">
      <Sidebar />

      <main className="min-w-0 flex-1 px-4 py-6 lg:p-10">
        <Header />

        <div className="mb-10 flex flex-wrap items-start justify-between gap-6">
          <div>
            <h1
              className="text-4xl text-[#201C18] lg:text-5xl"
              style={{ fontFamily: "var(--font-serif)" }}
            >
              Bilar
            </h1>

            <p className="mt-2 text-[#6B665F]">
              {inStock.length} i lager till ett värde av {formatKr(stockValue)}.
            </p>
          </div>

          <Link
            href="/vehicles/new"
            className="inline-flex items-center gap-2 rounded-2xl bg-[#201C18] px-5 py-3 text-sm font-medium text-white transition hover:opacity-90"
          >
            <Plus size={16} />
            Köp in bil
          </Link>
        </div>

        {error && (
          <p className="mb-6 rounded-2xl border border-red-100 bg-red-50 px-5 py-4 text-sm text-red-700">
            {error}
          </p>
        )}

        <div className="overflow-x-auto rounded-3xl border border-[#EBE5DC] bg-white shadow-sm">
          <table className="stack-table w-full">
            <thead>
              <tr className="border-b border-[#EBE5DC] text-left text-sm text-[#6B665F]">
                <th className="px-6 py-4 font-medium">Bil</th>
                <th className="px-6 py-4 font-medium">Inköpt</th>
                <th className="px-6 py-4 font-medium">Inköpspris</th>
                <th className="px-6 py-4 font-medium">Moms</th>
                <th className="px-6 py-4 font-medium">Status</th>
              </tr>
            </thead>

            <tbody>
              {vehicles.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-6 py-10 text-center text-[#6B665F]">
                    Inga bilar ännu. Lägg in din första med &quot;Köp in bil&quot;.
                  </td>
                </tr>
              ) : (
                vehicles.map((vehicle) => (
                  <tr
                    key={vehicle.id}
                    onClick={() => router.push(`/vehicles/${vehicle.id}`)}
                    className="cursor-pointer border-b border-[#F4F1EB] transition hover:bg-[#FCFBF8]"
                  >
                    <td className="stack-main px-6 py-5 font-medium text-[#201C18]">
                      {vehicle.reg_number}
                      <span className="block text-sm font-normal text-[#6B665F]">{vehicle.make_model}</span>
                    </td>
                    <td className="px-6 py-5 text-[#6B665F]">{vehicle.purchase_date}</td>
                    <td className="stack-amount px-6 py-5 font-medium text-[#201C18]">
                      {formatKr(vehicle.purchase_price)}
                    </td>
                    <td className="stack-hide px-6 py-5 text-[#6B665F]">
                      {vehicle.vat_scheme === "vmb" ? "VMB" : "Vanlig moms"}
                    </td>
                    <td className="px-6 py-5">
                      <span
                        className={`rounded-full px-3 py-1 text-sm font-medium ${
                          vehicle.status === "sold"
                            ? "bg-green-50 text-green-700"
                            : "bg-[#F4F1EB] text-[#6B665F]"
                        }`}
                      >
                        {vehicle.status === "sold" ? "Såld" : "I lager"}
                      </span>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </main>
    </div>
  );
}
