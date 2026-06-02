# Baseline Metrics

Use this file to record before/after measurements when changing prompts, tools, models, caching, or memory behavior.

## Procedure

```bash
docker compose up -d
python eval/run_eval.py
python eval/check_threshold.py
python tests/load/seed_tokens.py --count 100
k6 run --summary-export tests/load/result-summary.json tests/load/baseline.js
```

## Track

- Golden QA overall quality.
- Quality by category: FAQ, tool calling, edge cases, adversarial cases.
- Average, p50, and p95 latency.
- Average prompt, completion, and total tokens.
- Estimated cost per case and per 1,000 messages.
- WebSocket success rate and p95 response latency under load.

## Interpretation

A change should improve or preserve quality while reducing latency, cost, or operational risk. If quality drops by more than the configured regression threshold, investigate failed traces before accepting the change.
