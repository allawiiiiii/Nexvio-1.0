"use client";

import { FormEvent, useEffect, useRef, useState } from "react";
import { ArrowUp, Check, RotateCcw, Sparkles, X } from "lucide-react";

import Header from "@/components/layout/Header";
import Sidebar from "@/components/layout/Sidebar";
import MessageText from "@/components/assistant/MessageText";
import { apiFetch } from "@/lib/api";

type PendingAction = {
  id: string;
  tool: string;
  arguments: Record<string, unknown>;
  summary: string;
  state?: "pending" | "running" | "done" | "cancelled" | "failed";
  result?: string;
};

type Message = {
  role: "user" | "assistant";
  content: string;
  actions?: PendingAction[];
};

const STORAGE_KEY = "nexvio_assistant_chat";

const SUGGESTIONS = [
  "Finns det något som ser konstigt ut i min bokföring?",
  "Hur mycket har jag lagt på IT och programvara i år?",
  "Vilka fakturor är obetalda?",
  "Hur bokför jag en lunch med en kund?",
  "Bokför alla förslag som väntar",
];

function loadMessages(): Message[] {
  try {
    return JSON.parse(sessionStorage.getItem(STORAGE_KEY) ?? "[]");
  } catch {
    return [];
  }
}

export default function AssistantPage() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [thinking, setThinking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loaded, setLoaded] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);

  // Behåll konversationen när man byter sida
  useEffect(() => {
    setMessages(loadMessages());
    setLoaded(true);
  }, []);

  useEffect(() => {
    if (!loaded) {
      return;
    }

    try {
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(messages));
    } catch {
      // Inte kritiskt om det inte går att spara
    }

    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, thinking, loaded]);

  async function send(text: string) {
    const question = text.trim();

    if (!question || thinking) {
      return;
    }

    const history: Message[] = [...messages, { role: "user", content: question }];

    setMessages(history);
    setInput("");
    setError(null);
    setThinking(true);

    try {
      const res = await apiFetch("/assistant/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          messages: history.map(({ role, content }) => ({ role, content })),
        }),
      });

      if (!res) {
        return;
      }

      const data = await res.json().catch(() => null);

      if (!res.ok) {
        setError(data?.detail ?? "Assistenten kunde inte svara.");
        return;
      }

      setMessages([
        ...history,
        {
          role: "assistant",
          content: data.reply,
          actions: data.pending_actions.map((a: PendingAction) => ({ ...a, state: "pending" })),
        },
      ]);
    } catch {
      setError("Kunde inte nå servern.");
    } finally {
      setThinking(false);
    }
  }

  function updateAction(id: string, patch: Partial<PendingAction>) {
    setMessages((current) =>
      current.map((message) => ({
        ...message,
        actions: message.actions?.map((a) => (a.id === id ? { ...a, ...patch } : a)),
      })),
    );
  }

  async function confirm(action: PendingAction) {
    updateAction(action.id, { state: "running" });

    try {
      const res = await apiFetch("/assistant/actions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ tool: action.tool, arguments: action.arguments }),
      });

      if (!res) {
        return;
      }

      const data = await res.json().catch(() => null);

      if (!res.ok) {
        updateAction(action.id, { state: "failed", result: data?.detail ?? "Åtgärden misslyckades." });
        return;
      }

      updateAction(action.id, { state: "done", result: data.message });
    } catch {
      updateAction(action.id, { state: "failed", result: "Kunde inte nå servern." });
    }
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    send(input);
  }

  return (
    <div className="flex min-h-screen flex-col bg-[#FAF8F4] lg:flex-row">
      <Sidebar />

      <main className="flex min-w-0 flex-1 flex-col px-4 py-6 lg:p-10">
        <Header />

        <div className="mb-8 flex flex-wrap items-start justify-between gap-6">
          <div>
            <h1
              className="text-4xl lg:text-5xl text-[#201C18]"
              style={{ fontFamily: "var(--font-serif)" }}
            >
              AI-assistent
            </h1>

            <p className="mt-2 text-[#6B665F]">
              Fråga om din ekonomi, få hjälp med bokföring eller låt Nexvio göra jobbet.
            </p>
          </div>

          {messages.length > 0 && (
            <button
              onClick={() => setMessages([])}
              className="inline-flex items-center gap-2 rounded-2xl border border-[#EBE5DC] bg-white px-4 py-3 text-sm font-medium text-[#6B665F] transition hover:text-[#201C18]"
            >
              <RotateCcw size={16} />
              Ny konversation
            </button>
          )}
        </div>

        <div className="mx-auto flex w-full max-w-3xl flex-1 flex-col">
          <div className="flex-1 space-y-6 pb-6">
            {messages.length === 0 && (
              <div className="rounded-3xl border border-[#EBE5DC] bg-white p-8 shadow-sm">
                <div className="mb-6 flex items-center gap-3">
                  <div className="rounded-2xl bg-[#F4F1EB] p-3">
                    <Sparkles size={20} className="text-[#201C18]" />
                  </div>

                  <p className="text-[#6B665F]">
                    Jag ser dina fakturor, kvitton, verifikationer och banktransaktioner.
                    Ändringar gör jag bara när du bekräftar dem.
                  </p>
                </div>

                <div className="flex flex-wrap gap-2">
                  {SUGGESTIONS.map((suggestion) => (
                    <button
                      key={suggestion}
                      onClick={() => send(suggestion)}
                      className="rounded-2xl border border-[#EBE5DC] bg-[#FCFBF8] px-4 py-2 text-left text-sm text-[#201C18] transition hover:bg-[#F4F1EB]"
                    >
                      {suggestion}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {messages.map((message, i) =>
              message.role === "user" ? (
                <div key={i} className="flex justify-end">
                  <div className="max-w-[80%] whitespace-pre-wrap rounded-3xl bg-[#201C18] px-5 py-3 text-white">
                    {message.content}
                  </div>
                </div>
              ) : (
                <div key={i} className="space-y-3">
                  <div className="max-w-[90%] rounded-3xl border border-[#EBE5DC] bg-white px-5 py-4 text-[#201C18] shadow-sm">
                    <MessageText text={message.content} />
                  </div>

                  {message.actions?.map((action) => (
                    <ActionCard
                      key={action.id}
                      action={action}
                      onConfirm={() => confirm(action)}
                      onCancel={() => updateAction(action.id, { state: "cancelled" })}
                    />
                  ))}
                </div>
              ),
            )}

            {thinking && (
              <div className="inline-flex items-center gap-2 rounded-3xl border border-[#EBE5DC] bg-white px-5 py-4 text-sm text-[#6B665F] shadow-sm">
                <Sparkles size={16} className="animate-pulse" />
                Nexvio tänker...
              </div>
            )}

            {error && (
              <p className="rounded-2xl border border-red-100 bg-red-50 px-5 py-4 text-sm text-red-700">
                {error}
              </p>
            )}

            <div ref={bottomRef} />
          </div>

          <form
            onSubmit={onSubmit}
            className="sticky bottom-6 flex items-end gap-3 rounded-3xl border border-[#EBE5DC] bg-white p-3 shadow-sm"
          >
            <textarea
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  send(input);
                }
              }}
              rows={1}
              placeholder="Fråga Nexvio..."
              className="max-h-40 flex-1 resize-none bg-transparent px-3 py-2 text-[#201C18] outline-none"
            />

            <button
              type="submit"
              disabled={thinking || !input.trim()}
              aria-label="Skicka"
              className="flex h-10 w-10 items-center justify-center rounded-2xl bg-[#201C18] text-white transition hover:opacity-90 disabled:opacity-40"
            >
              <ArrowUp size={18} />
            </button>
          </form>
        </div>
      </main>
    </div>
  );
}

function ActionCard({
  action,
  onConfirm,
  onCancel,
}: {
  action: PendingAction;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  const state = action.state ?? "pending";

  return (
    <div className="max-w-[90%] rounded-3xl border border-amber-100 bg-amber-50 px-5 py-4">
      <p className="text-xs font-medium uppercase tracking-wider text-amber-800">
        Väntar på din bekräftelse
      </p>

      <p className="mt-2 text-sm text-[#201C18]">{action.summary}</p>

      {state === "pending" && (
        <div className="mt-4 flex gap-2">
          <button
            onClick={onConfirm}
            className="inline-flex items-center gap-2 rounded-xl bg-[#201C18] px-4 py-2 text-sm font-medium text-white transition hover:opacity-90"
          >
            <Check size={16} />
            Bekräfta
          </button>

          <button
            onClick={onCancel}
            className="inline-flex items-center gap-2 rounded-xl border border-[#EBE5DC] bg-white px-4 py-2 text-sm font-medium text-[#6B665F] transition hover:text-[#201C18]"
          >
            <X size={16} />
            Avbryt
          </button>
        </div>
      )}

      {state === "running" && <p className="mt-3 text-sm text-[#6B665F]">Utför...</p>}

      {state === "done" && (
        <p className="mt-3 text-sm font-medium text-green-700">✓ {action.result}</p>
      )}

      {state === "failed" && <p className="mt-3 text-sm font-medium text-red-700">{action.result}</p>}

      {state === "cancelled" && <p className="mt-3 text-sm text-[#6B665F]">Avbruten.</p>}
    </div>
  );
}
