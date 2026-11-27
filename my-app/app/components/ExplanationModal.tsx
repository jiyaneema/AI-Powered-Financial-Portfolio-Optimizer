'use client';

import { useEffect, useRef } from 'react';
import { HiArrowPath, HiSparkles, HiXMark } from 'react-icons/hi2';
import type { Explanation } from '@/lib/types';
import ExplanationText from './ExplanationText';
import Spinner from './ui/Spinner';

interface ExplanationModalProps {
  readonly isOpen: boolean;
  readonly onClose: () => void;
  readonly explanation: Explanation;
  readonly onRetry: () => void;
  readonly isRetrying: boolean;
}

const FOCUSABLE =
  'a[href], button:not([disabled]), textarea, input, select, [tabindex]:not([tabindex="-1"])';

const REASON_COPY: Record<string, string> = {
  not_configured:
    'No language-model key is configured on the backend, so there is no narrative to show. Every number on this page was still produced by the optimizer.',
  timeout: 'The narrative took longer than eight seconds to generate and was dropped.',
  upstream_error: 'The language model returned an error while writing the narrative.',
  quota_exceeded: 'The language-model quota for this deployment is exhausted.',
  blocked: 'The language model declined to answer for this request.',
};

function reasonCopy(reason: string | null): string {
  if (reason === null) return 'The narrative is unavailable for this request.';
  return REASON_COPY[reason] ?? `The narrative is unavailable for this request (${reason}).`;
}

/** A missing key cannot be fixed by asking again, so no retry is offered for it. */
function isRetryable(reason: string | null): boolean {
  return reason !== 'not_configured';
}

/**
 * Accessible dialog for the LLM narrative.
 *
 * Owns the full modal contract: labelled dialog role, Escape to dismiss, Tab
 * cycling confined to the panel, focus restored to whatever opened it, body
 * scroll locked while open, and backdrop click to close.
 */
export default function ExplanationModal({
  isOpen,
  onClose,
  explanation,
  onRetry,
  isRetrying,
}: ExplanationModalProps) {
  const panelRef = useRef<HTMLDivElement>(null);
  const closeButtonRef = useRef<HTMLButtonElement>(null);
  const triggerRef = useRef<Element | null>(null);

  useEffect(() => {
    if (!isOpen) return undefined;

    triggerRef.current = document.activeElement;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    closeButtonRef.current?.focus();

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        event.preventDefault();
        onClose();
        return;
      }
      if (event.key !== 'Tab') return;

      const panel = panelRef.current;
      if (panel === null) return;
      const focusable = [...panel.querySelectorAll<HTMLElement>(FOCUSABLE)];
      if (focusable.length === 0) return;

      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (first === undefined || last === undefined) return;

      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }

    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('keydown', handleKeyDown);
      document.body.style.overflow = previousOverflow;
      const trigger = triggerRef.current;
      if (trigger instanceof HTMLElement) trigger.focus();
    };
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div
        className="absolute inset-0 bg-canvas-deep/80 backdrop-blur-sm"
        onClick={onClose}
        aria-hidden="true"
      />

      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="explanation-modal-title"
        className="panel relative z-10 flex max-h-[85vh] w-full max-w-2xl flex-col overflow-hidden p-0"
      >
        <header className="flex items-start gap-4 border-b border-edge p-5 sm:p-6">
          <span className="brand-gradient flex h-11 w-11 shrink-0 items-center justify-center rounded-tile text-canvas-deep">
            <HiSparkles className="h-6 w-6" aria-hidden="true" />
          </span>
          <div className="min-w-0 flex-1">
            <h2 id="explanation-modal-title" className="text-xl font-semibold text-ink">
              Why this allocation
            </h2>
            <p className="mt-1 text-sm leading-6 text-ink-muted">
              {explanation.model === null
                ? 'Narrative written from the numbers the optimizer already produced.'
                : `Written by ${explanation.model} from the numbers the optimizer already produced — it cannot change any of them.`}
            </p>
          </div>
          <button
            ref={closeButtonRef}
            type="button"
            onClick={onClose}
            aria-label="Close explanation"
            className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-edge text-ink-muted transition-colors hover:bg-surface-raised hover:text-ink"
          >
            <HiXMark className="h-5 w-5" aria-hidden="true" />
          </button>
        </header>

        <div className="min-h-0 flex-1 overflow-y-auto p-5 sm:p-6">
          {explanation.available && explanation.text !== null && explanation.text.length > 0 ? (
            <ExplanationText text={explanation.text} />
          ) : (
            <div className="flex flex-col items-start gap-4 rounded-card border border-edge bg-surface-sunken/60 p-5">
              <p className="text-sm leading-7 text-ink-muted">{reasonCopy(explanation.reason)}</p>
              {isRetryable(explanation.reason) && (
                <button
                  type="button"
                  onClick={onRetry}
                  disabled={isRetrying}
                  className="inline-flex items-center gap-2 rounded-full border border-edge-strong px-4 py-2 text-sm font-semibold text-ink transition-colors hover:bg-surface-raised disabled:opacity-60"
                >
                  {isRetrying ? (
                    <Spinner className="h-4 w-4" label="Requesting narrative" />
                  ) : (
                    <HiArrowPath className="h-4 w-4" aria-hidden="true" />
                  )}
                  {isRetrying ? 'Asking again…' : 'Try again'}
                </button>
              )}
            </div>
          )}
        </div>

        <footer className="flex justify-end border-t border-edge p-4 sm:px-6">
          <button
            type="button"
            onClick={onClose}
            className="brand-gradient inline-flex items-center justify-center rounded-full px-5 py-2.5 text-sm font-semibold text-canvas-deep transition-transform hover:-translate-y-0.5"
          >
            Close
          </button>
        </footer>
      </div>
    </div>
  );
}
