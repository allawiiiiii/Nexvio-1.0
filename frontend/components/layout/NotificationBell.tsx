"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Bell } from "lucide-react";

import { apiFetch } from "@/lib/api";

type Notification = {
  key: string;
  title: string;
  link: string;
};

export default function NotificationBell() {
  const [items, setItems] = useState<Notification[]>([]);
  const [open, setOpen] = useState(false);
  const container = useRef<HTMLDivElement>(null);

  useEffect(() => {
    async function load() {
      const res = await apiFetch("/documents/notifications");

      if (res?.ok) {
        setItems(await res.json());
      }
    }

    load().catch((error) => console.error("Notifications fetch failed:", error));
  }, []);

  useEffect(() => {
    function closeOnOutsideClick(event: MouseEvent) {
      if (!container.current?.contains(event.target as Node)) {
        setOpen(false);
      }
    }

    document.addEventListener("mousedown", closeOnOutsideClick);

    return () => document.removeEventListener("mousedown", closeOnOutsideClick);
  }, []);

  return (
    <div ref={container} className="relative">
      <button
        onClick={() => setOpen((current) => !current)}
        aria-label={`Att göra: ${items.length}`}
        className="relative flex h-11 w-11 items-center justify-center rounded-2xl border border-[#EFE9DF] bg-white transition hover:shadow-sm"
      >
        <Bell size={18} />

        {items.length > 0 && (
          <span className="absolute -top-1 -right-1 flex h-5 min-w-5 items-center justify-center rounded-full bg-red-600 px-1 text-xs font-medium text-white">
            {items.length}
          </span>
        )}
      </button>

      {open && (
        <div className="fixed inset-x-4 top-16 z-50 rounded-2xl border border-[#EFE9DF] bg-white p-2 shadow-lg lg:absolute lg:inset-x-auto lg:top-auto lg:right-0 lg:mt-2 lg:w-80">
          {items.length === 0 ? (
            <p className="px-3 py-4 text-sm text-[#6B665F]">Inget att göra just nu.</p>
          ) : (
            items.map((item) => (
              <Link
                key={item.key}
                href={item.link}
                onClick={() => setOpen(false)}
                className="block rounded-xl px-3 py-3 text-sm text-[#201C18] hover:bg-[#FDFBF7]"
              >
                {item.title}
              </Link>
            ))
          )}
        </div>
      )}
    </div>
  );
}
