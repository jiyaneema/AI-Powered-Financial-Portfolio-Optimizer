/**
 * Values the charts need that SPEC §7 does not ship as its own field.
 *
 * Everything here is a pure rearrangement of data the API already returned — no
 * field is invented, no number is estimated. Each function names the API field
 * it is derived from so the provenance stays auditable.
 */

import type { Allocation, MonteCarlo, MonteCarloPoint, RiskContribution } from './types';

/**
 * Normalises `monte_carlo` into one row per annual point.
 *
 * SPEC §6 lists both `points[]` and `percentiles{...}`. When `points[]` is
 * populated it is used verbatim; otherwise the five parallel percentile arrays
 * are zipped by index, which SPEC §6 defines as annual observations starting at
 * `t = 0`. Derived, not invented: no value is changed, only reshaped.
 */
export function monteCarloBands(monteCarlo: MonteCarlo): MonteCarloPoint[] {
  if (monteCarlo.points.length > 0) {
    return monteCarlo.points.map((point, index) => ({
      year: Number.isFinite(point.year) ? point.year : index,
      p10: point.p10,
      p25: point.p25,
      p50: point.p50,
      p75: point.p75,
      p90: point.p90,
    }));
  }

  const { p10, p25, p50, p75, p90 } = monteCarlo.percentiles;
  const length = Math.min(p10.length, p25.length, p50.length, p75.length, p90.length);
  const rows: MonteCarloPoint[] = [];
  for (let index = 0; index < length; index += 1) {
    rows.push({
      year: index,
      p10: p10[index] ?? 0,
      p25: p25[index] ?? 0,
      p50: p50[index] ?? 0,
      p75: p75[index] ?? 0,
      p90: p90[index] ?? 0,
    });
  }
  return rows;
}

/** `risk_contribution[]` ordered by contribution, largest first. */
export function sortedRiskContribution(
  contributions: readonly RiskContribution[],
): RiskContribution[] {
  return [...contributions].sort((left, right) => right.contribution - left.contribution);
}

/** `allocation[]` without the zeroed-out holdings SPEC §3.4 step 2 produced. */
export function fundedAllocation(allocation: readonly Allocation[]): Allocation[] {
  return allocation.filter((entry) => entry.weight_pct > 0);
}

/** Sum of `allocation[].amount`, which SPEC §4 guarantees equals `inputs.amount`. */
export function totalInvested(allocation: readonly Allocation[]): number {
  return allocation.reduce((sum, entry) => sum + entry.amount, 0);
}
