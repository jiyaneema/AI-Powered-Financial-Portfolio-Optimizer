"""Gemini-backed plain-English explanation of numbers already computed.

The single most important rule in this module (SPEC 9.7): **the LLM never
chooses an allocation.** It receives the portfolio the optimizer produced and
is asked to explain it. Nothing it returns can change a number, and if it
fails the response still carries the full numeric result with
`explanation.available: false` and a machine-readable `reason`.

Uses `google-genai`, the current SDK. The end-of-life `google.generativeai`
package is not used anywhere.
"""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from typing import Final

from google import genai
from google.genai import types

from app.config import Settings
from app.schemas import AllocationItem, Explanation, ExplanationReason, Metrics, OptimizeRequest

LOGGER = logging.getLogger(__name__)

_MAX_CACHE_ENTRIES: Final[int] = 128
_MIN_API_DEADLINE_SECONDS: Final[float] = 10.0
# `google-genai` defaults to API version "v1", which rejects a system
# instruction with `400 INVALID_ARGUMENT: Developer instruction is not enabled
# for api version v1`. The guardrails in `_SYSTEM_INSTRUCTION` are what stop the
# model inventing an allocation, so dropping them is not an option; pin v1beta.
_API_VERSION: Final[str] = "v1beta"
_MAX_OUTPUT_TOKENS: Final[int] = 1024
# Reasoning tokens on `gemini-2.5-flash` are billed against `max_output_tokens`,
# so leaving thinking enabled truncated the prose mid-sentence. The task is
# restating supplied numbers, not deriving them, so the budget buys nothing.
_THINKING_BUDGET: Final[int] = 0
_TEMPERATURE: Final[float] = 0.3

_SYSTEM_INSTRUCTION = (
    "You are a careful investment analyst writing for a retail investor. You "
    "are given a portfolio that a mean-variance optimizer has already chosen, "
    "together with its computed statistics. Your job is to EXPLAIN those "
    "numbers in plain English. You must not propose a different allocation, "
    "change any number, add any figure that is not given to you, or give "
    "personalised financial advice. Write 3 short paragraphs, no headings, no "
    "bullet points, no markdown. Refer to holdings by ticker. Mention one "
    "genuine limitation of the analysis in the final paragraph."
)

_CACHE: dict[str, Explanation] = {}


@dataclass(frozen=True, slots=True)
class ExplanationContext:
    """Everything the model is allowed to see.

    Attributes:
        inputs: The investor's mandate.
        allocation: The portfolio the optimizer chose, already rounded.
        metrics: The portfolio's recomputed statistics.
    """

    inputs: OptimizeRequest
    allocation: list[AllocationItem]
    metrics: Metrics


@lru_cache(maxsize=4)
def _client(api_key: str, timeout_seconds: float) -> genai.Client:
    """Build and memoise one Gemini client per credential.

    The HTTP deadline is clamped up to ``_MIN_API_DEADLINE_SECONDS`` because the
    Gemini API rejects shorter deadlines outright with
    ``400 INVALID_ARGUMENT: Manually set deadline 8s is too short. Minimum
    allowed deadline is 10s.`` Clamping only affects the deadline advertised to
    Google; the caller's own budget is still enforced client-side by the
    wall-clock guard in :func:`_generate`, so a configured timeout below the
    floor still aborts on time locally.

    Args:
        api_key: Gemini API key.
        timeout_seconds: Per-request HTTP timeout.

    Returns:
        A client reused across requests, so TLS setup is paid once.
    """
    deadline_seconds = max(timeout_seconds, _MIN_API_DEADLINE_SECONDS)
    return genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            api_version=_API_VERSION,
            timeout=int(deadline_seconds * 1000),
        ),
    )


def init_client(settings: Settings) -> None:
    """Warm the Gemini client at application startup.

    Args:
        settings: Process settings. A missing key makes this a no-op.
    """
    if settings.llm_configured:
        _client(settings.google_api_key, settings.llm_timeout_seconds)


def cache_key(context: ExplanationContext) -> str:
    """Derive the explanation cache key (SPEC 9.4).

    Keyed by the inputs plus the *rounded* metrics, so two requests that
    produce the same displayed portfolio share one generated paragraph.
    Rehearsing a demo therefore warms the cache without faking the text.

    Args:
        context: Inputs, allocation and metrics.

    Returns:
        A hex digest.
    """
    rounded = (
        f"{context.metrics.expected_annual_return:.4f}"
        f"{context.metrics.annual_volatility:.4f}"
        f"{context.metrics.sharpe_ratio:.4f}"
    )
    holdings = ";".join(
        f"{item.ticker}:{item.weight_pct:.1f}" for item in context.allocation
    )
    payload = (
        f"{context.inputs.model_dump_json()}|{rounded}|{holdings}"
    )
    return sha256(payload.encode("utf-8")).hexdigest()


def build_prompt(context: ExplanationContext) -> str:
    """Render the prompt: the optimizer's numbers, and an instruction to explain.

    Args:
        context: Inputs, allocation and metrics.

    Returns:
        The user-turn prompt text.
    """
    holdings = "\n".join(
        f"- {item.ticker} ({item.name}, {item.asset_class}): "
        f"{item.weight_pct:.1f}% = ${item.amount:,.2f}"
        for item in context.allocation
        if item.weight_pct > 0.0
    )
    metrics = context.metrics
    return (
        f"Investor mandate: ${context.inputs.amount:,.2f} to invest, a "
        f"{context.inputs.time_horizon}-year horizon, {context.inputs.risk_tolerance} "
        f"risk tolerance, and the stated goal \"{context.inputs.goal}\".\n\n"
        f"The portfolio the optimizer selected:\n{holdings}\n\n"
        f"Its computed statistics:\n"
        f"- expected annual return: {metrics.expected_annual_return:.2%}\n"
        f"- annual volatility: {metrics.annual_volatility:.2%}\n"
        f"- Sharpe ratio: {metrics.sharpe_ratio:.2f} "
        f"(risk-free rate {metrics.risk_free_rate:.2%})\n"
        f"- diversification score: {metrics.diversification_score:.2f} "
        f"(fraction of weighted-average volatility removed by diversification)\n"
        f"- effective holdings: {metrics.effective_holdings:.1f} "
        f"(equivalent number of equal-weight positions)\n\n"
        "Explain why this allocation is a reasonable fit for that mandate, what "
        "the statistics mean, and what the investor should keep in mind."
    )


def _classify(exc: BaseException) -> ExplanationReason:
    """Map an SDK exception onto the SPEC 8 reason taxonomy.

    The exception text is inspected only to choose a reason and is never
    returned to the client.

    Args:
        exc: The exception raised by the SDK.

    Returns:
        The reason reported in `explanation.reason`.
    """
    signature = f"{type(exc).__name__} {exc}".lower()
    if "quota" in signature or "429" in signature or "resource_exhausted" in signature:
        return "quota_exceeded"
    if "safety" in signature or "blocked" in signature or "prohibited" in signature:
        return "blocked"
    return "upstream_error"


def _unavailable(reason: ExplanationReason) -> Explanation:
    """Build the degraded explanation payload for a given reason."""
    return Explanation(available=False, text=None, model=None, reason=reason)


def _generate(context: ExplanationContext, settings: Settings) -> Explanation:
    """Call Gemini once, inside its own hard timeout.

    Args:
        context: Inputs, allocation and metrics.
        settings: Process settings supplying the key, model and timeout.

    Returns:
        The generated explanation, or a degraded payload naming the failure.
    """
    client = _client(settings.google_api_key, settings.llm_timeout_seconds)
    config = types.GenerateContentConfig(
        system_instruction=_SYSTEM_INSTRUCTION,
        temperature=_TEMPERATURE,
        max_output_tokens=_MAX_OUTPUT_TOKENS,
        thinking_config=types.ThinkingConfig(thinking_budget=_THINKING_BUDGET),
    )
    executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="explainer")
    try:
        future = executor.submit(
            client.models.generate_content,
            model=settings.gemini_model,
            contents=build_prompt(context),
            config=config,
        )
        response = future.result(timeout=settings.llm_timeout_seconds)
    except FutureTimeout:
        LOGGER.warning("explanation exceeded its %.1fs budget", settings.llm_timeout_seconds)
        return _unavailable("timeout")
    except Exception as exc:
        reason = _classify(exc)
        LOGGER.warning("explanation failed (%s)", reason, exc_info=True)
        return _unavailable(reason)
    finally:
        executor.shutdown(wait=False)

    text = (response.text or "").strip()
    if not text:
        LOGGER.warning("explanation came back empty; treating it as a safety block")
        return _unavailable("blocked")
    return Explanation(
        available=True, text=text, model=settings.gemini_model, reason=None
    )


def explain(context: ExplanationContext, settings: Settings) -> Explanation:
    """Return a cached or freshly generated explanation.

    Args:
        context: Inputs, allocation and metrics.
        settings: Process settings.

    Returns:
        An `Explanation`. This function never raises: a failure is reported as
        `available: false` with a reason, because the numeric result is valid
        either way.
    """
    if not settings.llm_configured:
        return _unavailable("not_configured")

    key = cache_key(context)
    cached = _CACHE.get(key)
    if cached is not None:
        return cached

    explanation = _generate(context, settings)
    if explanation.available:
        if len(_CACHE) >= _MAX_CACHE_ENTRIES:
            _CACHE.pop(next(iter(_CACHE)))
        _CACHE[key] = explanation
    return explanation


def cached_explanations() -> int:
    """Return the number of explanations currently memoised."""
    return len(_CACHE)
