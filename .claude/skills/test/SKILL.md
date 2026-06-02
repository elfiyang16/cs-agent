---
description: Choose and run relevant tests for the current change.
---

# Test Runner

## Usage
```
/test $ARGUMENTS
```

## Workflow

Pick the narrowest useful test command first.
Use full-suite tests when the change touches shared agent behavior, auth,
database access, WebSocket handling, or eval logic.

Recommended commands:
1. `pytest tests/test_tools.py` for order, refund, cancellation, and handoff tools.
2. `pytest tests/test_chat_ws.py` for WebSocket behavior.
3. `pytest tests/test_api.py` for health, metrics, logs, and feedback endpoints.
4. `pytest` before merging broad changes.

If a test command cannot run because dependencies are missing, report the exact
missing dependency and run a lower-level check such as `python -m compileall`.
