# Roadmap

## Phase A: Persistence And Local Stack

Use PostgreSQL, pgvector, and Redis so the agent can preserve chat logs, order data, vector retrieval state, and session memory.

## Phase B: Product Chat Surface

Expose a customer chat UI and an admin dashboard for inspecting conversations and feedback.

## Phase C: Reliability And Observability

Add health checks, Prometheus metrics, structured logs, rate limits, token accounting, and clear fallback handling.

## Phase D: Evaluation And Cost Optimization

Maintain a golden QA set, run end-to-end evals through the real agent, capture tool calls and token/cost metrics, and compare before/after runs.

## Phase E: Multi-Turn Agent Evaluation

Extend the eval dataset from single queries to scenarios with ordered turns, fixed session IDs, expected tool trajectories, state checks, and final outcome rubrics.
