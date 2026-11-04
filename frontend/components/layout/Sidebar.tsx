"use client";

import { useState } from "react";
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
} from "lucide-react";

import { Sheet, SheetContent, SheetTitle } from "@/components/ui/sheet";
import { logout } from "@/lib/api";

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
    label: "Leverantörsfakturor",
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

function NavLinks({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();

  return (
    <nav className="space-y-2">
      {items.map(({ icon: Icon, label, href }) => {
        const active = href === "/" ? pathname === "/" : pathname.startsWith(href);

        return (
          <Link
            key={href}
            href={href}
            onClick={onNavigate}
            className={`flex w-full items-center gap-3 rounded-2xl px-4 py-3 text-sm font-medium transition-all ${
              active
                ? "border border-[#EBE5DC] bg-white text-[#201C18] shadow-sm"
                : "text-[#6B665F] hover:bg-white hover:text-[#201C18]"
            }`}
          >
            <Icon size={18} />
            <span>{label}</span>
          </Link>
        );
      })}
    </nav>
  );
}

export default function Sidebar() {
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <>
      <div className="sticky top-0 z-40 flex items-center justify-between border-b border-[#EBE5DC] bg-[#FAF8F4] px-4 py-2 lg:hidden">
        <Link
          href="/"
          className="text-3xl leading-none text-[#201C18]"
          style={{ fontFamily: "var(--font-serif)" }}
        >
          Nexvio
        </Link>

        <div className="flex items-center gap-2">
          <NotificationBell />

          <button
            onClick={() => setMenuOpen(true)}
            aria-label="Öppna menyn"
            className="flex h-11 w-11 items-center justify-center rounded-2xl border border-[#EBE5DC] bg-white"
          >
            <Menu size={20} />
          </button>
        </div>
      </div>

      <Sheet open={menuOpen} onOpenChange={setMenuOpen}>
        <SheetContent side="left" className="gap-6 overflow-y-auto bg-[#FAF8F4] p-5">
          <SheetTitle
            className="text-3xl leading-none font-normal text-[#201C18]"
            style={{ fontFamily: "var(--font-serif)" }}
          >
            Nexvio
          </SheetTitle>

          <NavLinks onNavigate={() => setMenuOpen(false)} />

          <button
            onClick={logout}
            className="mt-auto flex w-full items-center gap-3 rounded-2xl px-4 py-3 text-sm font-medium text-[#6B665F]"
          >
            <LogOut size={18} />
            Logga ut
          </button>
        </SheetContent>
      </Sheet>

      <aside className="hidden h-screen w-72 shrink-0 flex-col overflow-y-auto border-r border-[#EBE5DC] bg-[#FAF8F4] px-6 py-8 lg:flex">
        <div className="mb-8">
          <h1
            className="text-4xl leading-none text-[#201C18]"
            style={{ fontFamily: "var(--font-serif)" }}
          >
            Nexvio
          </h1>

          <p className="mt-2 text-sm text-[#6B665F]">
            Din AI-drivna ekonomiassistent
          </p>
        </div>

        <NavLinks />

        <div className="mt-auto hidden rounded-3xl border border-[#EBE5DC] bg-white p-5 [@media(min-height:900px)]:block">
          <p className="text-xs uppercase tracking-wider text-[#6B665F]">
            AI-STATUS
          </p>

          <h3 className="mt-2 text-lg font-semibold text-[#201C18]">Redo</h3>

          <p className="mt-1 text-sm text-[#6B665F]">
            Din AI-assistent är redo att granska fakturor och föreslå bokföring.
          </p>
        </div>
      </aside>
    </>
  );
}
