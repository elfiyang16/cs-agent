# Agent Eval Customer Support Agent

FastAPI-based real-time customer support agent designed for experimenting with end-to-end LLM evaluation. Customers chat over WebSocket, and a LangChain tool-calling agent combines FAQ retrieval, order tools, Redis-backed chat history, PostgreSQL persistence, metrics, and an eval harness.

## Highlights

- **WebSocket chat**: JWT-authenticated `/ws/{user_id}` connection with `typing` and `ai_response` events.
- **Tool-calling agent**: FAQ retrieval plus order lookup, cancellation, refund calculation, and human handoff tools.
- **pgvector RAG**: FAQ retrieval runs inside PostgreSQL with pgvector, so no separate vector server is required.
- **Session-scoped memory**: each WebSocket connection gets its own LangChain `session_id`; durable audit logs still use `user_id`.
- **Externalized prompt**: `prompts/cs_agent_v1.yaml` controls the system prompt and decision protocol.
- **Observability**: structured logs, latency metrics, token counters, cache hits, and token-budget events.
- **Evaluation harness**: golden QA cases, tool-call checks, LLM-as-judge scoring, latency, token, and cost summaries.

## Architecture

```mermaid
graph LR
    Customer["Customer Browser<br/>(/chat)"] -->|"WS /ws/{user_id}<br/>+ JWT"| API
    Admin["Admin Browser<br/>(/)"] -->|"GET /api/logs<br/>(polling)"| API

    subgraph API["FastAPI"]
        Auth["auth.py<br/>JWT issue/verify"]
        WSMgr["WebSocketManager<br/>+ asyncio.Semaphore"]
        Agent["LangChain AgentExecutor<br/>(ainvoke)"]
        WSMgr --> Agent
    end

    Agent -->|"search_faq"| PG[("PostgreSQL<br/>+ pgvector")]
    Agent -->|"order tools"| PG
    Agent -->|"chat history"| Redis[("Redis")]
    Agent -->|"LLM"| OpenAI[("OpenAI API")]
    API -.persist.-> PG
```

## Project Structure

```text
app/
  main.py                 FastAPI entrypoint and lifespan setup
  config.py               pydantic-settings environment config
  api/                    auth, WebSocket chat, logs, health, metrics, rate limits
  agent/                  RAG initialization, agent tools, response cache
  storage/                SQLAlchemy models, repositories, Redis client
  prompt/loader.py        YAML prompt loader
  observability/          structlog and Prometheus metrics

prompts/
  cs_agent_v1.yaml        Customer support system prompt and decision protocol

data/
  faq.txt                 Redacted FAQ knowledge base

db/
  init.sql                PostgreSQL schema and pgvector extension
  seed.sql                Redacted demo order data

dashboard/
  app/page.tsx            Admin dashboard for logs, latency, feedback
  app/chat/page.tsx       Customer WebSocket chat UI

eval/
  golden_qa.json          English golden test cases
  run_eval.py             End-to-end eval runner
  check_threshold.py      Quality threshold gate
  cost_eval.py            Before/after cost comparison

tests/
  load/                   k6 WebSocket load test
```

## Quick Start

### Prerequisites

- Docker Desktop
- Python 3.11+
- Node.js 20+
- OpenAI API key

### Environment

```bash
cp .env.example .env
```

Set at least:

- `OPENAI_API_KEY`
- `JWT_SECRET_KEY` from `python -c "import secrets; print(secrets.token_urlsafe(32))"`

### Backend

```bash
docker compose up -d postgres redis
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

Or run the whole stack with:

```bash
docker compose up
```

### Dashboard

```bash
cd dashboard
npm install
npm run dev
```

| URL | Purpose |
|---|---|
| `http://localhost:3000` | Admin dashboard |
| `http://localhost:3000/chat` | Customer chat UI |
| `http://localhost:8001/docs` | FastAPI Swagger UI |

## API And WebSocket Protocol

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/` | Liveness check |
| `GET` | `/health` | Readiness check for Postgres and Redis |
| `GET` | `/metrics` | Prometheus metrics |
| `POST` | `/api/auth/dev-token` | Development JWT issue endpoint when `debug=true` |
| `GET` | `/api/logs` | Admin conversation logs |
| `PUT` | `/api/logs/{log_id}/feedback` | Admin thumbs-up/down feedback |

WebSocket message shape:

```json
{ "type": "user_message", "message": "Can I cancel order B202?" }
```

Server events:

```json
{ "type": "typing" }
{ "type": "ai_response", "message": "..." }
{ "type": "error", "message": "..." }
```

Close codes: `4001` authentication failure, `4002` invalid payload.

## Agent Tools

| Tool | Behavior |
|---|---|
| `search_faq` | Retrieves official FAQ/policy snippets from `data/faq.txt` |
| `search_order_status` | Returns order status, item, price, purchase date, and days elapsed |
| `cancel_order` | Cancels orders only when status is `Preparing` |
| `refund_calculator` | Calculates refund amount from price and elapsed days |
| `transfer_to_human` | Emits a human-handoff response |

## Evaluation Workflow

```bash
python eval/run_eval.py
python eval/check_threshold.py
python eval/cost_eval.py
```

The eval runner calls the real agent path, captures tool calls from intermediate steps, scores response quality with an LLM judge, and writes case-level results plus aggregate quality/latency/cost summaries.

## Development

```bash
pytest
ruff check .
ruff format .
```

Tests mock external services such as the LLM, Redis, and PostgreSQL where practical.

## License

MIT
