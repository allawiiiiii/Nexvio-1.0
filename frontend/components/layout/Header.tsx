"use client";

import { useEffect, useState } from "react";
import { Bell, LogOut, Search } from "lucide-react";

import { apiFetch } from "@/lib/api";

type User = {
  id: number;
  name: string;
  email: string;
};

export default function Header() {
  const [user, setUser] = useState<User | null>(null);

  useEffect(() => {
    async function loadUser() {
      try {
        const res = await apiFetch("/auth/me");

        if (res?.ok) {
          setUser(await res.json());
        }
      } catch (error) {
        console.error("User fetch failed:", error);
      }
    }

    loadUser();
  }, []);

  function logout() {
    localStorage.removeItem("access_token");
    window.location.href = "/login";
  }

  return (
    <header className="mb-10 flex justify-end">
      <div className="flex items-center gap-3">
        <button className="flex h-11 w-11 items-center justify-center rounded-2xl border border-[#EBE5DC] bg-white transition hover:shadow-sm">
          <Search size={18} />
        </button>

        <button className="flex h-11 w-11 items-center justify-center rounded-2xl border border-[#EBE5DC] bg-white transition hover:shadow-sm">
          <Bell size={18} />
        </button>

        <div className="ml-3 flex items-center gap-3 rounded-2xl border border-[#EBE5DC] bg-white px-4 py-2">
          <div className="flex h-11 w-11 items-center justify-center rounded-full bg-[#201C18] text-sm font-semibold text-white">
            {user?.name.charAt(0).toUpperCase() ?? ""}
          </div>

          <div className="min-w-0">
            <p className="text-sm font-semibold text-[#201C18]">{user?.name ?? " "}</p>

            <p className="text-xs text-[#6B665F]">{user?.email ?? " "}</p>
          </div>

          <button
            onClick={logout}
            className="ml-2 flex h-9 w-9 items-center justify-center rounded-xl text-[#6B665F] transition hover:bg-[#FAF8F4] hover:text-[#201C18]"
            aria-label="Logga ut"
            title="Logga ut"
          >
            <LogOut size={16} />
          </button>
        </div>
      </div>
    </header>
  );
}
