"""
Model-agnostic LLM wrapper. Backends: anthropic | openai | ollama | mock.
Auto-detects from env vars if LLM_PROVIDER is unset.
"""
import os
import time
import random
from typing import Optional


def _detect_provider() -> str:
    explicit = os.getenv("LLM_PROVIDER", "").strip().lower()
    if explicit:
        return explicit
    if os.getenv("ANTHROPIC_API_KEY"):
        return "anthropic"
    if os.getenv("OPENAI_API_KEY"):
        return "openai"
    if os.getenv("OLLAMA_HOST"):
        return "ollama"
    return "mock"


PROVIDER = _detect_provider()


def generate(prompt: str, system: Optional[str] = None) -> str:
    if PROVIDER == "mock":
        return _mock_generate(prompt, system)
    elif PROVIDER == "anthropic":
        return _anthropic_generate(prompt, system)
    elif PROVIDER == "openai":
        return _openai_generate(prompt, system)
    elif PROVIDER == "ollama":
        return _ollama_generate(prompt, system)
    else:
        raise ValueError(f"Unknown LLM_PROVIDER: {PROVIDER!r}")


def get_mode_info() -> dict:
    return {
        "mode": "simulated" if PROVIDER == "mock" else "live",
        "provider": PROVIDER,
    }


# ── Mock backend ──────────────────────────────────────────────────────────────

def _mock_generate(prompt: str, system: Optional[str] = None) -> str:
    # Imported here to avoid circular imports
    from app.mock_data import MOCK_EXAMPLES, DEFAULT_MOCK_RESPONSE
    prompt_lower = prompt.lower()
    for example in MOCK_EXAMPLES:
        for keyword in example.get("keywords", []):
            if keyword.lower() in prompt_lower:
                time.sleep(random.uniform(0.4, 0.9))
                return example["response"]
    time.sleep(random.uniform(0.3, 0.7))
    return DEFAULT_MOCK_RESPONSE


# ── Anthropic backend ─────────────────────────────────────────────────────────

def _anthropic_generate(prompt: str, system: Optional[str] = None) -> str:
    import anthropic
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    kwargs = {
        "model": os.getenv("ANTHROPIC_MODEL", "claude-haiku-4-5-20251001"),
        "max_tokens": 1024,
        "messages": [{"role": "user", "content": prompt}],
    }
    if system:
        kwargs["system"] = system
    message = client.messages.create(**kwargs)
    return message.content[0].text


# ── OpenAI backend ────────────────────────────────────────────────────────────

def _openai_generate(prompt: str, system: Optional[str] = None) -> str:
    from openai import OpenAI
    client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    response = client.chat.completions.create(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        messages=messages,
        max_tokens=1024,
    )
    return response.choices[0].message.content


# ── Ollama backend ────────────────────────────────────────────────────────────

def _ollama_generate(prompt: str, system: Optional[str] = None) -> str:
    import requests
    host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
    model = os.getenv("OLLAMA_MODEL", "llama3")
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
    }
    if system:
        payload["system"] = system
    resp = requests.post(f"{host}/api/generate", json=payload, timeout=60)
    resp.raise_for_status()
    return resp.json()["response"]
