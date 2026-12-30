"""Optional FREE LLM adapter (Groq / Gemini / Ollama). If the provider is 'none' or a call fails, None is returned
and the system keeps running in its rule-based + extractive mode, so everything works without an API key."""
import json
import urllib.request

from .config import settings


def _post(url: str, payload: dict, headers: dict | None = None) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", **(headers or {})},
    )
    with urllib.request.urlopen(req, timeout=settings.LLM_TIMEOUT) as r:
        return json.loads(r.read().decode())


def available() -> bool:
    p = settings.LLM_PROVIDER
    return (p == "groq" and bool(settings.GROQ_API_KEY)) or \
           (p == "gemini" and bool(settings.GEMINI_API_KEY)) or p == "ollama"


def generate(system: str, prompt: str, max_tokens: int = 350) -> str | None:
    if not available():
        return None
    p = settings.LLM_PROVIDER
    try:
        if p == "groq":
            data = _post(
                "https://api.groq.com/openai/v1/chat/completions",
                {
                    "model": settings.GROQ_MODEL, "max_tokens": max_tokens, "temperature": 0.2,
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                },
                {"Authorization": f"Bearer {settings.GROQ_API_KEY}"},
            )
            return data["choices"][0]["message"]["content"].strip()
        if p == "gemini":
            data = _post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{settings.GEMINI_MODEL}:generateContent"
                f"?key={settings.GEMINI_API_KEY}",
                {
                    "systemInstruction": {"parts": [{"text": system}]},
                    "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                    "generationConfig": {"maxOutputTokens": max_tokens, "temperature": 0.2},
                },
            )
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
        if p == "ollama":
            data = _post(
                f"{settings.OLLAMA_URL}/api/chat",
                {
                    "model": settings.OLLAMA_MODEL, "stream": False,
                    "options": {"temperature": 0.2, "num_predict": max_tokens},
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                },
            )
            return data["message"]["content"].strip()
    except Exception:
        return None
    return None
