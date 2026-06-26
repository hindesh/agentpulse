"""
AgentPulse FastAPI backend.
Routes: GET /health, GET /mode, POST /query
Also serves static/index.html at the root.
"""
import logging
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app import llm_provider, observability
from app.agent import run_agent
from app.judge import score_response

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("agentpulse")

app = FastAPI(title="AgentPulse", version="1.0.0")

STATIC_DIR = Path(__file__).parent.parent / "static"


class QueryRequest(BaseModel):
    query: str


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/mode")
async def mode():
    return llm_provider.get_mode_info()


@app.post("/query")
async def query(req: QueryRequest):
    if not req.query.strip():
        raise HTTPException(status_code=400, detail="query must not be empty")

    logger.info("Received query: %r (provider=%s)", req.query[:80], llm_provider.PROVIDER)

    # 1. Run the agent
    agent_result = run_agent(req.query)

    # 2. Judge the response
    judge_result = score_response(
        query=req.query,
        response=agent_result["response"],
        mock_id=agent_result.get("mock_id"),
    )

    # 3. Trace to LangFuse (or log locally)
    trace_url = observability.trace_run(
        query=req.query,
        response=agent_result["response"],
        tool_calls=agent_result["tool_calls"],
        judge_score=judge_result["score"],
        judge_justification=judge_result["justification"],
        total_latency_ms=agent_result["total_latency_ms"],
        provider=llm_provider.PROVIDER,
    )

    return JSONResponse({
        "response": agent_result["response"],
        "tool_calls": agent_result["tool_calls"],
        "judge_score": judge_result["score"],
        "judge_justification": judge_result["justification"],
        "trace_url": trace_url,
        "total_latency_ms": agent_result["total_latency_ms"],
        "provider": llm_provider.PROVIDER,
    })


# Serve static files (frontend)
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/")
    async def root():
        return FileResponse(str(STATIC_DIR / "index.html"))
else:
    @app.get("/")
    async def root_fallback():
        return {"message": "AgentPulse API is running. No static frontend found."}
