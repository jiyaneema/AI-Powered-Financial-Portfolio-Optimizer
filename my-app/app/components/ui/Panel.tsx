import type { ReactNode } from 'react';

interface PanelProps {
  readonly children: ReactNode;
  readonly className?: string;
  readonly as?: 'section' | 'div' | 'aside' | 'article';
}

/** The glass surface every block of the app sits on. One elevation, one radius. */
export default function Panel({ children, className = '', as = 'section' }: PanelProps) {
  const Tag = as;
  return <Tag className={`panel p-5 sm:p-7 ${className}`}>{children}</Tag>;
}

interface PanelHeaderProps {
  readonly eyebrow?: string;
  readonly title: string;
  readonly description?: string;
  readonly actions?: ReactNode;
  readonly headingLevel?: 2 | 3;
  readonly headingId?: string;
}

/** Shared eyebrow + heading + description rhythm so panels line up vertically. */
export function PanelHeader({
  eyebrow,
  title,
  description,
  actions,
  headingLevel = 2,
  headingId,
}: PanelHeaderProps) {
  const Heading = headingLevel === 2 ? 'h2' : 'h3';
  return (
    <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
      <div className="min-w-0">
        {eyebrow !== undefined && <p className="eyebrow">{eyebrow}</p>}
        <Heading
          id={headingId}
          className="mt-2 text-xl font-semibold tracking-tight text-ink sm:text-2xl"
        >
          {title}
        </Heading>
        {description !== undefined && (
          <p className="mt-2 max-w-prose text-sm leading-6 text-ink-muted">{description}</p>
        )}
      </div>
      {actions !== undefined && <div className="shrink-0">{actions}</div>}
    </div>
  );
}
