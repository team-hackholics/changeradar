"""One place that talks to the AI. Gemini first, Groq as backup.

Every answer is saved, so the same question is never paid for twice.
Only notice text is ever sent here, never student records.
"""

import hashlib
import json
import logging
import os
from pathlib import Path

CACHE = Path(__file__).resolve().parent / "data" / "ai_cache"
log = logging.getLogger("changeradar.ai")


class AIError(Exception):
    """Neither AI could answer."""


def _gemini(prompt: str) -> str:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"], http_options=types.HttpOptions(timeout=30_000))
    answer = client.models.generate_content(
        model=os.getenv("GEMINI_MODEL") or "gemini-3.1-flash-lite",
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0, response_mime_type="application/json"),
    )
    return answer.text


def _groq(prompt: str) -> str:
    from groq import Groq

    client = Groq(api_key=os.environ["GROQ_API_KEY"], timeout=60)
    answer = client.chat.completions.create(
        model=os.getenv("GROQ_MODEL") or "openai/gpt-oss-120b",
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
        response_format={"type": "json_object"},
    )
    return answer.choices[0].message.content


PROVIDERS = [("gemini", _gemini), ("groq", _groq)]


def ask_json(prompt: str, use_cache: bool = True, needs: str | None = None) -> dict:
    """Return the AI's answer as a dictionary. `_provider` says who answered.

    `needs` is a key that must hold a dictionary. An answer without it is not saved, and the next AI is asked.
    """
    saved = CACHE / f"{hashlib.sha256(prompt.encode('utf-8')).hexdigest()}.json"
    if use_cache and saved.exists():
        answer = json.loads(saved.read_text(encoding="utf-8"))
        if not needs or isinstance(answer.get(needs), dict):
            return answer

    problems = []
    for name, call in PROVIDERS:
        try:
            answer = json.loads(call(prompt))
            if not isinstance(answer, dict):
                raise ValueError("answer was not an object")
            if needs and not isinstance(answer.get(needs), dict):
                raise ValueError("answer was not complete")
        except Exception as error:  # any failure means: try the next one
            # Log only the type and code, because messages can repeat request details.
            problem = f"{name}: {type(error).__name__} {getattr(error, 'code', getattr(error, 'status_code', ''))}".strip()
            log.warning(problem)
            problems.append(problem)
            continue
        answer["_provider"] = name
        CACHE.mkdir(parents=True, exist_ok=True)
        saved.write_text(json.dumps(answer, ensure_ascii=False), encoding="utf-8")
        return answer
    raise AIError("; ".join(problems))
