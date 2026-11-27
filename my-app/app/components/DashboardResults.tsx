'use client';

import { useState } from 'react';
import toast from 'react-hot-toast';
import { HiSparkles } from 'react-icons/hi2';
import { ApiRequestError, explainPortfolio } from '@/lib/api';
import type { Explanation, OptimizeResponse } from '@/lib/types';
import DataSourceBanner from './DataSourceBanner';
import DataWindowNote from './DataWindowNote';
import ExplanationModal from './ExplanationModal';
import KpiTiles from './KpiTiles';
import StrategyPanel from './StrategyPanel';
import AllocationDonut from './charts/AllocationDonut';
import BacktestChart from './charts/BacktestChart';
import CorrelationHeatmap from './charts/CorrelationHeatmap';
import EfficientFrontierChart from './charts/EfficientFrontierChart';
import MonteCarloFanChart from './charts/MonteCarloFanChart';
import RiskContributionBars from './charts/RiskContributionBars';
import Reveal from './ui/Reveal';
import Spinner from './ui/Spinner';

interface DashboardResultsProps {
  readonly response: OptimizeResponse;
}

/** Success state: every panel below is driven by `response`, with no fallbacks. */
export default function DashboardResults({ response }: DashboardResultsProps) {
  const [explanation, setExplanation] = useState<Explanation>(response.explanation);
  const [isModalOpen, setModalOpen] = useState(false);
  const [isRetrying, setRetrying] = useState(false);

  async function retryExplanation() {
    if (isRetrying) return;
    setRetrying(true);
    try {
      const next = await explainPortfolio({
        inputs: response.inputs,
        allocation: response.allocation,
        metrics: response.metrics,
      });
      setExplanation(next);
      if (next.available) toast.success('Narrative generated.');
      else toast.error('The narrative is still unavailable.');
    } catch (thrown) {
      const message =
        thrown instanceof ApiRequestError ? thrown.message : 'Could not reach the optimizer API.';
      toast.error(message);
    } finally {
      setRetrying(false);
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <Reveal index={0}>
        <DataSourceBanner
          dataSource={response.data_source}
          disclaimer={response.disclaimer}
          warnings={response.warnings}
        />
      </Reveal>

      <Reveal index={1}>
        <KpiTiles metrics={response.metrics} holdingsInUniverse={response.tickers.length} />
      </Reveal>

      <Reveal index={2}>
        <div className="flex flex-col gap-3 rounded-card border border-edge bg-surface-sunken/60 p-4 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-sm leading-6 text-ink-muted">
            Want this in words? The narrative is written from the numbers above — it cannot change
            any of them.
          </p>
          <button
            type="button"
            onClick={() => setModalOpen(true)}
            className="brand-gradient inline-flex shrink-0 items-center justify-center gap-2 rounded-full px-5 py-2.5 text-sm font-semibold text-canvas-deep transition-transform hover:-translate-y-0.5"
          >
            {isRetrying ? (
              <Spinner className="h-4 w-4" label="Requesting narrative" />
            ) : (
              <HiSparkles className="h-4 w-4" aria-hidden="true" />
            )}
            Why this allocation
          </button>
        </div>
      </Reveal>

      <Reveal index={3}>
        <AllocationDonut allocation={response.allocation} tickers={response.tickers} />
      </Reveal>

      <Reveal index={4}>
        <DataWindowNote
          dataWindow={response.data_window}
          generatedAt={response.generated_at}
          requestId={response.request_id}
        />
      </Reveal>

      <div className="grid gap-4 2xl:grid-cols-2">
        <Reveal index={5}>
          <EfficientFrontierChart
            frontier={response.efficient_frontier}
            optimalPoint={response.optimal_point}
          />
        </Reveal>
        <Reveal index={6}>
          <RiskContributionBars
            contributions={response.risk_contribution}
            tickers={response.tickers}
          />
        </Reveal>
      </div>

      <Reveal index={7}>
        <MonteCarloFanChart monteCarlo={response.monte_carlo} />
      </Reveal>

      <Reveal index={8}>
        <BacktestChart backtest={response.backtest} />
      </Reveal>

      <Reveal index={9}>
        <CorrelationHeatmap matrix={response.correlation_matrix} tickers={response.tickers} />
      </Reveal>

      <Reveal index={10}>
        <StrategyPanel strategy={response.strategy} inputs={response.inputs} />
      </Reveal>

      <ExplanationModal
        isOpen={isModalOpen}
        onClose={() => setModalOpen(false)}
        explanation={explanation}
        onRetry={retryExplanation}
        isRetrying={isRetrying}
      />
    </div>
  );
}
