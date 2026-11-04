"use client";

import { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

import NotificationBell from "./NotificationBell";

type User = {
  id: number;
  name: string;
  email: string;
};

export default function Header() {
  const [user, setUser] = useState<User | null>(null);
  const [company, setCompany] = useState<string | null>(null);

  useEffect(() => {
    async function loadUser() {
      try {
        const [res, companyRes] = await Promise.all([apiFetch("/auth/me"), apiFetch("/company/")]);

        if (res?.ok) {
          setUser(await res.json());
        }

        if (companyRes?.ok) {
          setCompany((await companyRes.json()).name);
        }
      } catch (error) {
        console.error("User fetch failed:", error);
      }
    }

    loadUser();
  }, []);

  return (
    <header className="-mx-10 -mt-10 mb-8 hidden items-center justify-end gap-4 border-b border-[#EFE9DF] bg-white/60 px-10 py-4 lg:flex print:hidden">
      <NotificationBell />

      <div className="flex items-center gap-3">
        <div className="flex h-10 w-10 items-center justify-center rounded-full bg-[#F8F0E3] text-sm font-semibold text-[#8A5A1E]">
          {user?.name.charAt(0).toUpperCase() ?? ""}
        </div>

        <div className="min-w-0">
          <p className="text-sm font-medium text-[#201C18]">{user?.name ?? " "}</p>
          <p className="text-xs text-[#6B665F]">{company ?? user?.email ?? " "}</p>
        </div>
      </div>
    </header>
  );
}
