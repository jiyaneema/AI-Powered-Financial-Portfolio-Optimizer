/**
 * The only module that talks to the optimizer API.
 *
 * Every failure mode in SPEC §8 is turned into an {@link ApiRequestError} that
 * carries the server's `code` and `request_id`, so the UI can show the user a
 * sentence and show an interviewer a correlation id.
 */

import type {
  ApiError,
  Explanation,
  ExplainRequest,
  OptimizeRequest,
  OptimizeResponse,
} from './types';

const DEFAULT_BASE_URL = 'http://localhost:8000';
const REQUEST_TIMEOUT_MS = 30_000;

const OPTIMIZE_PATH = '/api/v1/optimize';
const EXPLAIN_PATH = '/api/v1/explain';

const UNREACHABLE_MESSAGE =
  'Cannot reach the optimizer API — is the backend running on port 8000?';
const TIMEOUT_MESSAGE =
  'The optimizer took longer than 30 seconds to respond. It may be fetching live market data — try again.';
const MALFORMED_MESSAGE =
  'The optimizer replied with something this app could not read. Check that NEXT_PUBLIC_API_URL points at the FastAPI backend.';

/** Resolved once per call so a `.env.local` change needs no code change. */
export function apiBaseUrl(): string {
  const configured = process.env.NEXT_PUBLIC_API_URL;
  if (configured === undefined || configured.length === 0) return DEFAULT_BASE_URL;
  return configured.replace(/\/+$/, '');
}

/** A typed failure from the optimizer, or from the attempt to reach it. */
export class ApiRequestError extends Error {
  /** SPEC §8 `error.code`, or a client-side code such as `NETWORK_UNREACHABLE`. */
  readonly code: string;
  /** SPEC §8 `error.request_id` when the server produced one. */
  readonly requestId: string | null;
  /** HTTP status, or `null` when the request never completed. */
  readonly status: number | null;
  readonly details: unknown;

  constructor(params: {
    code: string;
    message: string;
    requestId?: string | null;
    status?: number | null;
    details?: unknown;
  }) {
    super(params.message);
    this.name = 'ApiRequestError';
    this.code = params.code;
    this.requestId = params.requestId ?? null;
    this.status = params.status ?? null;
    this.details = params.details ?? null;
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

function asString(value: unknown): string | null {
  return typeof value === 'string' && value.length > 0 ? value : null;
}

/** Reads the SPEC §8 envelope `{ error: { code, message, details, request_id } }`. */
function parseErrorEnvelope(body: unknown): ApiError | null {
  if (!isRecord(body) || !isRecord(body.error)) return null;
  const code = asString(body.error.code);
  const message = asString(body.error.message);
  if (code === null || message === null) return null;
  return {
    code,
    message,
    details: body.error.details ?? null,
    request_id: asString(body.error.request_id) ?? '',
  };
}

/** Flattens FastAPI's 422 `{ detail: [{ loc, msg }] }` into one sentence. */
function parseValidationDetail(body: unknown): string | null {
  if (!isRecord(body) || !Array.isArray(body.detail)) return null;
  const messages = body.detail
    .map((entry) => (isRecord(entry) ? asString(entry.msg) : null))
    .filter((message): message is string => message !== null);
  if (messages.length === 0) return null;
  return messages.join(' · ');
}

function errorFromResponse(status: number, body: unknown): ApiRequestError {
  const envelope = parseErrorEnvelope(body);
  if (envelope !== null) {
    return new ApiRequestError({
      code: envelope.code,
      message: envelope.message,
      requestId: envelope.request_id.length > 0 ? envelope.request_id : null,
      status,
      details: envelope.details,
    });
  }

  const validation = parseValidationDetail(body);
  if (validation !== null) {
    return new ApiRequestError({
      code: 'VALIDATION_FAILED',
      message: `The optimizer rejected these inputs: ${validation}`,
      status,
      details: body,
    });
  }

  return new ApiRequestError({
    code: 'UNEXPECTED_STATUS',
    message: `The optimizer returned HTTP ${status}.`,
    status,
    details: body,
  });
}

function errorFromThrown(thrown: unknown): ApiRequestError {
  if (thrown instanceof ApiRequestError) return thrown;
  if (thrown instanceof DOMException && thrown.name === 'AbortError') {
    return new ApiRequestError({ code: 'REQUEST_TIMEOUT', message: TIMEOUT_MESSAGE });
  }
  return new ApiRequestError({
    code: 'NETWORK_UNREACHABLE',
    message: UNREACHABLE_MESSAGE,
    details: thrown instanceof Error ? thrown.message : null,
  });
}

/**
 * POSTs `body` to `path` and returns the parsed JSON as `unknown`.
 *
 * Validation of the payload shape is the caller's job — this function owns the
 * transport concerns only: timeout, transport failure, status codes and the
 * SPEC §8 envelope.
 */
async function postJson(path: string, body: unknown): Promise<unknown> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  try {
    const response = await fetch(`${apiBaseUrl()}${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(body),
      signal: controller.signal,
      cache: 'no-store',
    });

    const text = await response.text();
    let parsed: unknown = null;
    if (text.length > 0) {
      try {
        parsed = JSON.parse(text);
      } catch {
        if (response.ok) {
          throw new ApiRequestError({
            code: 'MALFORMED_RESPONSE',
            message: MALFORMED_MESSAGE,
            status: response.status,
          });
        }
      }
    }

    if (!response.ok) throw errorFromResponse(response.status, parsed);
    return parsed;
  } catch (thrown) {
    throw errorFromThrown(thrown);
  } finally {
    clearTimeout(timer);
  }
}

/**
 * Structural check on the keys the dashboard actually dereferences. A wrong
 * port answering with valid-but-unrelated JSON fails here with a readable
 * message instead of crashing inside a chart.
 */
function isOptimizeResponse(value: unknown): value is OptimizeResponse {
  if (!isRecord(value)) return false;
  return (
    Array.isArray(value.tickers) &&
    Array.isArray(value.allocation) &&
    Array.isArray(value.warnings) &&
    Array.isArray(value.efficient_frontier) &&
    Array.isArray(value.risk_contribution) &&
    isRecord(value.inputs) &&
    isRecord(value.metrics) &&
    isRecord(value.strategy) &&
    isRecord(value.data_window) &&
    isRecord(value.monte_carlo) &&
    isRecord(value.backtest) &&
    isRecord(value.correlation_matrix) &&
    isRecord(value.optimal_point) &&
    isRecord(value.explanation) &&
    typeof value.data_source === 'string'
  );
}

function isExplanation(value: unknown): value is Explanation {
  return isRecord(value) && typeof value.available === 'boolean';
}

/** `/explain` may answer with the explanation bare or nested; accept both. */
function extractExplanation(body: unknown): Explanation | null {
  if (isExplanation(body)) return body;
  if (isRecord(body) && isExplanation(body.explanation)) return body.explanation;
  return null;
}

/** SPEC §7 — runs the optimizer. Throws {@link ApiRequestError} on any failure. */
export async function optimizePortfolio(request: OptimizeRequest): Promise<OptimizeResponse> {
  const body = await postJson(OPTIMIZE_PATH, request);
  if (!isOptimizeResponse(body)) {
    throw new ApiRequestError({ code: 'MALFORMED_RESPONSE', message: MALFORMED_MESSAGE });
  }
  return body;
}

/** SPEC §7 — retries only the narrative, without re-running the optimizer. */
export async function explainPortfolio(request: ExplainRequest): Promise<Explanation> {
  const body = await postJson(EXPLAIN_PATH, request);
  const explanation = extractExplanation(body);
  if (explanation === null) {
    throw new ApiRequestError({ code: 'MALFORMED_RESPONSE', message: MALFORMED_MESSAGE });
  }
  return explanation;
}
