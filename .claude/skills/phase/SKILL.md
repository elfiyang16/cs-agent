---
description: Summarize progress for the current implementation phase.
dynamic_context:
  - type: command
    command: "git branch --show-current"
---

# Phase Summary

## Usage
```
/phase $ARGUMENTS
```

## Workflow

Identify the phase from the branch name, docs, or current task.

Common phase mapping:
- Phase 1: `v2/refactor-structure`
- Phase 2: `v2/prompt-external`
- Phase 3: `v2/eval-pipeline`
- Phase 4: `v2/observability`
- Phase 5: load, latency, cost, and reliability work

Summarize:
1. What changed.
2. What was verified.
3. What remains risky or incomplete.
4. Which eval cases or metrics should be reviewed next.
