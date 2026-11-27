/**
 * Client-side mirror of the SPEC §7 request validation rules.
 *
 * The server is still the authority — this exists so the user learns about a
 * bad input in the same keystroke rather than via a 422 round trip.
 */

import type { OptimizeRequest, RiskTolerance } from './types';

export const AMOUNT_MAX = 1_000_000_000;
export const HORIZON_MIN = 1;
export const HORIZON_MAX = 50;
export const GOAL_MIN_LENGTH = 3;
export const GOAL_MAX_LENGTH = 500;

export type FormField = 'amount' | 'timeHorizon' | 'riskTolerance' | 'goal';

export type FieldErrors = Partial<Record<FormField, string>>;

export interface FormDraft {
  readonly amount: string;
  readonly timeHorizon: string;
  readonly riskTolerance: RiskTolerance | null;
  readonly goal: string;
}

export const EMPTY_DRAFT: FormDraft = {
  amount: '',
  timeHorizon: '',
  riskTolerance: null,
  goal: '',
};

/** Plausible one-click demo inputs, so a walkthrough starts in a single tap. */
export const EXAMPLE_DRAFT: FormDraft = {
  amount: '25000',
  timeHorizon: '12',
  riskTolerance: 'medium',
  goal: 'Grow a house deposit without risking a deep drawdown in the next few years.',
};

/** Strips grouping separators so a pasted "25,000" still parses. */
export function parseAmount(raw: string): number {
  return Number(raw.replace(/[,\s$]/g, ''));
}

export function validateDraft(draft: FormDraft): FieldErrors {
  const errors: FieldErrors = {};

  const amount = parseAmount(draft.amount);
  if (draft.amount.trim().length === 0) {
    errors.amount = 'Enter how much you want to invest.';
  } else if (!Number.isFinite(amount) || amount <= 0) {
    errors.amount = 'Amount must be greater than $0.';
  } else if (amount > AMOUNT_MAX) {
    errors.amount = 'Amount must be $1,000,000,000 or less.';
  }

  const horizon = Number(draft.timeHorizon);
  if (draft.timeHorizon.trim().length === 0) {
    errors.timeHorizon = 'Enter a time horizon in whole years.';
  } else if (!Number.isInteger(horizon)) {
    errors.timeHorizon = 'Time horizon must be a whole number of years.';
  } else if (horizon < HORIZON_MIN || horizon > HORIZON_MAX) {
    errors.timeHorizon = `Time horizon must be between ${HORIZON_MIN} and ${HORIZON_MAX} years.`;
  }

  if (draft.riskTolerance === null) {
    errors.riskTolerance = 'Choose a risk tolerance — it decides the whole objective.';
  }

  const goal = draft.goal.trim();
  if (goal.length < GOAL_MIN_LENGTH) {
    errors.goal = `Describe your goal in at least ${GOAL_MIN_LENGTH} characters.`;
  } else if (goal.length > GOAL_MAX_LENGTH) {
    errors.goal = `Keep your goal under ${GOAL_MAX_LENGTH} characters.`;
  }

  return errors;
}

export function hasErrors(errors: FieldErrors): boolean {
  return Object.keys(errors).length > 0;
}

/**
 * Converts a validated draft into the wire request.
 *
 * Returns `null` when the draft is not valid, so the call site cannot
 * accidentally submit an unchecked payload.
 */
export function toOptimizeRequest(draft: FormDraft): OptimizeRequest | null {
  if (hasErrors(validateDraft(draft)) || draft.riskTolerance === null) return null;
  return {
    amount: parseAmount(draft.amount),
    time_horizon: Number(draft.timeHorizon),
    risk_tolerance: draft.riskTolerance,
    goal: draft.goal.trim(),
  };
}
