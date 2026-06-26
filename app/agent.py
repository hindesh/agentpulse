"""
Agent logic with two tools: metrics_lookup and log_search.
Uses llm_provider.generate() — no hardcoded SDK.
In mock mode, pulls tool traces from mock_data instead of calling real tools.
"""
import time
import random
from typing import Optional
from app import llm_provider
from app.mock_data import MOCK_EXAMPLES, DEFAULT_MOCK_RESPONSE


SYSTEM_PROMPT = """You are AgentPulse, an AIOps assistant specializing in diagnosing production incidents.
You have access to two tools:
- metrics_lookup(metric, window?, service?): retrieves time-series metrics
- log_search(service, pattern?, level?, window?): searches structured logs

When answering, always cite the specific data you retrieved. Be concise, specific, and actionable.
Format tool calls as: TOOL_CALL: <tool_name> | <json_args>
When you have enough data, write FINAL_ANSWER: followed by your response."""

TOOL_CALL_PREFIX = "TOOL_CALL:"
FINAL_ANSWER_PREFIX = "FINAL_ANSWER:"

# ── Simulated tool implementations ────────────────────────────────────────────

def _sim_metrics_lookup(metric: str, window: str = "1h", service: str = "") -> dict:
    time.sleep(random.uniform(0.1, 0.3))
    return {
        "metric": metric,
        "window": window,
        "service": service,
        "value": round(random.uniform(50, 500), 1),
        "unit": "ms" if "latency" in metric else "count",
        "note": "simulated data",
    }


def _sim_log_search(service: str, pattern: str = "", level: str = "ERROR", window: str = "1h") -> dict:
    time.sleep(random.uniform(0.1, 0.25))
    return {
        "service": service,
        "matches": random.randint(10, 500),
        "top_message": f"Simulated log entry for pattern={pattern!r}",
        "level": level,
        "note": "simulated data",
    }


# ── Live tool implementations ─────────────────────────────────────────────────

def _live_metrics_lookup(metric: str, window: str = "1h", service: str = "") -> dict:
    # In a real deployment this would call Prometheus/Datadog/etc.
    # Returning a stub so the live agent still functions without external infra.
    return {
        "metric": metric,
        "window": window,
        "service": service,
        "note": "No metrics backend configured. Wire up Prometheus or Datadog here.",
    }


def _live_log_search(service: str, pattern: str = "", level: str = "ERROR", window: str = "1h") -> dict:
    return {
        "service": service,
        "pattern": pattern,
        "note": "No log backend configured. Wire up Loki or CloudWatch here.",
    }


# ── Agent runner ──────────────────────────────────────────────────────────────

def run_agent(query: str) -> dict:
    """
    Returns:
      {
        "response": str,
        "tool_calls": list[dict],
        "mock_id": str | None,
        "total_latency_ms": int,
      }
    """
    start = time.time()
    provider = llm_provider.PROVIDER

    if provider == "mock":
        return _run_mock_agent(query, start)
    else:
        return _run_live_agent(query, start)


def _run_mock_agent(query: str, start: float) -> dict:
    query_lower = query.lower()
    matched = None
    for example in MOCK_EXAMPLES:
        for kw in example.get("keywords", []):
            if kw.lower() in query_lower:
                matched = example
                break
        if matched:
            break

    if matched:
        # Simulate tool call latency
        for tc in matched["tool_calls"]:
            time.sleep(tc["latency_ms"] / 1000.0 * 0.5)  # half speed for demo feel
        response = matched["response"]
        tool_calls = matched["tool_calls"]
        mock_id = matched["id"]
    else:
        time.sleep(random.uniform(0.4, 0.8))
        response = DEFAULT_MOCK_RESPONSE
        tool_calls = []
        mock_id = None

    elapsed_ms = int((time.time() - start) * 1000)
    return {
        "response": response,
        "tool_calls": tool_calls,
        "mock_id": mock_id,
        "total_latency_ms": elapsed_ms,
    }


def _run_live_agent(query: str, start: float) -> dict:
    import json

    tool_calls = []
    max_iterations = 4
    conversation = f"User query: {query}"

    for _ in range(max_iterations):
        llm_response = llm_provider.generate(conversation, system=SYSTEM_PROMPT)

        if FINAL_ANSWER_PREFIX in llm_response:
            final = llm_response.split(FINAL_ANSWER_PREFIX, 1)[1].strip()
            elapsed_ms = int((time.time() - start) * 1000)
            return {
                "response": final,
                "tool_calls": tool_calls,
                "mock_id": None,
                "total_latency_ms": elapsed_ms,
            }

        if TOOL_CALL_PREFIX in llm_response:
            tool_line = ""
            for line in llm_response.splitlines():
                if TOOL_CALL_PREFIX in line:
                    tool_line = line.split(TOOL_CALL_PREFIX, 1)[1].strip()
                    break

            parts = tool_line.split("|", 1)
            tool_name = parts[0].strip()
            try:
                tool_args = json.loads(parts[1].strip()) if len(parts) > 1 else {}
            except (json.JSONDecodeError, IndexError):
                tool_args = {}

            tc_start = time.time()
            if tool_name == "metrics_lookup":
                result = _live_metrics_lookup(**{k: v for k, v in tool_args.items() if k in ("metric", "window", "service")})
            elif tool_name == "log_search":
                result = _live_log_search(**{k: v for k, v in tool_args.items() if k in ("service", "pattern", "level", "window")})
            else:
                result = {"error": f"Unknown tool: {tool_name}"}

            tc_latency = int((time.time() - tc_start) * 1000)
            tool_calls.append({
                "tool": tool_name,
                "input": tool_args,
                "output": result,
                "latency_ms": tc_latency,
            })
            conversation += f"\n\nTool result for {tool_name}: {json.dumps(result)}\nContinue your analysis:"
        else:
            # LLM gave a direct answer without using tool syntax
            elapsed_ms = int((time.time() - start) * 1000)
            return {
                "response": llm_response.strip(),
                "tool_calls": tool_calls,
                "mock_id": None,
                "total_latency_ms": elapsed_ms,
            }

    elapsed_ms = int((time.time() - start) * 1000)
    return {
        "response": "Analysis incomplete — max iterations reached.",
        "tool_calls": tool_calls,
        "mock_id": None,
        "total_latency_ms": elapsed_ms,
    }
