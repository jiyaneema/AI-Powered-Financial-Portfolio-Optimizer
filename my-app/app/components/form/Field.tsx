import type { ReactNode } from 'react';

interface FieldProps {
  readonly id: string;
  readonly label: string;
  readonly hint?: string;
  readonly error?: string;
  readonly children: ReactNode;
}

/** Space-separated id list for the `aria-describedby` of the field's control. */
export function describedBy(id: string, hasHint: boolean, hasError: boolean): string | undefined {
  const ids = [hasHint ? `${id}-hint` : null, hasError ? `${id}-error` : null].filter(
    (value): value is string => value !== null,
  );
  return ids.length > 0 ? ids.join(' ') : undefined;
}

/** Shared input chrome: label, hint, control slot, and the live error message. */
export default function Field({ id, label, hint, error, children }: FieldProps) {
  return (
    <div className="flex flex-col gap-2">
      <label htmlFor={id} className="text-sm font-semibold text-ink">
        {label}
      </label>
      {hint !== undefined && (
        <p id={`${id}-hint`} className="text-xs leading-5 text-ink-faint">
          {hint}
        </p>
      )}
      {children}
      {error !== undefined && (
        <p id={`${id}-error`} role="alert" className="text-xs font-medium leading-5 text-critical">
          {error}
        </p>
      )}
    </div>
  );
}

/** Input/textarea classes, with the invalid state folded in. */
export function controlClasses(hasError: boolean): string {
  const base =
    'w-full rounded-tile border bg-surface-sunken/80 px-4 py-3 text-base text-ink shadow-tile transition-colors placeholder:text-ink-faint focus:outline-none disabled:opacity-60';
  const state = hasError
    ? 'border-critical/70 focus:border-critical'
    : 'border-edge focus:border-brand-400';
  return `${base} ${state}`;
}
