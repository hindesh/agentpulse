"""
LangFuse tracing wrapper. No-ops gracefully when LANGFUSE_PUBLIC_KEY is not set.
Every run produces a trace_id; the trace_url is only non-null when LangFuse is live.
"""
import os
import time
import uuid
import json
import logging
from typing import Optional

logger = logging.getLogger("agentpulse.observability")

_langfuse_client = None
_langfuse_enabled = False


def _init_langfuse():
    global _langfuse_client, _langfuse_enabled
    public_key = os.getenv("LANGFUSE_PUBLIC_KEY", "")
    secret_key = os.getenv("LANGFUSE_SECRET_KEY", "")
    host = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com")

    if not (public_key and secret_key):
        logger.info("LangFuse keys not set — tracing will log locally only.")
        _langfuse_enabled = False
        return

    try:
        from langfuse import Langfuse
        _langfuse_client = Langfuse(
            public_key=public_key,
            secret_key=secret_key,
            host=host,
        )
        _langfuse_enabled = True
        logger.info("LangFuse initialized. Host: %s", host)
    except ImportError:
        logger.warning("langfuse package not installed — tracing disabled.")
        _langfuse_enabled = False
    except Exception as exc:
        logger.warning("LangFuse init failed (%s) — tracing disabled.", exc)
        _langfuse_enabled = False


_init_langfuse()


def trace_run(
    query: str,
    response: str,
    tool_calls: list,
    judge_score: int,
    judge_justification: str,
    total_latency_ms: int,
    provider: str,
) -> Optional[str]:
    """
    Records the full agent run to LangFuse (or logs locally).
    Returns the trace URL if LangFuse is live, else None.
    """
    trace_id = str(uuid.uuid4())
    host = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com")

    if _langfuse_enabled and _langfuse_client:
        return _langfuse_trace(
            trace_id, query, response, tool_calls,
            judge_score, judge_justification, total_latency_ms, provider, host,
        )
    else:
        _local_log(
            trace_id, query, response, tool_calls,
            judge_score, judge_justification, total_latency_ms, provider,
        )
        return None


def _langfuse_trace(
    trace_id, query, response, tool_calls,
    judge_score, judge_justification, total_latency_ms, provider, host,
) -> str:
    try:
        trace = _langfuse_client.trace(
            id=trace_id,
            name="agentpulse-run",
            input={"query": query},
            output={"response": response},
            metadata={"provider": provider, "total_latency_ms": total_latency_ms},
        )

        # Span for each tool call
        for tc in tool_calls:
            trace.span(
                name=f"tool:{tc['tool']}",
                input=tc.get("input", {}),
                output=tc.get("output", {}),
                metadata={"latency_ms": tc.get("latency_ms", 0)},
            )

        # Score from judge
        _langfuse_client.score(
            trace_id=trace_id,
            name="judge_relevance",
            value=judge_score,
            comment=judge_justification,
        )

        _langfuse_client.flush()
        return f"{host}/trace/{trace_id}"
    except Exception as exc:
        logger.warning("LangFuse trace failed: %s", exc)
        return None


def _local_log(
    trace_id, query, response, tool_calls,
    judge_score, judge_justification, total_latency_ms, provider,
):
    record = {
        "trace_id": trace_id,
        "provider": provider,
        "query": query,
        "response_preview": response[:120] + ("..." if len(response) > 120 else ""),
        "tool_calls_count": len(tool_calls),
        "judge_score": judge_score,
        "judge_justification": judge_justification,
        "total_latency_ms": total_latency_ms,
    }
    logger.info("[LOCAL TRACE] %s", json.dumps(record, indent=2))
