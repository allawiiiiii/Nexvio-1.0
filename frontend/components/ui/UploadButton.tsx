"use client";

import { useRef, useState } from "react";
import { Upload } from "lucide-react";

import { API_URL } from "@/lib/api";

type UploadButtonProps<T> = {
  endpoint: string;
  label: string;
  busyLabel?: string;
  accept?: string;
  onUploaded: (data: T) => void;
};

export default function UploadButton<T>({
  endpoint,
  label,
  busyLabel = "Laddar upp...",
  accept = "application/pdf",
  onUploaded,
}: UploadButtonProps<T>) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function upload(file: File) {
    const token = localStorage.getItem("access_token");

    if (!token) {
      setError("Du är inte inloggad.");
      return;
    }

    const body = new FormData();
    body.append("file", file);

    setBusy(true);
    setError(null);

    try {
      const res = await fetch(`${API_URL}${endpoint}`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${token}`,
        },
        body,
      });

      const data = await res.json().catch(() => null);

      if (!res.ok) {
        setError(data?.detail ?? "Uppladdningen misslyckades.");
        return;
      }

      onUploaded(data as T);
    } catch (err) {
      console.error("Upload failed:", err);
      setError("Kunde inte nå servern.");
    } finally {
      setBusy(false);

      if (inputRef.current) {
        inputRef.current.value = "";
      }
    }
  }

  return (
    <div className="flex flex-col items-end gap-2">
      <input
        ref={inputRef}
        type="file"
        accept={accept}
        className="hidden"
        onChange={(e) => {
          const file = e.target.files?.[0];

          if (file) {
            upload(file);
          }
        }}
      />

      <button
        onClick={() => inputRef.current?.click()}
        disabled={busy}
        className="inline-flex items-center gap-2 rounded-2xl bg-[#201C18] px-5 py-3 text-sm font-medium text-white transition hover:opacity-90 disabled:opacity-50"
      >
        <Upload size={16} />
        {busy ? busyLabel : label}
      </button>

      {error && <p className="max-w-xs text-right text-sm text-red-600">{error}</p>}
    </div>
  );
}
