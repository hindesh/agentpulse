# AgentPulse

> An AIOps agent with LangFuse tracing and LLM-as-a-Judge evaluation — demoable out of the box with zero API keys.

![Simulated mode screenshot](docs/screenshot-simulated.png)

---

## What it does

AgentPulse is a small, production-instrumented AIOps agent that diagnoses incidents (latency spikes, error rates, memory leaks, deployment regressions) by calling tools, generating a response, and then scoring itself with an LLM-as-a-Judge step. Every run is traced to LangFuse.

**Key design goals:**
- **Model-agnostic** — one `generate()` interface, four backends (Anthropic, OpenAI, Ollama, Mock). Switch providers by changing one env var.
- **Zero-setup simulated mode** — fresh clone, no API keys, `docker run` → the UI works end-to-end with realistic canned data.
- **Full observability** — LangFuse traces capture prompts, tool calls, latency, and judge scores. No-ops gracefully without LangFuse keys.

---

## Quick start (simulated mode — no API keys needed)

```bash
# Option A: Docker (recommended)
docker build -t agentpulse .
docker run -p 8000:8000 agentpulse
# → open http://localhost:8000

# Option B: Local Python
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
# → open http://localhost:8000
```

That's it. No `.env` file, no API keys. The app auto-detects the absence of keys and runs in simulated mode.

---

## Live mode (real LLM)

Copy `.env.example` → `.env`, set one API key, and restart:

```bash
cp .env.example .env
# Edit .env — set ANTHROPIC_API_KEY or OPENAI_API_KEY

# Docker
docker run --env-file .env -p 8000:8000 agentpulse

# Local
uvicorn app.main:app --reload
```

The mode badge at the top of the UI switches from **yellow (Simulated)** to **green (Live)** automatically.

### Switch between providers

Only the env var changes — no code changes:

```bash
# Use Anthropic
LLM_PROVIDER=anthropic ANTHROPIC_API_KEY=sk-ant-... uvicorn app.main:app

# Use OpenAI
LLM_PROVIDER=openai OPENAI_API_KEY=sk-... uvicorn app.main:app

# Use a local Ollama model
LLM_PROVIDER=ollama OLLAMA_HOST=http://localhost:11434 OLLAMA_MODEL=llama3 uvicorn app.main:app
```

---

## LangFuse tracing

1. Sign up free at [cloud.langfuse.com](https://cloud.langfuse.com)
2. Create a project → copy your public/secret keys
3. Add to `.env`:
   ```
   LANGFUSE_PUBLIC_KEY=pk-lf-...
   LANGFUSE_SECRET_KEY=sk-lf-...
   ```
4. Every `/query` call now produces a full trace: prompts → tool calls → latency → judge score

Without these keys the app still runs fully — traces are logged to stdout instead.

---

## Architecture

```
┌─────────────────────────────────────────────────────┐
│                   Web UI (vanilla JS)                │
│  static/index.html  →  fetch('/query')              │
└─────────────────────┬───────────────────────────────┘
                      │ HTTP POST /query
┌─────────────────────▼───────────────────────────────┐
│              FastAPI  (app/main.py)                  │
│                                                      │
│  ┌──────────────┐  ┌──────────┐  ┌───────────────┐  │
│  │  agent.py    │  │ judge.py │  │observability  │  │
│  │  (tools +    │  │ (1-5     │  │.py (LangFuse  │  │
│  │   loop)      │  │  score)  │  │ or local log) │  │
│  └──────┬───────┘  └────┬─────┘  └───────────────┘  │
│         │               │                            │
│  ┌──────▼───────────────▼──────────────────────┐    │
│  │           llm_provider.py                    │    │
│  │  anthropic | openai | ollama | mock          │    │
│  └──────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────┘
```

### File map

```
agentpulse/
├── app/
│   ├── main.py            # FastAPI: /health /mode /query + serves static/
│   ├── llm_provider.py    # model-agnostic generate() — auto-detects provider
│   ├── agent.py           # agent loop + tools (metrics_lookup, log_search)
│   ├── judge.py           # LLM-as-Judge: scores 1-5 with justification
│   ├── mock_data.py       # 5 canned examples with tool traces + judge scores
│   └── observability.py   # LangFuse wiring, no-ops without keys
├── static/
│   └── index.html         # single-page UI (zero build step)
├── requirements.txt
├── Dockerfile
└── .env.example
```

---

## API reference

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` | `{"status": "ok"}` |
| `GET` | `/mode` | `{"mode": "simulated"\|"live", "provider": "..."}` |
| `POST` | `/query` | `{"query": "..."}` → full result |

**POST /query response:**
```json
{
  "response": "...",
  "tool_calls": [
    {"tool": "metrics_lookup", "input": {...}, "output": {...}, "latency_ms": 210}
  ],
  "judge_score": 5,
  "judge_justification": "...",
  "trace_url": "https://cloud.langfuse.com/trace/..." | null,
  "total_latency_ms": 182,
  "provider": "mock"
}
```

---

## Environment variables

| Variable | Default | Description |
|----------|---------|-------------|
| `LLM_PROVIDER` | auto-detect | `anthropic` \| `openai` \| `ollama` \| `mock` |
| `ANTHROPIC_API_KEY` | — | Activates Anthropic backend |
| `OPENAI_API_KEY` | — | Activates OpenAI backend |
| `ANTHROPIC_MODEL` | `claude-haiku-4-5-20251001` | Model override |
| `OPENAI_MODEL` | `gpt-4o-mini` | Model override |
| `OLLAMA_HOST` | `http://localhost:11434` | Ollama server URL |
| `OLLAMA_MODEL` | `llama3` | Ollama model name |
| `LANGFUSE_PUBLIC_KEY` | — | LangFuse public key |
| `LANGFUSE_SECRET_KEY` | — | LangFuse secret key |
| `LANGFUSE_HOST` | `https://cloud.langfuse.com` | LangFuse host |

---

## Simulated mode explained

`app/mock_data.py` contains five realistic AIOps scenarios:

| Scenario | Keywords | Judge Score |
|----------|----------|-------------|
| High P99 API latency | latency, p99, slow | **5/5** |
| Elevated error rate | errors, 5xx, exceptions | **4/5** |
| Memory leak (worker) | memory, oom, heap | **5/5** |
| Rollback decision | deploy, rollback, release | **2/5** ← catches bad responses |
| CPU throttling | cpu, throttling, compute | **4/5** |

The 2/5 rollback case is intentional — it demonstrates the judge catching shallow responses that lack depth, not just rewarding good ones.

---

## What I'd add next

These are deliberate out-of-scope items, not unfinished work:

**Azure integration**
- **Azure AI Foundry** — swap the `llm_provider.py` backend to use Azure AI Foundry's managed model endpoints; the `generate()` interface stays identical, only the provider implementation changes. Alternatively, use Azure AI Foundry Agents as a low-code complement to the LangGraph-based pro-code agent here.
- **Azure Log Analytics** — forward LangFuse trace data (latency, judge scores, token usage) to a Log Analytics workspace via the Azure Monitor Ingestion API, enabling centralized querying with KQL alongside other platform telemetry.
- **Azure deployment** — containerise onto Azure Container Apps or AKS; the existing Dockerfile deploys unchanged. ACA handles scaling to zero; AKS adds `HorizontalPodAutoscaler` for sustained load.

**Observability stack**
- **Prometheus + Grafana** — expose `/metrics` with `prometheus_fastapi_instrumentator`; build dashboards tracking agent latency (p50/p95/p99), judge score distribution, error rate, and token cost per query. Grafana alerting triggers on judge score degradation or latency SLA breach.
- **Model drift + anomaly detection** — a scheduled job (CronJob in Kubernetes or Azure Container Apps job) that pulls the last N traces from LangFuse, runs statistical checks on score trends, and raises an alert when quality degrades beyond a rolling baseline — the kind of continuous monitoring loop this role is focused on.
- **ELK / Azure Log Analytics dashboards** — structured log shipping from the FastAPI app for request-level observability (endpoint, provider, latency, score) separate from the LangFuse trace store.

**Agent & evaluation**
- **LangFuse datasets + batch evaluation** — ETL job that materialises historical traces into a LangFuse dataset, re-runs the judge in batch, and surfaces per-query regressions across model versions.
- **LangGraph multi-agent orchestration** — a supervisor that routes queries to specialised sub-agents (metrics agent, log agent, deployment agent), each with their own tool set and trace spans.
- **Real tool backends** — replace stub implementations with live Prometheus queries, Azure Monitor metrics API calls, and Loki/Azure Log Analytics log search.
- **Streaming responses** — `StreamingResponse` + `EventSource` on the frontend so answers stream token by token.
