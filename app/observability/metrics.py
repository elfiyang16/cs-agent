"""Prometheus metrics used by the agent service."""

from __future__ import annotations

from prometheus_client import Counter, Gauge, Histogram

ai_response_latency_seconds = Histogram(
    "ai_response_latency_seconds",
    "Latency for AI responses in seconds.",
    buckets=(0.5, 1.0, 2.0, 3.0, 5.0, 8.0, 13.0, 21.0, 30.0),
)

ai_token_usage_total = Counter(
    "ai_token_usage_total",
    "Total model token usage by token type.",
    labelnames=("type",),
)

ws_active_connections = Gauge(
    "ws_active_connections",
    "Number of active WebSocket connections.",
)

ai_response_total = Counter(
    "ai_response_total",
    "Total AI responses by status.",
    labelnames=("status",),
)

semantic_cache_hits_total = Counter(
    "semantic_cache_hits_total",
    "Total semantic cache hits.",
)

token_budget_exceeded_total = Counter(
    "token_budget_exceeded_total",
    "Total token budget limit events.",
)


def record_token_usage(token_usage: dict[str, int] | None) -> None:
    """Increment token usage counters from provider metadata."""
    if not token_usage:
        return
    for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
        value = token_usage.get(key)
        if isinstance(value, int) and value > 0:
            ai_token_usage_total.labels(type=key).inc(value)
