'use client';

import { useState } from 'react';
import toast from 'react-hot-toast';
import { ApiRequestError, optimizePortfolio } from '@/lib/api';
import type { OptimizeRequest, OptimizeResponse } from '@/lib/types';
import DashboardResults from './DashboardResults';
import PortfolioForm from './PortfolioForm';
import EmptyState from './states/EmptyState';
import ErrorState from './states/ErrorState';
import LoadingState from './states/LoadingState';

type ViewState =
  | { readonly status: 'idle' }
  | { readonly status: 'loading' }
  | { readonly status: 'ready'; readonly response: OptimizeResponse }
  | { readonly status: 'error'; readonly error: ApiRequestError };

/**
 * Owns the four dashboard states and the single in-flight request.
 *
 * `lastRequest` is kept so the error state can retry the exact same inputs
 * without the user retyping them.
 */
export default function DashboardClient() {
  const [view, setView] = useState<ViewState>({ status: 'idle' });
  const [lastRequest, setLastRequest] = useState<OptimizeRequest | null>(null);

  async function run(request: OptimizeRequest) {
    if (view.status === 'loading') return;
    setLastRequest(request);
    setView({ status: 'loading' });
    try {
      const response = await optimizePortfolio(request);
      setView({ status: 'ready', response });
      if (response.data_source === 'live') {
        toast.success('Optimized from live market data.');
      } else {
        toast(`Optimized from ${response.data_source} data — see the provenance banner.`, {
          icon: '⚠️',
        });
      }
    } catch (thrown) {
      const error =
        thrown instanceof ApiRequestError
          ? thrown
          : new ApiRequestError({
              code: 'UNKNOWN_FAILURE',
              message: 'Something went wrong before the optimizer could answer.',
            });
      setView({ status: 'error', error });
      toast.error(error.message);
    }
  }

  function retry() {
    if (lastRequest !== null) void run(lastRequest);
  }

  return (
    <div className="grid gap-4 xl:grid-cols-[22rem_minmax(0,1fr)] xl:items-start xl:gap-6">
      <aside className="panel p-5 sm:p-6 xl:sticky xl:top-6">
        <PortfolioForm
          onSubmit={(request) => {
            void run(request);
          }}
          isSubmitting={view.status === 'loading'}
        />
      </aside>

      <div className="min-w-0">
        {view.status === 'idle' && <EmptyState />}
        {view.status === 'loading' && <LoadingState />}
        {view.status === 'error' && (
          <ErrorState
            code={view.error.code}
            message={view.error.message}
            requestId={view.error.requestId}
            onRetry={retry}
          />
        )}
        {view.status === 'ready' && <DashboardResults response={view.response} />}
      </div>
    </div>
  );
}
