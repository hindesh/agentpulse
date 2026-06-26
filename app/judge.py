"""
LLM-as-a-Judge: scores (query, response) 1-5 for relevance/correctness.
Uses the same llm_provider.generate() — model-agnostic.
In mock mode, pulls score from mock_data by mock_id (or picks a random example).
"""
import re
from typing import Optional
from app import llm_provider
from app.mock_data import MOCK_EXAMPLES, MOCK_BY_ID


JUDGE_SYSTEM = """You are a strict quality evaluator for an AIOps assistant.
Score the assistant's response on a scale of 1-5:
5 = Highly relevant, specific, accurate, actionable
4 = Mostly relevant with minor gaps
3 = Partially relevant but missing key information
2 = Superficially addresses the query, significant gaps or potential inaccuracies
1 = Off-topic, wrong, or harmful

Respond in this exact format:
SCORE: <1-5>
JUSTIFICATION: <one sentence>"""

JUDGE_PROMPT_TEMPLATE = """USER QUERY:
{query}

ASSISTANT RESPONSE:
{response}

Evaluate the response quality."""


def score_response(query: str, response: str, mock_id: Optional[str] = None) -> dict:
    """
    Returns:
      {"score": int, "justification": str}
    """
    provider = llm_provider.PROVIDER

    if provider == "mock":
        return _mock_score(mock_id)
    else:
        return _live_score(query, response)


def _mock_score(mock_id: Optional[str]) -> dict:
    if mock_id and mock_id in MOCK_BY_ID:
        ex = MOCK_BY_ID[mock_id]
        return {
            "score": ex["judge_score"],
            "justification": ex["judge_justification"],
        }
    # Generic fallback for unmatched queries
    return {
        "score": 3,
        "justification": "Response addressed the query but lacked specific metric evidence.",
    }


def _live_score(query: str, response: str) -> dict:
    prompt = JUDGE_PROMPT_TEMPLATE.format(query=query, response=response)
    raw = llm_provider.generate(prompt, system=JUDGE_SYSTEM)

    score = _parse_score(raw)
    justification = _parse_justification(raw)
    return {"score": score, "justification": justification}


def _parse_score(text: str) -> int:
    m = re.search(r"SCORE:\s*([1-5])", text, re.IGNORECASE)
    if m:
        return int(m.group(1))
    # Fallback: look for any lone digit 1-5
    m = re.search(r"\b([1-5])\b", text)
    return int(m.group(1)) if m else 3


def _parse_justification(text: str) -> str:
    m = re.search(r"JUSTIFICATION:\s*(.+)", text, re.IGNORECASE | re.DOTALL)
    if m:
        return m.group(1).strip().split("\n")[0]
    return text.strip()[:200]
