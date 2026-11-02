"use client";

import { FormEvent, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { API_URL } from "@/lib/api";

export default function RegisterPage() {
  const router = useRouter();

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    setError("");

    if (password.length < 8) {
      setError("Lösenordet måste vara minst 8 tecken.");
      return;
    }

    if (password !== confirmPassword) {
      setError("Lösenorden matchar inte.");
      return;
    }

    setLoading(true);

    try {
      const registerRes = await fetch(`${API_URL}/auth/register`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ name: name.trim(), email, password }),
      });

      if (!registerRes.ok) {
        const data = await registerRes.json().catch(() => null);

        if (registerRes.status === 403 || registerRes.status === 429) {
          setError(data?.detail ?? "Kontot kunde inte skapas.");
          return;
        }

        const invalidEmail =
          Array.isArray(data?.detail) &&
          data.detail.some((issue: { loc?: string[] }) => issue.loc?.includes("email"));

        setError(
          registerRes.status === 409 && typeof data?.detail === "string"
            ? data.detail
            : invalidEmail
              ? "E-postadressen är inte giltig."
              : "Kontot kunde inte skapas. Kontrollera uppgifterna.",
        );
        return;
      }

      // Logga in direkt så att användaren hamnar i appen
      const body = new URLSearchParams();

      body.append("username", email);
      body.append("password", password);

      const loginRes = await fetch(`${API_URL}/auth/login`, {
        method: "POST",
        headers: {
          "Content-Type": "application/x-www-form-urlencoded",
        },
        body,
      });

      if (!loginRes.ok) {
        router.push("/login");
        return;
      }

      const data = await loginRes.json();

      localStorage.setItem("access_token", data.access_token);

      router.push("/");
    } catch {
      setError("Kunde inte ansluta till servern.");
    } finally {
      setLoading(false);
    }
  }

  const inputClass =
    "w-full rounded-xl border border-[#DED8CF] px-4 py-3 outline-none focus:border-[#201C18]";

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#FAF8F4] px-6">
      <div className="w-full max-w-md rounded-3xl border border-[#EBE5DC] bg-white p-10 shadow-sm">
        <div className="mb-8">
          <h1
            className="text-4xl text-[#201C18]"
            style={{ fontFamily: "var(--font-serif)" }}
          >
            Skapa konto
          </h1>

          <p className="mt-2 text-[#6B665F]">
            Kom igång med Nexvio på en minut.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-5">
          <div>
            <label className="mb-2 block text-sm font-medium text-[#201C18]">
              Namn
            </label>

            <input
              type="text"
              value={name}
              onChange={(event) => setName(event.target.value)}
              required
              maxLength={100}
              autoComplete="name"
              className={inputClass}
              placeholder="Förnamn Efternamn"
            />
          </div>

          <div>
            <label className="mb-2 block text-sm font-medium text-[#201C18]">
              E-post
            </label>

            <input
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              required
              autoComplete="email"
              className={inputClass}
              placeholder="du@foretag.se"
            />
          </div>

          <div>
            <label className="mb-2 block text-sm font-medium text-[#201C18]">
              Lösenord
            </label>

            <input
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
              minLength={8}
              autoComplete="new-password"
              className={inputClass}
              placeholder="Minst 8 tecken"
            />
          </div>

          <div>
            <label className="mb-2 block text-sm font-medium text-[#201C18]">
              Upprepa lösenord
            </label>

            <input
              type="password"
              value={confirmPassword}
              onChange={(event) => setConfirmPassword(event.target.value)}
              required
              autoComplete="new-password"
              className={inputClass}
              placeholder="••••••••"
            />
          </div>

          {error && (
            <p className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700">
              {error}
            </p>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-xl bg-[#201C18] px-4 py-3 font-medium text-white transition hover:opacity-90 disabled:opacity-50"
          >
            {loading ? "Skapar konto..." : "Skapa konto"}
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-[#6B665F]">
          Har du redan ett konto?{" "}
          <Link href="/login" className="font-medium text-[#201C18] hover:underline">
            Logga in
          </Link>
        </p>
      </div>
    </main>
  );
}
