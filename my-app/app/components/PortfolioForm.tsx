'use client';

import { useState } from 'react';
import { HiArrowRight, HiOutlineBeaker } from 'react-icons/hi2';
import type { OptimizeRequest, RiskTolerance } from '@/lib/types';
import {
  EMPTY_DRAFT,
  EXAMPLE_DRAFT,
  GOAL_MAX_LENGTH,
  HORIZON_MAX,
  HORIZON_MIN,
  hasErrors,
  parseAmount,
  toOptimizeRequest,
  validateDraft,
  type FieldErrors,
  type FormDraft,
  type FormField,
} from '@/lib/validation';
import Field, { controlClasses, describedBy } from './form/Field';
import RiskToleranceField from './form/RiskToleranceField';
import Spinner from './ui/Spinner';

interface PortfolioFormProps {
  readonly onSubmit: (request: OptimizeRequest) => void;
  readonly isSubmitting: boolean;
}

type TouchedFields = Partial<Record<FormField, boolean>>;

/** An error is shown once its field has been visited, or once submit was tried. */
function visibleErrors(
  errors: FieldErrors,
  touched: TouchedFields,
  submitAttempted: boolean,
): FieldErrors {
  if (submitAttempted) return errors;
  const visible: FieldErrors = {};
  for (const [field, message] of Object.entries(errors)) {
    if (touched[field as FormField] === true) visible[field as FormField] = message;
  }
  return visible;
}

export default function PortfolioForm({ onSubmit, isSubmitting }: PortfolioFormProps) {
  const [draft, setDraft] = useState<FormDraft>(EMPTY_DRAFT);
  const [touched, setTouched] = useState<TouchedFields>({});
  const [submitAttempted, setSubmitAttempted] = useState(false);

  const errors = validateDraft(draft);
  const shown = visibleErrors(errors, touched, submitAttempted);

  function update(patch: Partial<FormDraft>) {
    setDraft((current) => ({ ...current, ...patch }));
  }

  function markTouched(field: FormField) {
    setTouched((current) => ({ ...current, [field]: true }));
  }

  function handleAmountBlur() {
    markTouched('amount');
    const parsed = parseAmount(draft.amount);
    if (draft.amount.trim().length > 0 && Number.isFinite(parsed) && parsed > 0) {
      update({ amount: parsed.toLocaleString('en-US') });
    }
  }

  function loadExample() {
    setDraft(EXAMPLE_DRAFT);
    setTouched({});
    setSubmitAttempted(false);
  }

  function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (isSubmitting) return;
    setSubmitAttempted(true);
    const request = toOptimizeRequest(draft);
    if (request === null) return;
    onSubmit(request);
  }

  const goalLength = draft.goal.trim().length;

  return (
    <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="eyebrow">Inputs</p>
          <h2 className="mt-2 text-xl font-semibold tracking-tight text-ink sm:text-2xl">
            Describe the mandate
          </h2>
          <p className="mt-2 max-w-prose text-sm leading-6 text-ink-muted">
            Four inputs. They constrain the optimizer; they never change what the market contains.
          </p>
        </div>
        <button
          type="button"
          onClick={loadExample}
          disabled={isSubmitting}
          className="inline-flex shrink-0 items-center gap-2 rounded-full border border-edge-strong px-3.5 py-2 text-xs font-semibold text-ink-muted transition-colors hover:bg-surface-raised hover:text-ink disabled:opacity-60"
        >
          <HiOutlineBeaker className="h-4 w-4" aria-hidden="true" />
          Load example
        </button>
      </div>

      {/* Single column again at `xl`, where this form sits in a 22rem rail. */}
      <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-1">
        <Field
          id="amount"
          label="Investment amount"
          hint="US dollars, up to $1,000,000,000."
          error={shown.amount}
        >
          <input
            id="amount"
            name="amount"
            type="text"
            inputMode="decimal"
            autoComplete="off"
            placeholder="e.g. 10,000"
            className={controlClasses(shown.amount !== undefined)}
            value={draft.amount}
            onChange={(event) => update({ amount: event.target.value })}
            onBlur={handleAmountBlur}
            aria-invalid={shown.amount !== undefined}
            aria-describedby={describedBy('amount', true, shown.amount !== undefined)}
            disabled={isSubmitting}
          />
        </Field>

        <Field
          id="time-horizon"
          label="Time horizon"
          hint={`Whole years, ${HORIZON_MIN} to ${HORIZON_MAX}.`}
          error={shown.timeHorizon}
        >
          <input
            id="time-horizon"
            name="time_horizon"
            type="number"
            inputMode="numeric"
            min={HORIZON_MIN}
            max={HORIZON_MAX}
            step={1}
            autoComplete="off"
            placeholder="e.g. 10"
            className={controlClasses(shown.timeHorizon !== undefined)}
            value={draft.timeHorizon}
            onChange={(event) => update({ timeHorizon: event.target.value })}
            onBlur={() => markTouched('timeHorizon')}
            aria-invalid={shown.timeHorizon !== undefined}
            aria-describedby={describedBy('time-horizon', true, shown.timeHorizon !== undefined)}
            disabled={isSubmitting}
          />
        </Field>
      </div>

      <RiskToleranceField
        value={draft.riskTolerance}
        onChange={(value: RiskTolerance) => {
          update({ riskTolerance: value });
          markTouched('riskTolerance');
        }}
        error={shown.riskTolerance}
        disabled={isSubmitting}
      />

      <Field
        id="goal"
        label="Investment goal"
        hint={`What the money is for, in your own words. ${goalLength}/${GOAL_MAX_LENGTH} characters.`}
        error={shown.goal}
      >
        <textarea
          id="goal"
          name="goal"
          rows={3}
          maxLength={GOAL_MAX_LENGTH + 40}
          placeholder="e.g. Build a house deposit without risking a deep drawdown in the next few years."
          className={`${controlClasses(shown.goal !== undefined)} min-h-[6.5rem] resize-y`}
          value={draft.goal}
          onChange={(event) => update({ goal: event.target.value })}
          onBlur={() => markTouched('goal')}
          aria-invalid={shown.goal !== undefined}
          aria-describedby={describedBy('goal', true, shown.goal !== undefined)}
          disabled={isSubmitting}
        />
      </Field>

      <button
        type="submit"
        disabled={isSubmitting}
        aria-busy={isSubmitting}
        className="brand-gradient inline-flex w-full items-center justify-center gap-2 rounded-full px-6 py-3.5 text-base font-bold text-canvas-deep shadow-float transition-transform hover:-translate-y-0.5 disabled:translate-y-0 disabled:opacity-70"
      >
        {isSubmitting ? (
          <>
            <Spinner className="h-5 w-5" label="Optimizing" />
            Optimizing…
          </>
        ) : (
          <>
            Run the optimizer
            <HiArrowRight className="h-5 w-5" aria-hidden="true" />
          </>
        )}
      </button>

      {submitAttempted && hasErrors(errors) && (
        <p role="status" className="text-xs text-ink-faint">
          Fix the highlighted fields and run it again.
        </p>
      )}
    </form>
  );
}
