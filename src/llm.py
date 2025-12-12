# src/llm.py (only the model + fallback bits shown)

import os
from concurrent.futures import ThreadPoolExecutor
import asyncio
from groq import Groq
from dotenv import load_dotenv

load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

# Read from .env with sensible defaults
SITREP_MODEL   = os.getenv("GROQ_MODEL_SITREP",   "llama-3.3-70b-versatile")
EXPLAIN_MODEL  = os.getenv("GROQ_MODEL_EXPLAIN",  "llama-3.3-70b-versatile")
FAST_MODEL     = os.getenv("GROQ_MODEL_FAST",     "llama-3.1-8b-instant")

# Fallback priority list
MODEL_FALLBACKS = [
    SITREP_MODEL,
    EXPLAIN_MODEL,
    os.getenv("GROQ_MODEL_FALLBACK", "qwen/qwen3-32b"),
    FAST_MODEL,
    "llama-3.1-8b-instant",
]

_executor = ThreadPoolExecutor(max_workers=4)

async def _chat_completion(messages, model=None, temperature=0.25, max_tokens=350):
    loop = asyncio.get_event_loop()

    def call(one_model):
        resp = client.chat.completions.create(
            model=one_model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        choice = resp.choices[0]
        return choice.message["content"] if isinstance(choice.message, dict) else choice.message.content

    # try preferred model first, then fallbacks
    candidates = [model] + [m for m in MODEL_FALLBACKS if m] if model else MODEL_FALLBACKS
    last_err = None
    for m in candidates:
        try:
            return await loop.run_in_executor(_executor, lambda: call(m))
        except Exception as e:
            last_err = e
    raise RuntimeError(f"LLM unavailable: Groq API error: {last_err}")

async def ai_request(prompt: str, model: str = FAST_MODEL, temperature: float = 0.25, max_tokens: int = 350):
    messages = [{"role": "user", "content": prompt}]
    return await _chat_completion(messages, model=model, temperature=temperature, max_tokens=max_tokens)

async def summarize_sitrep(structured: dict) -> str:
    prompt = f"""
You are Sit-Rep Bot, a concise, impartial geopolitical analyst.
Write an ORIGINAL synthesis in 2–4 sentences from the structured facts below.
- Prioritize metrics and deltas over headlines.
- No quotes from articles. No sensationalism.
- Mention confidence if sources include flagged/state media.

Structured facts (JSON):
{structured}
"""
    return await _chat_completion(
        [{"role":"user","content":prompt}],
        model=SITREP_MODEL,
        temperature=0.3,
        max_tokens=280,
    )

async def explain_metric(metric_name: str) -> str:
    prompt = f"""
Explain the metric clearly for a general audience, then why it matters for geopolitics/markets.
Keep it under 6 short sentences. Avoid fluff.
Metric: {metric_name}
"""
    return await _chat_completion(
        [{"role":"user","content":prompt}],
        model=EXPLAIN_MODEL,
        temperature=0.2,
        max_tokens=260,
    )


