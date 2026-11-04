"use client";

import { Fragment, useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard,
  ListChecks,
  FileText,
  Receipt,
  Building2,
  BookOpen,
  Percent,
  Send,
  Settings,
  Sparkles,
  BarChart3,
  ClipboardCheck,
  CalendarCheck,
  Menu,
  LogOut,
  Crown,
} from "lucide-react";

import { Sheet, SheetContent, SheetTitle } from "@/components/ui/sheet";
import { apiFetch, logout } from "@/lib/api";

import NotificationBell from "./NotificationBell";

const items = [
  {
    icon: LayoutDashboard,
    label: "Översikt",
    href: "/",
  },
  {
    icon: ListChecks,
    label: "Granska",
    href: "/review",
  },
  {
    icon: Send,
    label: "Kundfakturor",
    href: "/sales-invoices",
  },
  {
    icon: FileText,
    label: "Fakturor",
    href: "/invoices",
  },
  {
    icon: Receipt,
    label: "Kvitton",
    href: "/receipts",
  },
  {
    icon: Building2,
    label: "Banktransaktioner",
    href: "/transactions",
  },
  {
    icon: BookOpen,
    label: "Bokföring",
    href: "/journals",
  },
  {
    icon: Percent,
    label: "Moms",
    href: "/moms",
  },
  {
    icon: ClipboardCheck,
    label: "Kontroll",
    href: "/closing",
  },
  {
    icon: CalendarCheck,
    label: "Bokslut",
    href: "/year-end",
  },
  {
    icon: BarChart3,
    label: "Rapporter",
    href: "/reports",
  },
  {
    icon: Sparkles,
    label: "AI-assistent",
    href: "/assistant",
  },
  {
    icon: Settings,
    label: "Inställningar",
    href: "/settings",
  },
];

function Logo({ size = "text-3xl" }: { size?: string }) {
  return (
    <span className={`flex items-center gap-2 leading-none text-[#201C18] ${size}`} style={{ fontFamily: "var(--font-serif)" }}>
      <Sparkles size={24} className="text-[#C8963E]" aria-hidden />
      Nexvio
    </span>
  );
}

function NavLinks({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();

  return (
    <nav className="space-y-1">
      {items.map(({ icon: Icon, label, href }) => {
        const active = href === "/" ? pathname === "/" : pathname.startsWith(href);

        return (
          <Fragment key={href}>
            {href === "/settings" && <hr className="my-3 border-[#EFE9DF]" />}

            <Link
              href={href}
              onClick={onNavigate}
              className={`flex w-full items-center gap-3 rounded-xl px-4 py-2.5 text-sm transition-colors ${
                active
                  ? "bg-[#F8F0E3] font-medium text-[#201C18]"
                  : "text-[#201C18] hover:bg-[#FBF6EC]"
              }`}
            >
              <Icon size={18} className={active ? "text-[#8A5A1E]" : "text-[#6B665F]"} />
              <span>{label}</span>
            </Link>
          </Fragment>
        );
      })}
    </nav>
  );
}

function PlanCard() {
  const [usage, setUsage] = useState<{ used: number; limit: number } | null>(null);

  useEffect(() => {
    apiFetch("/auth/usage")
      .then((res) => (res?.ok ? res.json() : null))
      .then(setUsage)
      .catch((error) => console.error("Usage fetch failed:", error));
  }, []);

  if (!usage) {
    return null;
  }

  const percent = usage.limit > 0 ? Math.min(100, Math.round((usage.used / usage.limit) * 100)) : 0;

  return (
    <Link href="/settings" className="mt-4 block rounded-xl border border-[#EFE9DF] bg-white p-4 hover:bg-[#FDFBF7] [@media(max-height:820px)]:hidden">
      <p className="flex items-center gap-2 text-sm font-medium text-[#201C18]">
        <Crown size={16} className="text-[#C8963E]" />
        {usage.limit > 0 ? "Betalt paket" : "Inget paket"}
      </p>

      {usage.limit > 0 ? (
        <>
          <p className="mt-1 text-xs text-[#6B665F]">{percent} % av månadens AI använt</p>
          <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-[#F4F0E8]">
            <div className="h-full rounded-full bg-[#C8963E]" style={{ width: `${percent}%` }} />
          </div>
        </>
      ) : (
        <p className="mt-1 text-xs text-[#6B665F]">AI-funktionerna är låsta.</p>
      )}
    </Link>
  );
}

export default function Sidebar() {
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <>
      <div className="sticky top-0 z-40 flex items-center justify-between border-b border-[#EFE9DF] bg-[#FDFBF7] px-4 py-2 lg:hidden print:hidden">
        <Link href="/">
          <Logo />
        </Link>

        <div className="flex items-center gap-2">
          <NotificationBell />

          <button
            onClick={() => setMenuOpen(true)}
            aria-label="Öppna menyn"
            className="flex h-11 w-11 items-center justify-center rounded-2xl border border-[#EFE9DF] bg-white"
          >
            <Menu size={20} />
          </button>
        </div>
      </div>

      <Sheet open={menuOpen} onOpenChange={setMenuOpen}>
        <SheetContent side="left" className="gap-5 overflow-y-auto bg-[#FDFBF7] p-5">
          <SheetTitle className="font-normal">
            <Logo />
          </SheetTitle>

          <NavLinks onNavigate={() => setMenuOpen(false)} />

          <button
            onClick={logout}
            className="mt-auto flex w-full items-center gap-3 rounded-xl px-4 py-2.5 text-sm text-[#201C18]"
          >
            <LogOut size={18} className="text-[#6B665F]" />
            Logga ut
          </button>
        </SheetContent>
      </Sheet>

      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col overflow-y-auto border-r border-[#EFE9DF] bg-[#FDFBF7] lg:flex print:hidden">
        <div className="border-b border-[#EFE9DF] px-6 py-5">
          <Link href="/">
            <Logo />
          </Link>
        </div>

        <div className="flex flex-1 flex-col px-4 py-4">
          <NavLinks />

          <div className="mt-auto">
            <PlanCard />

            <hr className="my-3 border-[#EFE9DF]" />

            <button
              onClick={logout}
              className="flex w-full items-center gap-3 rounded-xl px-4 py-2.5 text-sm text-[#201C18] hover:bg-[#FBF6EC]"
            >
              <LogOut size={18} className="text-[#6B665F]" />
              Logga ut
            </button>
          </div>
        </div>
      </aside>
    </>
  );
}
