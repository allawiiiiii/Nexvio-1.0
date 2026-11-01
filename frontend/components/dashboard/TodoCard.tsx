import Link from "next/link";
import { ArrowRight, BookOpen, CheckCircle2, Clock3, Link2, Receipt } from "lucide-react";

import type { Dashboard } from "./types";

type Todo = {
  icon: React.ReactNode;
  title: string;
  description: string;
  href: string;
};

function plural(count: number, one: string, many: string) {
  return `${count} ${count === 1 ? one : many}`;
}

function buildTodos(dashboard: Dashboard): Todo[] {
  const todos: Todo[] = [];

  if (dashboard.invoices_review_required > 0) {
    todos.push({
      icon: <Clock3 className="text-amber-600" size={20} />,
      title: `Granska ${plural(dashboard.invoices_review_required, "faktura", "fakturor")}`,
      description: "Kontrollera AI:s tolkning och godkänn.",
      href: "/invoices",
    });
  }

  if (dashboard.invoices_without_journal > 0) {
    todos.push({
      icon: <BookOpen className="text-[#201C18]" size={20} />,
      title: `Skapa bokföringsförslag för ${plural(dashboard.invoices_without_journal, "godkänd faktura", "godkända fakturor")}`,
      description: "Öppna fakturan och låt Nexvio föreslå konteringen.",
      href: "/invoices",
    });
  }

  const receiptTodos =
    dashboard.receipts_review_required + dashboard.receipts_without_journal;

  if (receiptTodos > 0) {
    todos.push({
      icon: <Receipt className="text-amber-600" size={20} />,
      title: `Hantera ${plural(receiptTodos, "kvitto", "kvitton")}`,
      description: "Granska kvittot och skapa bokföringsförslag.",
      href: "/receipts",
    });
  }

  if (dashboard.journal_drafts > 0) {
    todos.push({
      icon: <CheckCircle2 className="text-green-600" size={20} />,
      title: `Bokför ${plural(dashboard.journal_drafts, "förslag", "förslag")}`,
      description: "Verifikationerna väntar på ditt godkännande.",
      href: "/journals",
    });
  }

  if (dashboard.transactions_unmatched_outgoing > 0) {
    todos.push({
      icon: <Link2 className="text-[#6B665F]" size={20} />,
      title: `Matcha ${plural(dashboard.transactions_unmatched_outgoing, "utbetalning", "utbetalningar")}`,
      description: "Koppla betalningar från banken till rätt faktura.",
      href: "/transactions",
    });
  }

  return todos;
}

export default function TodoCard({ dashboard }: { dashboard: Dashboard | null }) {
  const todos = dashboard ? buildTodos(dashboard) : [];

  return (
    <section className="mb-8 rounded-3xl border border-[#EBE5DC] bg-white p-8 shadow-sm">
      <h2
        className="text-2xl text-[#201C18]"
        style={{ fontFamily: "var(--font-serif)" }}
      >
        Att göra
      </h2>

      <div className="mt-6 space-y-4">
        {dashboard && todos.length === 0 && (
          <div className="flex items-center gap-3 rounded-2xl bg-[#FCFBF8] p-4">
            <CheckCircle2 className="text-green-600" size={20} />

            <div>
              <p className="font-medium text-[#201C18]">Allt är klart</p>

              <p className="text-sm text-[#6B665F]">
                {dashboard.invoices_total === 0
                  ? "Ladda upp din första faktura för att komma igång."
                  : "Inget väntar på dig just nu."}
              </p>
            </div>
          </div>
        )}

        {todos.map((todo) => (
          <Link
            key={todo.title}
            href={todo.href}
            className="flex items-center justify-between rounded-2xl bg-[#FCFBF8] p-4 transition hover:bg-[#F4F1EB]"
          >
            <div className="flex items-center gap-3">
              {todo.icon}

              <div>
                <p className="font-medium text-[#201C18]">{todo.title}</p>

                <p className="text-sm text-[#6B665F]">{todo.description}</p>
              </div>
            </div>

            <ArrowRight size={18} className="text-[#6B665F]" />
          </Link>
        ))}
      </div>
    </section>
  );
}
