import Link from "next/link";
import { Fragment } from "react";

// Enkel rendering av det assistenten skriver: stycken, punktlistor,
// **fetstil** och länkar. Bara interna länkar (som börjar med /) blir klickbara.
const INLINE = /(\[[^\]]+\]\([^)]+\)|\*\*[^*]+\*\*)/g;

function renderInline(text: string) {
  return text.split(INLINE).map((part, i) => {
    const link = part.match(/^\[([^\]]+)\]\(([^)]+)\)$/);

    if (link) {
      const [, label, href] = link;

      return href.startsWith("/") ? (
        <Link
          key={i}
          href={href}
          className="font-medium text-[#201C18] underline underline-offset-4 hover:opacity-70"
        >
          {label}
        </Link>
      ) : (
        <Fragment key={i}>{label}</Fragment>
      );
    }

    if (part.startsWith("**") && part.endsWith("**")) {
      return <strong key={i}>{part.slice(2, -2)}</strong>;
    }

    return <Fragment key={i}>{part}</Fragment>;
  });
}

export default function MessageText({ text }: { text: string }) {
  const blocks: { list: boolean; lines: string[] }[] = [];

  for (const raw of text.split("\n")) {
    const line = raw.trimEnd();
    const bullet = line.match(/^\s*[-*•]\s+(.*)$/);

    if (!line.trim()) {
      blocks.push({ list: false, lines: [] });
      continue;
    }

    const last = blocks[blocks.length - 1];

    if (bullet) {
      if (last?.list) last.lines.push(bullet[1]);
      else blocks.push({ list: true, lines: [bullet[1]] });
    } else if (last && !last.list && last.lines.length > 0) {
      last.lines.push(line);
    } else {
      blocks.push({ list: false, lines: [line] });
    }
  }

  return (
    <div className="space-y-3 leading-relaxed">
      {blocks
        .filter((block) => block.lines.length > 0)
        .map((block, i) =>
          block.list ? (
            <ul key={i} className="list-disc space-y-1 pl-5">
              {block.lines.map((line, j) => (
                <li key={j}>{renderInline(line)}</li>
              ))}
            </ul>
          ) : (
            <p key={i}>
              {block.lines.map((line, j) => (
                <Fragment key={j}>
                  {j > 0 && <br />}
                  {renderInline(line)}
                </Fragment>
              ))}
            </p>
          ),
        )}
    </div>
  );
}
