"""One interface in front of every model provider, free ones first.

    complete(system, user) -> str

Providers are tried in the order given by EXPLAIN_CHAIN and the last one is
always `offline`, a keyless fallback that builds a lesson out of the passage
itself. It is blunt, and it says so, but it means the product runs with no
account anywhere and a lesson never dies half way through a book.

Free providers that work here (all OpenAI-compatible):
    Groq        https://api.groq.com/openai/v1          no card
    Gemini      https://generativelanguage.googleapis.com/v1beta/openai
    OpenRouter  https://openrouter.ai/api/v1            models ending :free
    Cerebras    https://api.cerebras.ai/v1
    Ollama      http://localhost:11434/v1               entirely local
"""
from __future__ import annotations

import json
import logging
import os
import re
import time
import urllib.error
import urllib.request

log = logging.getLogger("learnos.ai")

CHAIN = [p.strip() for p in
         os.environ.get("AI_CHAIN", "openai,anthropic,offline").split(",") if p.strip()]
TIMEOUT = int(os.environ.get("AI_TIMEOUT", "120"))
RETRIES = int(os.environ.get("AI_RETRIES", "4"))

OPENAI_KEY = os.environ.get("OPENAI_API_KEY", "").strip()
OPENAI_BASE = os.environ.get("OPENAI_BASE_URL", "https://api.groq.com/openai/v1").rstrip("/")
OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "llama-3.3-70b-versatile").strip()

ANTHROPIC_KEY = os.environ.get("ANTHROPIC_API_KEY", "").strip()
ANTHROPIC_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-opus-5-5").strip()
ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"

_SECRET = re.compile(r"(sk-ant-[\w\-]+|sk-[\w\-]{12,}|gsk_[\w\-]+|AIza[\w\-]{10,})")


def redact(text: object) -> str:
    return _SECRET.sub("«redacted»", str(text))


def available() -> dict:
    return {"chain": CHAIN, "openai": bool(OPENAI_KEY), "anthropic": bool(ANTHROPIC_KEY),
            "openai_base": OPENAI_BASE, "openai_model": OPENAI_MODEL,
            "anthropic_model": ANTHROPIC_MODEL, "offline": True}


class Busy(RuntimeError):
    """Rate limited or temporarily unavailable — worth retrying."""

    def __init__(self, msg: str, retry_after: float = 0.0):
        super().__init__(msg)
        self.retry_after = retry_after


def _post(url: str, payload: dict, headers: dict) -> dict:
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json",
                 # some providers' bot protection rejects urllib's default agent
                 "User-Agent": "LearnOS/0.1", **headers},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = redact(exc.read().decode("utf-8", "replace")[:300])
        if exc.code == 429:
            try:
                wait = float(exc.headers.get("Retry-After") or 0)
            except ValueError:
                wait = 0.0
            raise Busy(f"rate limited: {body}", wait) from None
        if exc.code >= 500:
            raise Busy(f"provider error {exc.code}: {body}") from None
        raise RuntimeError(f"provider returned {exc.code}: {body}") from None
    except urllib.error.URLError as exc:
        raise Busy(f"could not reach provider: {exc.reason}") from None
    except json.JSONDecodeError:
        raise RuntimeError("provider did not return JSON") from None


def _retry(fn):
    last: Exception | None = None
    for attempt in range(RETRIES):
        try:
            return fn()
        except Busy as exc:
            last = exc
            if attempt == RETRIES - 1:
                break
            wait = exc.retry_after or min(2 ** attempt * 1.5, 30)
            log.warning("backing off %.1fs: %s", wait, redact(exc)[:140])
            time.sleep(wait)
    raise last if last else RuntimeError("request failed")


def _openai(system: str, user: str, creds: dict) -> str:
    key = creds.get("key") or OPENAI_KEY
    if not key:
        raise RuntimeError("no OPENAI_API_KEY")
    base = (creds.get("base_url") or OPENAI_BASE).rstrip("/")
    model = creds.get("model") or OPENAI_MODEL
    data = _retry(lambda: _post(
        f"{base}/chat/completions",
        {"model": model, "max_tokens": 2000, "temperature": 0.4,
         "messages": [{"role": "system", "content": system},
                      {"role": "user", "content": user}]},
        {"Authorization": f"Bearer {key}"}))
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise RuntimeError(f"unexpected reply: {redact(data)[:200]}") from None


def _anthropic(system: str, user: str, creds: dict) -> str:
    key = creds.get("key") or ANTHROPIC_KEY
    if not key:
        raise RuntimeError("no ANTHROPIC_API_KEY")
    data = _retry(lambda: _post(
        ANTHROPIC_URL,
        {"model": creds.get("model") or ANTHROPIC_MODEL, "max_tokens": 2000,
         "system": system, "messages": [{"role": "user", "content": user}]},
        {"x-api-key": key, "anthropic-version": "2023-06-01"}))
    return "".join(b.get("text", "") for b in data.get("content", [])
                   if b.get("type") == "text")


# ------------------------------------------------------------------- offline
#
# Not a mock of the real thing pretending to be it: a genuinely different,
# weaker tutor built from the passage, clearly labelled wherever it is shown.

def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if len(s.split()) > 5]


def _offline(system: str, user: str, creds: dict) -> str:
    """Produce the JSON the teaching loop expects, without a model."""
    passage = ""
    m = re.search(r"---\n(.*?)\n---", user, re.S)
    if m:
        passage = m.group(1)
    sents = _sentences(passage)

    if "marking a learner" in system:
        answered = user.split("Learner answered:", 1)[-1].strip().lower()
        words = {w for w in re.findall(r"[a-z]{4,}", answered)}
        key = {w for w in re.findall(r"[a-z]{4,}", passage.lower())}
        overlap = len(words & key)
        if len(answered) < 12 or "know" in answered and len(words) < 4:
            verdict, score = "incorrect", 15
        elif overlap >= 6:
            verdict, score = "correct", 85
        elif overlap >= 3:
            verdict, score = "partial", 55
        else:
            verdict, score = "incorrect", 25
        return json.dumps({
            "verdict": verdict, "score": score,
            "feedback": ("Offline marking: judged on how much of the passage's own "
                         "vocabulary your answer used. Connect a key API key for "
                         "real evaluation."),
            "reteach": "" if verdict == "correct" else " ".join(sents[:3]),
        })

    heading = ""
    hm = re.search(r"Passage \((.*?)\):", user)
    if hm:
        heading = hm.group(1)
    return json.dumps({
        "concept": heading or "this passage",
        "explain": ("Offline lesson — no model is connected, so this is the passage's "
                    "own key sentences rather than a real explanation.\n\n"
                    + " ".join(sents[:5])),
        "example": " ".join(sents[5:7]),
        "question": (f"In your own words, what is the main point of "
                     f"{heading or 'this passage'}?"),
    })


PROVIDERS = {"openai": _openai, "anthropic": _anthropic, "offline": _offline}


def complete(system: str, user: str, creds: dict | None = None) -> str:
    """Try each provider in the chain; the last one never fails."""
    creds = creds or {}
    wanted = creds.get("provider")
    order = [wanted] if wanted else CHAIN
    errors = []
    for name in order:
        fn = PROVIDERS.get(name)
        if not fn:
            continue
        try:
            out = (fn(system, user, creds) or "").strip()
            if out:
                return out
            errors.append(f"{name}: empty reply")
        except Exception as exc:
            errors.append(f"{name}: {redact(exc)[:140]}")
            log.warning("provider %s failed: %s", name, redact(exc)[:200])
    if "offline" not in order:
        return _offline(system, user, creds)
    raise RuntimeError("every provider failed — " + "; ".join(errors))
