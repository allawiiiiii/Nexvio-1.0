"use client";

import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { ArrowLeft } from "lucide-react";

import Header from "@/components/layout/Header";
import Sidebar from "@/components/layout/Sidebar";
import type { Customer } from "@/components/sales/types";
import { apiFetch, openFile } from "@/lib/api";

import { formatKr, inputClass, parseAmount, PURCHASE_TYPES, today, type Vehicle } from "../types";

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-4 py-2 text-sm">
      <span className="text-[#6B665F]">{label}</span>
      <span className="text-right font-medium text-[#201C18]">{value}</span>
    </div>
  );
}

export default function VehiclePage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();

  const [vehicle, setVehicle] = useState<Vehicle | null>(null);
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [customerId, setCustomerId] = useState("");
  const [newCustomer, setNewCustomer] = useState("");
  const [saleDate, setSaleDate] = useState(today);
  const [salePrice, setSalePrice] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function load() {
      const [vehicleRes, customersRes] = await Promise.all([
        apiFetch(`/vehicles/${params.id}`),
        apiFetch("/customers/"),
      ]);

      if (vehicleRes?.ok) {
        setVehicle(await vehicleRes.json());
      } else if (vehicleRes) {
        setError("Bilen kunde inte hämtas.");
      }

      if (customersRes?.ok) {
        setCustomers(await customersRes.json());
      }
    }

    load().catch(() => setError("Kunde inte nå servern."));
  }, [params.id]);

  const price = parseAmount(salePrice);
  const isVmb = vehicle?.vat_scheme === "vmb";
  const margin = vehicle ? price - vehicle.purchase_price : 0;
  const expectedVat = isVmb ? (margin > 0 ? margin * 0.2 : 0) : price * 0.2;

  async function sell(e: FormEvent) {
    e.preventDefault();

    if (!vehicle) {
      return;
    }

    setBusy(true);
    setError(null);

    try {
      let id = Number(customerId);

      if (customerId === "new") {
        const created = await apiFetch("/customers/", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ name: newCustomer }),
        });

        if (!created) {
          return;
        }

        if (!created.ok) {
          setError("Kunden kunde inte skapas.");
          return;
        }

        id = (await created.json()).id;
      }

      const res = await apiFetch(`/vehicles/${vehicle.id}/sell`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ sale_date: saleDate, sale_price: price, customer_id: id }),
      });

      if (!res) {
        return;
      }

      const data = await res.json().catch(() => null);

      if (!res.ok) {
        setError(typeof data?.detail === "string" ? data.detail : "Försäljningen kunde inte bokföras.");
        return;
      }

      setVehicle(data);
    } catch {
      setError("Kunde inte nå servern.");
    } finally {
      setBusy(false);
    }
  }

  async function uploadFile(file: File) {
    if (!vehicle) {
      return;
    }

    setError(null);

    const form = new FormData();
    form.append("file", file);

    const res = await apiFetch(`/vehicles/${vehicle.id}/file`, { method: "POST", body: form });

    if (!res) {
      return;
    }

    if (!res.ok) {
      const data = await res.json().catch(() => null);
      setError(typeof data?.detail === "string" ? data.detail : "Underlaget kunde inte sparas.");
      return;
    }

    setVehicle({ ...vehicle, has_file: true });
  }

  async function cancel() {
    const question = vehicle?.opening_stock
      ? "Ta bort bilen ur lagret? Inget bokförs."
      : "Var inköpet fel? En rättelse bokförs och bilen tas bort ur lagret.";

    if (!vehicle || !confirm(question)) {
      return;
    }

    const res = await apiFetch(`/vehicles/${vehicle.id}/cancel`, { method: "POST" });

    if (!res) {
      return;
    }

    if (!res.ok) {
      const data = await res.json().catch(() => null);
      setError(typeof data?.detail === "string" ? data.detail : "Inköpet kunde inte makuleras.");
      return;
    }

    router.push("/vehicles");
  }

  return (
    <div className="flex min-h-screen flex-col bg-[#FDFBF7] lg:flex-row">
      <Sidebar />

      <main className="min-w-0 flex-1 px-4 py-6 lg:p-10">
        <Header />

        <Link
          href="/vehicles"
          className="mb-6 inline-flex items-center gap-2 text-sm text-[#6B665F] hover:text-[#201C18]"
        >
          <ArrowLeft size={18} />
          Tillbaka till bilarna
        </Link>

        {error && (
          <p className="mb-6 max-w-3xl rounded-2xl border border-red-100 bg-red-50 px-5 py-4 text-sm text-red-700">
            {error}
          </p>
        )}

        {vehicle && (
          <div className="max-w-3xl space-y-6">
            <h1
              className="text-4xl text-[#201C18] lg:text-5xl"
              style={{ fontFamily: "var(--font-serif)" }}
            >
              {vehicle.reg_number}
            </h1>

            <section className="rounded-2xl border border-[#EFE9DF] bg-white p-6 shadow-sm">
              <Row label="Bil" value={vehicle.make_model} />
              {vehicle.vin && <Row label="Chassinummer" value={vehicle.vin} />}
              <Row label="Säljare" value={vehicle.seller_name} />
              <Row label="Inköpsdatum" value={vehicle.purchase_date} />
              <Row
                label="Köpt"
                value={PURCHASE_TYPES.find((type) => type.value === vehicle.purchase_type)?.label ?? ""}
              />
              <Row label="Inköpspris" value={formatKr(vehicle.purchase_price)} />
              <Row
                label="Moms vid försäljning"
                value={isVmb ? "Vinstmarginalbeskattning" : "Vanlig moms 25 %"}
              />

              {vehicle.opening_stock && (
                <p className="mt-2 text-sm text-[#6B665F]">
                  Fanns i lager vid övergången. Köpet är bokfört tidigare.
                </p>
              )}

              <div className="mt-3 flex flex-wrap items-center gap-4 text-sm">
                {vehicle.has_file && (
                  <button
                    onClick={() => openFile(`/vehicles/${vehicle.id}/file`)}
                    className="font-medium text-[#201C18] underline underline-offset-4"
                  >
                    Visa köpeavtal
                  </button>
                )}

                <label className="cursor-pointer font-medium text-[#201C18] underline underline-offset-4">
                  {vehicle.has_file ? "Byt köpeavtal" : "Ladda upp köpeavtal"}
                  <input
                    type="file"
                    accept="application/pdf,image/jpeg,image/png,image/webp"
                    className="hidden"
                    onChange={(e) => {
                      const file = e.target.files?.[0];

                      if (file) {
                        uploadFile(file);
                      }
                    }}
                  />
                </label>
              </div>

              {vehicle.purchase_invoice_id && (                <Link
                  href={`/invoices/${vehicle.purchase_invoice_id}`}
                  className="mt-3 inline-block text-sm font-medium text-[#201C18] underline underline-offset-4"
                >
                  Visa inköpet och dess bokföring
                </Link>
              )}
            </section>

            {vehicle.status === "sold" ? (
              <section className="rounded-2xl border border-[#EFE9DF] bg-white p-6 shadow-sm">
                <h2 className="mb-2 font-medium text-[#201C18]">Försäljning</h2>
                <Row label="Datum" value={vehicle.sale_date ?? ""} />
                <Row label="Pris" value={formatKr(vehicle.sale_price ?? 0)} />
                {vehicle.margin !== null && <Row label="Vinstmarginal" value={formatKr(vehicle.margin)} />}
                {vehicle.vmb_vat !== null && <Row label="Moms på marginalen" value={formatKr(vehicle.vmb_vat)} />}

                {vehicle.sales_invoice_id && (
                  <Link
                    href={`/sales-invoices/${vehicle.sales_invoice_id}`}
                    className="mt-3 inline-block text-sm font-medium text-[#201C18] underline underline-offset-4"
                  >
                    Visa kundfakturan
                  </Link>
                )}
              </section>
            ) : (
              <form onSubmit={sell} className="space-y-4 rounded-2xl border border-[#EFE9DF] bg-white p-6 shadow-sm">
                <h2 className="font-medium text-[#201C18]">Sälj bilen</h2>

                <div className="grid gap-4 md:grid-cols-2">
                  <label className="block">
                    <span className="mb-1 block text-sm font-medium text-[#201C18]">Försäljningsdatum</span>
                    <input required type="date" value={saleDate} onChange={(e) => setSaleDate(e.target.value)} className={inputClass} />
                  </label>

                  <label className="block">
                    <span className="mb-1 block text-sm font-medium text-[#201C18]">Pris till kunden, inkl. moms</span>
                    <input required inputMode="decimal" value={salePrice} onChange={(e) => setSalePrice(e.target.value)} className={inputClass} />
                  </label>
                </div>

                <label className="block">
                  <span className="mb-1 block text-sm font-medium text-[#201C18]">Kund</span>
                  <select required value={customerId} onChange={(e) => setCustomerId(e.target.value)} className={inputClass}>
                    <option value="" disabled>
                      Välj kund...
                    </option>
                    {customers.map((customer) => (
                      <option key={customer.id} value={customer.id}>
                        {customer.name}
                      </option>
                    ))}
                    <option value="new">Ny kund...</option>
                  </select>
                </label>

                {customerId === "new" && (
                  <label className="block">
                    <span className="mb-1 block text-sm font-medium text-[#201C18]">Kundens namn</span>
                    <input required value={newCustomer} onChange={(e) => setNewCustomer(e.target.value)} className={inputClass} />
                  </label>
                )}

                {price > 0 && (
                  <div className="rounded-2xl bg-[#FDFBF7] px-4 py-2">
                    {isVmb && <Row label="Vinstmarginal" value={formatKr(margin)} />}
                    <Row label="Moms att redovisa" value={formatKr(expectedVat)} />
                    {isVmb && margin <= 0 && (
                      <p className="pb-2 text-sm text-[#6B665F]">
                        Ingen vinst ger ingen moms, och förlusten får inte räknas av mot andra bilar.
                      </p>
                    )}
                  </div>
                )}

                <div className="flex flex-wrap gap-3">
                  <button
                    type="submit"
                    disabled={busy}
                    className="rounded-lg bg-green-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-green-700 disabled:opacity-50"
                  >
                    {busy ? "Bokför..." : "Sälj och bokför"}
                  </button>

                  <button
                    type="button"
                    onClick={cancel}
                    className="rounded-lg px-5 py-2.5 text-sm font-medium text-red-600 hover:bg-red-50"
                  >
                    Inköpet var fel
                  </button>
                </div>
              </form>
            )}
          </div>
        )}
      </main>
    </div>
  );
}
