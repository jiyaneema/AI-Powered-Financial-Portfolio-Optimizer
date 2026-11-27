import type { ReactNode } from 'react';

const BULLET = /^\s*[-*•]\s+/;
const HEADING = /^\s*#{1,6}\s+/;

/** Renders `**bold**` spans; everything else passes through as plain text. */
function renderInline(text: string): ReactNode[] {
  return text.split('**').map((chunk, index) =>
    index % 2 === 1 ? (
      <strong key={`${index}-${chunk}`} className="font-semibold text-ink">
        {chunk}
      </strong>
    ) : (
      <span key={`${index}-${chunk}`}>{chunk}</span>
    ),
  );
}

function Block({ block, index }: { block: string; index: number }) {
  const lines = block.split('\n').filter((line) => line.trim().length > 0);
  if (lines.length === 0) return null;

  const isList = lines.every((line) => BULLET.test(line));
  if (isList) {
    return (
      <ul className="flex flex-col gap-2 pl-1">
        {lines.map((line) => (
          <li key={line} className="flex gap-2.5 text-sm leading-7 text-ink-muted">
            <span className="mt-2.5 h-1.5 w-1.5 shrink-0 rounded-full bg-brand-400" aria-hidden="true" />
            <span>{renderInline(line.replace(BULLET, ''))}</span>
          </li>
        ))}
      </ul>
    );
  }

  const firstLine = lines[0] ?? '';
  if (HEADING.test(firstLine)) {
    return (
      <h3 className="text-base font-semibold text-ink">
        {renderInline(firstLine.replace(HEADING, ''))}
      </h3>
    );
  }

  return (
    <p key={index} className="text-sm leading-7 text-ink-muted">
      {renderInline(lines.join(' '))}
    </p>
  );
}

/**
 * Lightweight renderer for the LLM narrative: paragraphs, bullet lists, simple
 * headings and bold runs. Deliberately not a full markdown parser — the field
 * is prose, and a dependency for four syntaxes would not pay for itself.
 */
export default function ExplanationText({ text }: { readonly text: string }) {
  const blocks = text.trim().split(/\n{2,}/);
  return (
    <div className="flex flex-col gap-4">
      {blocks.map((block, index) => (
        <Block key={`${index}-${block.slice(0, 16)}`} block={block} index={index} />
      ))}
    </div>
  );
}
