"use client";

const MONTHS = [
  "Januari", "Februari", "Mars", "April", "Maj", "Juni",
  "Juli", "Augusti", "September", "Oktober", "November", "December",
];

// Periodvärden: "Q1".."Q4", "M1".."M12" eller "Y"
export function periodRange(year: number, period: string): [string, string] {
  const pad = (n: number) => String(n).padStart(2, "0");
  const lastDay = (month: number) => new Date(year, month, 0).getDate();

  let firstMonth = 1;
  let lastMonth = 12;

  if (period.startsWith("Q")) {
    const quarter = Number(period.slice(1));
    firstMonth = (quarter - 1) * 3 + 1;
    lastMonth = firstMonth + 2;
  } else if (period.startsWith("M")) {
    firstMonth = lastMonth = Number(period.slice(1));
  }

  return [
    `${year}-${pad(firstMonth)}-01`,
    `${year}-${pad(lastMonth)}-${pad(lastDay(lastMonth))}`,
  ];
}

const selectClass =
  "rounded-2xl border border-[#EBE5DC] bg-white px-4 py-3 text-sm font-medium text-[#201C18] outline-none";

type PeriodSelectProps = {
  year: number;
  period: string;
  onYearChange: (year: number) => void;
  onPeriodChange: (period: string) => void;
};

export default function PeriodSelect({
  year,
  period,
  onYearChange,
  onPeriodChange,
}: PeriodSelectProps) {
  const currentYear = new Date().getFullYear();

  return (
    <div className="flex gap-3">
      <select
        value={year}
        onChange={(e) => onYearChange(Number(e.target.value))}
        className={selectClass}
      >
        {[currentYear, currentYear - 1, currentYear - 2].map((y) => (
          <option key={y} value={y}>
            {y}
          </option>
        ))}
      </select>

      <select
        value={period}
        onChange={(e) => onPeriodChange(e.target.value)}
        className={selectClass}
      >
        <optgroup label="Kvartal">
          {[1, 2, 3, 4].map((q) => (
            <option key={q} value={`Q${q}`}>
              Kvartal {q}
            </option>
          ))}
        </optgroup>

        <optgroup label="Månad">
          {MONTHS.map((name, i) => (
            <option key={name} value={`M${i + 1}`}>
              {name}
            </option>
          ))}
        </optgroup>

        <option value="Y">Helår</option>
      </select>
    </div>
  );
}
