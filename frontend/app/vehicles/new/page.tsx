"use client";

import { FormEvent, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft } from "lucide-react";

import Header from "@/components/layout/Header";
import Sidebar from "@/components/layout/Sidebar";
import { apiFetch } from "@/lib/api";

import { inputClass, parseAmount, PURCHASE_TYPES, today } from "../types";

export default function NewVehiclePage() {
  const router = useRouter();

  const [regNumber, setRegNumber] = useState("");
  const [makeModel, setMakeModel] = useState("");
  const [vin, setVin] = useState("");
  const [purchaseType, setPurchaseType] = useState("vmb_private");
  const [seller, setSeller] = useState("");
  const [date, setDate] = useState(today);
  const [price, setPrice] = useState("");
  const [vat, setVat] = useState("");
  const [importBase, setImportBase] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [openingStock, setOpeningStock] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const selected = PURCHASE_TYPES.find((type) => type.value === purchaseType);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);

    try {
      const res = await apiFetch("/vehicles/", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          reg_number: regNumber,
          make_model: makeModel,
          vin: vin || null,
          purchase_type: purchaseType,
          seller_name: seller,
          purchase_date: date,
          purchase_price: parseAmount(price),
          purchase_vat: parseAmount(vat),
          import_base: parseAmount(importBase),
          opening_stock: openingStock,
        }),
      });

      if (!res) {
        return;
      }

      const data = await res.json().catch(() => null);

      if (!res.ok) {
        setError(typeof data?.detail === "string" ? data.detail : "Bilen kunde inte sparas.");
        return;
      }

      if (file) {
        const form = new FormData();
        form.append("file", file);

        const upload = await apiFetch(`/vehicles/${data.id}/file`, { method: "POST", body: form });

        if (upload && !upload.ok) {
          const body = await upload.json().catch(() => null);
          setError(
            `Bilen är bokförd, men underlaget sparades inte: ${typeof body?.detail === "string" ? body.detail : "okänt fel"} Ladda upp det på bilens sida.`,
          );
          return;
        }
      }

      router.push(`/vehicles/${data.id}`);
    } catch {
      setError("Kunde inte nå servern.");
    } finally {
      setBusy(false);
    }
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

        <h1
          className="mb-8 text-4xl text-[#201C18] lg:text-5xl"
          style={{ fontFamily: "var(--font-serif)" }}
        >
          Köp in bil
        </h1>

        <form
          onSubmit={onSubmit}
          className="max-w-3xl space-y-5 rounded-2xl border border-[#EFE9DF] bg-white p-6 shadow-sm"
        >
          <div className="grid gap-5 md:grid-cols-2">
            <label className="block">
              <span className="mb-1 block text-sm font-medium text-[#201C18]">Registreringsnummer</span>
              <input required value={regNumber} onChange={(e) => setRegNumber(e.target.value)} className={inputClass} />
            </label>

            <label className="block">
              <span className="mb-1 block text-sm font-medium text-[#201C18]">Märke och modell</span>
              <input required value={makeModel} onChange={(e) => setMakeModel(e.target.value)} className={inputClass} />
            </label>

            <label className="block">
              <span className="mb-1 block text-sm font-medium text-[#201C18]">Chassinummer (valfritt)</span>
              <input value={vin} onChange={(e) => setVin(e.target.value)} className={inputClass} />
            </label>

            <label className="block">
              <span className="mb-1 block text-sm font-medium text-[#201C18]">Inköpsdatum</span>
              <input required type="date" value={date} onChange={(e) => setDate(e.target.value)} className={inputClass} />
            </label>
          </div>

          <label className="block">
            <span className="mb-1 block text-sm font-medium text-[#201C18]">Hur köptes bilen?</span>
            <select value={purchaseType} onChange={(e) => setPurchaseType(e.target.value)} className={inputClass}>
              {PURCHASE_TYPES.map((type) => (
                <option key={type.value} value={type.value}>
                  {type.label}
                </option>
              ))}
            </select>
            <span className="mt-2 block text-sm text-[#6B665F]">{selected?.help}</span>
          </label>

          <label className="block">
            <span className="mb-1 block text-sm font-medium text-[#201C18]">Säljarens namn</span>
            <input required value={seller} onChange={(e) => setSeller(e.target.value)} className={inputClass} />
          </label>

          <div className="grid gap-5 md:grid-cols-2">
            <label className="block">
              <span className="mb-1 block text-sm font-medium text-[#201C18]">
                {purchaseType === "se_vat" ? "Inköpspris inkl. moms, i kronor" : "Inköpspris i kronor"}
              </span>
              <input required inputMode="decimal" value={price} onChange={(e) => setPrice(e.target.value)} className={inputClass} />
            </label>

            {purchaseType === "se_vat" && (
              <label className="block">
                <span className="mb-1 block text-sm font-medium text-[#201C18]">Moms på fakturan</span>
                <input required inputMode="decimal" value={vat} onChange={(e) => setVat(e.target.value)} className={inputClass} />
              </label>
            )}

            {purchaseType === "import" && !openingStock && (
              <label className="block">
                <span className="mb-1 block text-sm font-medium text-[#201C18]">Underlag från tulldeklarationen</span>
                <input required inputMode="decimal" value={importBase} onChange={(e) => setImportBase(e.target.value)} className={inputClass} />
              </label>
            )}
          </div>

          <label className="block">
            <span className="mb-1 block text-sm font-medium text-[#201C18]">Köpeavtal eller inköpsfaktura</span>
            <input
              type="file"
              accept="application/pdf,image/jpeg,image/png,image/webp"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              className="block w-full text-sm text-[#6B665F]"
            />
          </label>

          <label className="flex items-start gap-3 rounded-2xl bg-[#FDFBF7] p-4">
            <input
              type="checkbox"
              checked={openingStock}
              onChange={(e) => setOpeningStock(e.target.checked)}
              className="mt-1 h-4 w-4 shrink-0"
            />

            <span className="text-sm text-[#6B665F]">
              <span className="block font-medium text-[#201C18]">Bilen fanns redan i lager när jag började med Nexvio</span>
              Köpet är bokfört tidigare, så Nexvio bokför det inte igen. Värdet kommer med i de ingående balanserna.
            </span>
          </label>

          {error && <p className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}

          <button
            type="submit"
            disabled={busy}
            className="rounded-lg bg-[#3A281B] px-5 py-2.5 text-sm font-medium text-white hover:opacity-90 disabled:opacity-50"
          >
            {busy ? "Sparar..." : openingStock ? "Lägg till i lagret" : "Bokför inköpet"}
          </button>
        </form>
      </main>
    </div>
  );
}
