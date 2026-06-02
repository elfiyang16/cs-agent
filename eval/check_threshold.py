"""Check evaluation results against quality thresholds."""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

_BASE_DIR = Path(__file__).resolve().parent.parent

THRESHOLDS: dict[str, float] = {
    "faq": 0.7,
    "tool_calling": 0.7,
    "edge_case": 0.6,
    "adversarial": 0.6,
    "overall": 0.7,
}


def check_threshold(results_path: Path | None = None) -> bool:
    """Return True when all category and overall thresholds pass."""
    if results_path is None:
        results_path = _BASE_DIR / "eval" / "results.json"

    if not results_path.exists():
        print(f"Result file not found: {results_path}")
        print("Run `python eval/run_eval.py` first.")
        return False

    results: list[dict] = json.loads(results_path.read_text(encoding="utf-8"))

    category_scores: dict[str, list[float]] = defaultdict(list)
    all_scores: list[float] = []

    for result in results:
        category_scores[result["category"]].append(result["avg_score"])
        all_scores.append(result["avg_score"])

    category_avgs: dict[str, float] = {
        category: sum(scores) / len(scores) if scores else 0.0
        for category, scores in category_scores.items()
    }
    category_avgs["overall"] = sum(all_scores) / len(all_scores) if all_scores else 0.0

    all_passed = True
    print("=" * 50)
    print("  Quality Threshold Check")
    print("=" * 50)

    for category, threshold in THRESHOLDS.items():
        actual = category_avgs.get(category, 0.0)
        passed = actual >= threshold
        status = "PASS" if passed else "FAIL"
        print(f"  {category:15s}: {actual:.2f} / {threshold:.2f} [{status}]")
        if not passed:
            all_passed = False

    print("=" * 50)
    print(f"  Final result: [{'PASS' if all_passed else 'FAIL'}]")
    print("=" * 50)
    return all_passed


if __name__ == "__main__":
    sys.exit(0 if check_threshold() else 1)
