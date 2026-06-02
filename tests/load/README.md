# Load Testing With k6

This load test measures WebSocket chat latency and success rate for before/after comparisons.

## Run

```bash
python tests/load/seed_tokens.py --count 100
k6 run tests/load/baseline.js
k6 run --summary-export tests/load/result-summary.json tests/load/baseline.js
```

## Metrics

- `ai_message_latency_ms`: user message to AI response latency.
- `ai_message_success`: successful AI response rate.
- `ai_message_errors`: error or timeout count.
- `ws_handshake_ok`: WebSocket handshake success rate.

## Environment

- `BASE_WS`: defaults to `ws://localhost:8001`.
- `RESPONSE_TIMEOUT_MS`: defaults to `30000`.
