"""Compare current eval results against a saved cost baseline."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

_BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_BASE_DIR))
load_dotenv()

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

_QUALITY_REGRESSION_THRESHOLD = 0.05
_BASELINE_PATH = _BASE_DIR / "eval" / "baseline-summary.json"
_AFTER_PATH = _BASE_DIR / "eval" / "after-summary.json"
_RESULT_PATH = _BASE_DIR / "eval" / "cost-eval-result.json"


def _load_baseline() -> dict[str, Any]:
    """Load the saved baseline summary."""
    if not _BASELINE_PATH.exists():
        raise FileNotFoundError("baseline-summary.json is missing. Run eval/run_eval.py first.")
    return json.loads(_BASELINE_PATH.read_text(encoding="utf-8"))


def _delta(before: float | int, after: float | int) -> str:
    """Return percentage delta as a string."""
    if before == 0:
        return "N/A"
    pct = (after - before) / before * 100
    return f"{pct:+.1f}%"


def _safe_get(data: dict[str, Any], *keys: str, default: Any = 0) -> Any:
    """Safely read a nested dictionary value."""
    current: Any = data
    for key in keys:
        if not isinstance(current, dict):
            return default
        current = current.get(key, default)
    return current


def _compare(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """Compare baseline and current summaries."""
    for section in ("quality", "latency_ms", "cost"):
        if section not in before or section not in after:
            raise ValueError(f"Required section missing: {section}")

    before_quality = _safe_get(before, "quality", "overall", default=0.0)
    after_quality = _safe_get(after, "quality", "overall", default=0.0)
    return {
        "model": after.get("model"),
        "n_cases": after.get("n_cases"),
        "quality": {
            "before_overall": before_quality,
            "after_overall": after_quality,
            "delta": _delta(before_quality, after_quality),
            "regression_ok": after_quality >= before_quality - _QUALITY_REGRESSION_THRESHOLD,
        },
        "latency_ms": {
            "before_avg": _safe_get(before, "latency_ms", "avg"),
            "after_avg": _safe_get(after, "latency_ms", "avg"),
            "delta": _delta(_safe_get(before, "latency_ms", "avg"), _safe_get(after, "latency_ms", "avg")),
            "before_p95": _safe_get(before, "latency_ms", "p95"),
            "after_p95": _safe_get(after, "latency_ms", "p95"),
        },
        "cost": {
            "before_avg_total_tokens": _safe_get(before, "cost", "avg_total_tokens"),
            "after_avg_total_tokens": _safe_get(after, "cost", "avg_total_tokens"),
            "token_delta": _delta(_safe_get(before, "cost", "avg_total_tokens"), _safe_get(after, "cost", "avg_total_tokens")),
            "before_avg_cost_usd": _safe_get(before, "cost", "avg_cost_usd"),
            "after_avg_cost_usd": _safe_get(after, "cost", "avg_cost_usd"),
            "cost_delta": _delta(_safe_get(before, "cost", "avg_cost_usd"), _safe_get(after, "cost", "avg_cost_usd")),
            "before_proj_per_1k": _safe_get(before, "cost", "projected_cost_per_1k_messages_usd"),
            "after_proj_per_1k": _safe_get(after, "cost", "projected_cost_per_1k_messages_usd"),
        },
    }


def _print_comparison(comparison: dict[str, Any]) -> None:
    """Print a readable comparison report."""
    print("\n" + "=" * 60)
    print("  Cost Optimization Comparison")
    print("=" * 60)
    quality = comparison["quality"]
    print(f"\n  [quality] regression tolerance: -{_QUALITY_REGRESSION_THRESHOLD * 100:.0f}%")
    print(f"    before: {quality['before_overall']:.3f} -> after: {quality['after_overall']:.3f} ({quality['delta']})")
    print(f"    regression check: {'PASS' if quality['regression_ok'] else 'FAIL'}")
    latency = comparison["latency_ms"]
    print("\n  [latency]")
    print(f"    avg: {latency['before_avg']}ms -> {latency['after_avg']}ms ({latency['delta']})")
    print(f"    p95: {latency['before_p95']}ms -> {latency['after_p95']}ms")
    cost = comparison["cost"]
    print("\n  [tokens/cost]")
    print(f"    avg tokens: {cost['before_avg_total_tokens']} -> {cost['after_avg_total_tokens']} ({cost['token_delta']})")
    print(f"    avg cost: ${cost['before_avg_cost_usd']:.6f} -> ${cost['after_avg_cost_usd']:.6f} ({cost['cost_delta']})")
    print(f"    /1k messages: ${cost['before_proj_per_1k']:.4f} -> ${cost['after_proj_per_1k']:.4f}")
    print("=" * 60)


async def main() -> int:
    """Run current evals and compare against the saved baseline."""
    baseline = _load_baseline()
    print(f"Loaded baseline (model: {baseline.get('model')}, cases: {baseline.get('n_cases')})")

    from eval.run_eval import run_evaluation

    print("\nRunning current agent evaluation...")
    await run_evaluation()

    after = json.loads(_BASELINE_PATH.read_text(encoding="utf-8"))
    _AFTER_PATH.write_text(json.dumps(after, ensure_ascii=False, indent=2), encoding="utf-8")
    _BASELINE_PATH.write_text(json.dumps(baseline, ensure_ascii=False, indent=2), encoding="utf-8")

    comparison = _compare(baseline, after)
    _print_comparison(comparison)
    _RESULT_PATH.write_text(json.dumps(comparison, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nComparison saved: {_RESULT_PATH}")
    return 0 if comparison["quality"]["regression_ok"] else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
