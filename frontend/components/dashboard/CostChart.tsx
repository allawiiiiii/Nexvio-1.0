import type { Dashboard } from "./types";

const COLORS = ["#3A281B", "#C4A06F", "#E9D7BD", "#C8963E", "#8A5A1E"];

export default function CostChart({ dashboard }: { dashboard: Dashboard | null }) {
  const rows = dashboard?.cost_breakdown ?? [];
  const total = rows.reduce((sum, row) => sum + row.amount, 0);

  const share = (end: number) =>
    (rows.slice(0, end).reduce((sum, row) => sum + row.amount, 0) / total) * 100;

  const gradient = rows
    .map((_, index) => `${COLORS[index % COLORS.length]} ${share(index)}% ${share(index + 1)}%`)
    .join(", ");

  return (
    <section className="rounded-2xl border border-[#EFE9DF] bg-white p-6 shadow-sm">
      <h2 className="font-medium text-[#201C18]">Kostnader denna månad</h2>

      {rows.length === 0 ? (
        <p className="mt-3 text-sm text-[#6B665F]">Inga bokförda kostnader den här månaden.</p>
      ) : (
        <div className="mt-4 flex items-center gap-5">
          <div
            role="img"
            aria-label="Fördelning av månadens kostnader"
            className="relative h-24 w-24 shrink-0 rounded-full"
            style={{ background: `conic-gradient(${gradient})` }}
          >
            <div className="absolute inset-5 rounded-full bg-white" />
          </div>

          <ul className="min-w-0 flex-1 space-y-2 text-sm">
            {rows.map((row, index) => (
              <li key={row.label} className="flex items-center justify-between gap-3">
                <span className="flex min-w-0 items-center gap-2 text-[#201C18]">
                  <span className="h-3 w-3 shrink-0 rounded-sm" style={{ background: COLORS[index % COLORS.length] }} />
                  {row.label}
                </span>
                <span className="whitespace-nowrap text-[#6B665F]">{Math.round((row.amount / total) * 100)} %</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
