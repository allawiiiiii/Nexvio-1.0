"use client";

import { useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { Upload } from "lucide-react";

import { apiFetch } from "@/lib/api";

type BatchUploadProps = {
  docType: "invoice" | "receipt";
  label: string;
};

// Så många filer skickas samtidigt; läsningen sker sedan i bakgrunden på servern
const CONCURRENT_UPLOADS = 3;

export default function BatchUpload({ docType, label }: BatchUploadProps) {
  const router = useRouter();
  const inputRef = useRef<HTMLInputElement>(null);
  const [progress, setProgress] = useState<{ done: number; total: number } | null>(null);
  const [errors, setErrors] = useState<string[]>([]);

  async function uploadOne(file: File): Promise<string | null> {
    const body = new FormData();
    body.append("file", file);
    body.append("doc_type", docType);

    try {
      const res = await apiFetch("/documents/upload", { method: "POST", body });

      if (!res) {
        return null;
      }

      if (!res.ok) {
        const data = await res.json().catch(() => null);
        return `${file.name}: ${typeof data?.detail === "string" ? data.detail : "kunde inte laddas upp"}`;
      }

      return null;
    } catch {
      return `${file.name}: kunde inte nå servern`;
    }
  }

  async function upload(files: File[]) {
    const queue = [...files];
    const failed: string[] = [];
    let done = 0;

    setErrors([]);
    setProgress({ done: 0, total: files.length });

    await Promise.all(
      Array.from({ length: CONCURRENT_UPLOADS }, async () => {
        for (let file = queue.shift(); file; file = queue.shift()) {
          const error = await uploadOne(file);

          if (error) {
            failed.push(error);
          }

          done += 1;
          setProgress({ done, total: files.length });
        }
      }),
    );

    setProgress(null);

    // Stanna kvar och visa felen om inget gick igenom
    if (failed.length === files.length) {
      setErrors(failed);
      return;
    }

    setErrors(failed);

    if (failed.length === 0) {
      router.push("/review");
    }
  }

  return (
    <div className="flex max-w-md flex-col items-end gap-2">
      <input
        ref={inputRef}
        type="file"
        multiple
        accept="application/pdf,image/jpeg,image/png,image/webp"
        className="hidden"
        onChange={(e) => {
          const files = Array.from(e.target.files ?? []);

          if (files.length > 0) {
            upload(files);
          }

          e.target.value = "";
        }}
      />

      <button
        onClick={() => inputRef.current?.click()}
        disabled={progress !== null}
        className="inline-flex items-center gap-2 rounded-2xl bg-[#3A281B] px-5 py-3 text-sm font-medium text-white transition hover:opacity-90 disabled:opacity-50"
      >
        <Upload size={16} />
        {progress ? `Laddar upp ${progress.done} av ${progress.total}...` : label}
      </button>

      {errors.length > 0 && (
        <div className="text-right text-sm text-red-600">
          {errors.slice(0, 5).map((error) => (
            <p key={error}>{error}</p>
          ))}
          {errors.length > 5 && <p>och {errors.length - 5} till.</p>}
        </div>
      )}
    </div>
  );
}
