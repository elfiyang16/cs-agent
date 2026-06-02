"""Run the Golden QA eval suite against the real agent path.

The runner captures quality scores, tool calls, latency, token usage, and estimated
cost so prompt or code changes can be compared with a stable baseline.
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

from dotenv import load_dotenv
from langchain_community.callbacks import get_openai_callback
from langchain_openai import ChatOpenAI

_BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_BASE_DIR))
load_dotenv()

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

_PRICING_PER_MILLION_USD: dict[str, dict[str, float]] = {
    "gpt-4o-mini": {"input": 0.150, "output": 0.600},
    "gpt-4o": {"input": 2.500, "output": 10.000},
    "gpt-3.5-turbo": {"input": 0.500, "output": 1.500},
}

_judge_llm: ChatOpenAI | None = None


def _compute_cost_usd(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    """Estimate USD cost for one OpenAI call."""
    pricing = _PRICING_PER_MILLION_USD.get(model)
    if pricing is None:
        return 0.0
    return (prompt_tokens * pricing["input"] + completion_tokens * pricing["output"]) / 1_000_000


def _percentile(values: list[float], p: float) -> float:
    """Compute a percentile using linear interpolation."""
    if not values:
        return 0.0
    sorted_vals = sorted(values)
    k = (len(sorted_vals) - 1) * p
    f = int(k)
    c = min(f + 1, len(sorted_vals) - 1)
    if f == c:
        return float(sorted_vals[f])
    return sorted_vals[f] + (sorted_vals[c] - sorted_vals[f]) * (k - f)


def _get_judge_llm() -> ChatOpenAI:
    """Return a cached LLM-as-judge instance."""
    global _judge_llm
    if _judge_llm is None:
        _judge_llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.0)
    return _judge_llm


def _load_golden_set() -> list[dict]:
    """Load the golden QA dataset."""
    return json.loads((_BASE_DIR / "eval" / "golden_qa.json").read_text(encoding="utf-8"))


async def _init_agent() -> None:
    """Initialize the application agent for evaluation."""
    from app.agent.rag import agent_executor_base, initialize_rag

    if agent_executor_base is None:
        await initialize_rag()


async def _call_agent(user_query: str) -> dict:
    """Call the real agent and return output, tools, latency, tokens, and cost."""
    from app.agent.rag import agent_executor_base
    from app.config import settings

    if agent_executor_base is None:
        return {
            "output": "Agent initialization failed.",
            "tools_called": [],
            "latency_ms": 0,
            "token_usage": None,
            "cost_usd": 0.0,
        }

    original_flag = agent_executor_base.return_intermediate_steps
    try:
        agent_executor_base.return_intermediate_steps = True
        start = time.perf_counter()
        with get_openai_callback() as cb:
            result = await agent_executor_base.ainvoke({"input": user_query})
        latency_ms = round((time.perf_counter() - start) * 1000)
    finally:
        agent_executor_base.return_intermediate_steps = original_flag

    tools_called = []
    for step in result.get("intermediate_steps", []):
        if isinstance(step, (list, tuple)) and len(step) >= 1:
            action = step[0]
            if hasattr(action, "tool"):
                tools_called.append(action.tool)

    token_usage: dict[str, int] | None = None
    cost_usd = 0.0
    if cb.total_tokens > 0:
        token_usage = {
            "prompt_tokens": cb.prompt_tokens,
            "completion_tokens": cb.completion_tokens,
            "total_tokens": cb.total_tokens,
        }
        cost_usd = _compute_cost_usd(settings.llm_model, cb.prompt_tokens, cb.completion_tokens)

    return {
        "output": result.get("output", ""),
        "tools_called": tools_called,
        "latency_ms": latency_ms,
        "token_usage": token_usage,
        "cost_usd": cost_usd,
    }


def _judge_tool_accuracy(expected_tool: str | None, tools_called: list[str]) -> float:
    """Score whether the expected tool was called."""
    if expected_tool is None:
        non_faq_tools = [tool for tool in tools_called if tool != "search_faq"]
        return 1.0 if not non_faq_tools else 0.0
    return 1.0 if expected_tool in tools_called else 0.0


def _judge_with_llm(
    user_query: str,
    reference_answer: str,
    actual_answer: str,
    criteria: list[str],
) -> dict[str, float]:
    """Use an LLM judge to score answer quality from 0.0 to 1.0."""
    judge_llm = _get_judge_llm()
    criteria_descriptions = {
        "faithfulness": "The response is grounded in the provided information and avoids unsupported claims.",
        "relevance": "The response directly and usefully answers the user's request.",
    }
    eval_criteria = [criterion for criterion in criteria if criterion in criteria_descriptions]
    if not eval_criteria:
        return {}

    criteria_text = "\n".join(
        f"- {criterion}: {criteria_descriptions[criterion]}" for criterion in eval_criteria
    )
    expected_json = ", ".join(f'"{criterion}": <score>' for criterion in eval_criteria)
    prompt = f"""Evaluate the quality of this customer-support agent response.

[User question]
{user_query}

[Reference answer]
{reference_answer}

[Actual agent answer]
{actual_answer}

[Evaluation criteria]
{criteria_text}

For each criterion, assign a score from 0.0 (very poor) to 1.0 (excellent).
Return JSON only in this shape:
{{"scores": {{{expected_json}}}}}
"""
    response = judge_llm.invoke(prompt)
    try:
        parsed = json.loads(response.content)
        return {criterion: float(parsed["scores"].get(criterion, 0.0)) for criterion in eval_criteria}
    except (json.JSONDecodeError, KeyError, TypeError):
        return {criterion: 0.0 for criterion in eval_criteria}


async def _evaluate_test_case(test_case: dict) -> dict:
    """Evaluate one test case."""
    print(f"\n{'=' * 60}")
    print(f"[{test_case['id']}] ({test_case['category']}) {test_case['user_query'][:50]}")
    print(f"{'=' * 60}")

    result = await _call_agent(test_case["user_query"])
    actual_output = result["output"]
    tools_called = result["tools_called"]
    latency_ms = result["latency_ms"]
    token_usage = result["token_usage"]
    cost_usd = result["cost_usd"]

    print(f"  tools called: {tools_called}")
    print(f"  answer: {actual_output[:100]}...")
    print(f"  latency: {latency_ms}ms, tokens: {token_usage}, cost: ${cost_usd:.6f}")

    scores: dict[str, float] = {}
    if "tool_accuracy" in test_case["eval_criteria"]:
        scores["tool_accuracy"] = _judge_tool_accuracy(test_case["expected_tool"], tools_called)

    llm_criteria = [criterion for criterion in test_case["eval_criteria"] if criterion != "tool_accuracy"]
    if llm_criteria and test_case.get("reference_answer"):
        scores.update(
            _judge_with_llm(
                test_case["user_query"],
                test_case["reference_answer"],
                actual_output,
                llm_criteria,
            )
        )

    avg_score = sum(scores.values()) / len(scores) if scores else 0.0
    print(f"  scores: {scores} (avg: {avg_score:.2f})")

    return {
        "id": test_case["id"],
        "category": test_case["category"],
        "user_query": test_case["user_query"],
        "actual_output": actual_output,
        "tools_called": tools_called,
        "scores": scores,
        "avg_score": avg_score,
        "latency_ms": latency_ms,
        "token_usage": token_usage,
        "cost_usd": cost_usd,
    }


def _print_report(results: list[dict]) -> dict:
    """Print a category report and return summary scores."""
    print("\n" + "=" * 60)
    print("  Evaluation Report")
    print("=" * 60)

    category_scores: dict[str, list[float]] = defaultdict(list)
    all_scores: list[float] = []
    for result in results:
        category_scores[result["category"]].append(result["avg_score"])
        all_scores.append(result["avg_score"])

    summary = {}
    for category, scores in sorted(category_scores.items()):
        avg = sum(scores) / len(scores) if scores else 0.0
        summary[category] = avg
        print(f"\n  [{category.upper()}] avg: {avg:.2f} ({len(scores)} cases)")
        for result in results:
            if result["category"] == category:
                status = "PASS" if result["avg_score"] >= 0.7 else "FAIL"
                print(f"    {result['id']}: {result['avg_score']:.2f} [{status}]")

    overall = sum(all_scores) / len(all_scores) if all_scores else 0.0
    summary["overall"] = overall
    print(f"\n  overall avg: {overall:.2f}")
    print("=" * 60)
    return summary


def _compute_baseline_summary(results: list[dict]) -> dict:
    """Aggregate quality, latency, and cost for before/after comparison."""
    from app.config import settings

    quality_by_category: dict[str, list[float]] = defaultdict(list)
    all_quality: list[float] = []
    latencies: list[float] = []
    prompt_tokens: list[int] = []
    completion_tokens: list[int] = []
    total_tokens: list[int] = []
    costs: list[float] = []

    for result in results:
        quality_by_category[result["category"]].append(result["avg_score"])
        all_quality.append(result["avg_score"])
        latencies.append(result.get("latency_ms") or 0)
        token_usage = result.get("token_usage")
        if token_usage:
            prompt_tokens.append(token_usage["prompt_tokens"])
            completion_tokens.append(token_usage["completion_tokens"])
            total_tokens.append(token_usage["total_tokens"])
        costs.append(result.get("cost_usd") or 0.0)

    avg_cost = sum(costs) / len(costs) if costs else 0.0
    return {
        "model": settings.llm_model,
        "n_cases": len(results),
        "quality": {
            "by_category": {cat: round(sum(vals) / len(vals), 3) for cat, vals in quality_by_category.items()},
            "overall": round(sum(all_quality) / len(all_quality), 3) if all_quality else 0.0,
        },
        "latency_ms": {
            "avg": round(sum(latencies) / len(latencies)) if latencies else 0,
            "p50": round(_percentile(latencies, 0.5)),
            "p95": round(_percentile(latencies, 0.95)),
            "min": int(min(latencies)) if latencies else 0,
            "max": int(max(latencies)) if latencies else 0,
        },
        "cost": {
            "avg_prompt_tokens": round(sum(prompt_tokens) / len(prompt_tokens)) if prompt_tokens else 0,
            "avg_completion_tokens": round(sum(completion_tokens) / len(completion_tokens)) if completion_tokens else 0,
            "avg_total_tokens": round(sum(total_tokens) / len(total_tokens)) if total_tokens else 0,
            "avg_cost_usd": round(avg_cost, 6),
            "projected_cost_per_1k_messages_usd": round(avg_cost * 1000, 4),
            "total_cost_usd": round(sum(costs), 6),
        },
    }


def _print_baseline_summary(summary: dict) -> None:
    """Print aggregate baseline metrics."""
    print("\n" + "=" * 60)
    print("  Baseline Summary")
    print("=" * 60)
    print(f"  model: {summary['model']}  cases: {summary['n_cases']}")
    print("\n  [quality]")
    for category, score in sorted(summary["quality"]["by_category"].items()):
        print(f"    {category:15s}: {score:.3f}")
    print(f"    {'overall':15s}: {summary['quality']['overall']:.3f}")
    latency = summary["latency_ms"]
    print("\n  [latency ms]")
    print(f"    avg={latency['avg']} p50={latency['p50']} p95={latency['p95']}")
    cost = summary["cost"]
    print("\n  [cost]")
    print(f"    avg tokens: {cost['avg_total_tokens']}")
    print(f"    avg cost/case: ${cost['avg_cost_usd']:.6f}")
    print(f"    projected /1k messages: ${cost['projected_cost_per_1k_messages_usd']:.4f}")
    print("=" * 60)


async def run_evaluation() -> dict:
    """Run the full evaluation suite."""
    golden_set = _load_golden_set()
    print(f"Loaded Golden QA Set: {len(golden_set)} test cases")

    await _init_agent()
    results = [await _evaluate_test_case(test_case) for test_case in golden_set]
    summary = _print_report(results)

    output_path = _BASE_DIR / "eval" / "results.json"
    output_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nDetailed results saved: {output_path}")

    baseline = _compute_baseline_summary(results)
    _print_baseline_summary(baseline)
    summary_path = _BASE_DIR / "eval" / "baseline-summary.json"
    summary_path.write_text(json.dumps(baseline, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Baseline summary saved: {summary_path}")
    return summary


if __name__ == "__main__":
    run_summary = asyncio.run(run_evaluation())
    sys.exit(0 if run_summary.get("overall", 0) >= 0.7 else 1)
