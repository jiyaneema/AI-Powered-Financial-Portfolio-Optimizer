import type { RiskTolerance } from '@/lib/types';

interface RiskToleranceFieldProps {
  readonly value: RiskTolerance | null;
  readonly onChange: (value: RiskTolerance) => void;
  readonly error?: string;
  readonly disabled: boolean;
}

interface Option {
  readonly value: RiskTolerance;
  readonly label: string;
  readonly objective: string;
}

/** SPEC §3 — each profile maps to a different optimization objective. */
const OPTIONS: readonly Option[] = [
  { value: 'low', label: 'Low', objective: 'Minimise variance' },
  { value: 'medium', label: 'Medium', objective: 'Maximise Sharpe ratio' },
  { value: 'high', label: 'High', objective: 'Maximise return under a volatility budget' },
];

/**
 * Native radio group — no default selection, because the profile decides the
 * entire objective and silently assuming "medium" would be a fabricated input.
 */
export default function RiskToleranceField({
  value,
  onChange,
  error,
  disabled,
}: RiskToleranceFieldProps) {
  const describedBy = error !== undefined ? 'risk-tolerance-error' : undefined;

  return (
    <fieldset
      className="flex flex-col gap-2 border-0 p-0"
      aria-invalid={error !== undefined}
      aria-describedby={describedBy}
      disabled={disabled}
    >
      <legend className="text-sm font-semibold text-ink">Risk tolerance</legend>
      <p className="text-xs leading-5 text-ink-faint">
        This picks the objective the solver optimises, not just a label.
      </p>

      {/* Three across only while the form is full width; the `xl` dashboard rail
          is 22rem, too narrow to set these side by side legibly. */}
      <div className="mt-1 grid gap-2 sm:grid-cols-3 xl:grid-cols-1">
        {OPTIONS.map((option) => (
          <label
            key={option.value}
            className={`flex cursor-pointer flex-col gap-1 rounded-tile border px-3.5 py-3 transition-colors has-[:checked]:border-brand-400 has-[:checked]:bg-brand-400/12 has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-brand-300 xl:flex-row xl:items-baseline xl:justify-between xl:gap-4 ${
              error !== undefined ? 'border-critical/70' : 'border-edge'
            } hover:bg-surface-raised/60`}
          >
            <input
              type="radio"
              name="risk_tolerance"
              value={option.value}
              className="sr-only"
              checked={value === option.value}
              onChange={() => onChange(option.value)}
              disabled={disabled}
            />
            <span className="shrink-0 text-sm font-semibold text-ink">{option.label}</span>
            <span className="text-xs leading-5 text-ink-muted xl:text-right">
              {option.objective}
            </span>
          </label>
        ))}
      </div>

      {error !== undefined && (
        <p id="risk-tolerance-error" role="alert" className="text-xs font-medium text-critical">
          {error}
        </p>
      )}
    </fieldset>
  );
}
