"""Explain mode: rewrite a section as a spoken explanation instead of reading it.

Engines
-------
local      no network, no key. Picks the highest-signal sentences. Rough.
anthropic  Claude. Needs ANTHROPIC_API_KEY.
openai     Anything that speaks the OpenAI chat-completions protocol, which is
           most of them. Needs OPENAI_API_KEY, and OPENAI_BASE_URL when it is
           not OpenAI itself:

             Groq        (free)   https://api.groq.com/openai/v1
             Gemini      (free)   https://generativelanguage.googleapis.com/v1beta/openai
             OpenRouter  (free)   https://openrouter.ai/api/v1
             Cerebras    (free)   https://api.cerebras.ai/v1
             Ollama      (local)  http://localhost:11434/v1

Both are called over plain HTTP from the standard library, so no provider SDK
is installed and switching provider is an environment variable.

Three things make a free tier usable for a whole book:
  * answers are cached, so re-running a chapter costs nothing
  * 429 and 5xx are retried with backoff, honouring Retry-After
  * EXPLAIN_CHAIN falls through to the next provider, ending at the offline
    outline, so a long job degrades instead of dying
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import config as cfg
from .model import Document, Section

log = logging.getLogger("audioreader.explain")

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
PROMPT_VERSION = 2          # bump to invalidate every cached explanation
ALIASES = {"claude": "anthropic", "": "local", None: "local"}

SYSTEM = """You are narrating an audiobook-style explanation. You will be given one \
chapter or section of a document. Explain it to a listener who cannot see the page.

Rules:
- Write for the ear: short sentences, plain words, no headings, no bullet points,
  no markdown, no "in this chapter we will".
- Open with one sentence naming the single idea of this section.
- Then explain the reasoning and the concrete examples that matter. Keep the
  author's actual claims; do not invent facts, numbers or quotes.
- Use spoken transitions ("here's why that matters", "so", "the catch is").
- Define jargon the first time it appears.
- Close with one sentence the listener should remember.
- Target about {target} words. Output only the narration text."""


def available() -> dict[str, object]:
    """Which engines this instance can use, for /api/health."""
    return {
        "local": True,
        "byok": True,                       # the page may supply a key per request
        "chain": cfg.EXPLAIN_CHAIN,
        "cache": cfg.EXPLAIN_CACHE,
        "anthropic": bool(cfg.ANTHROPIC_KEY),
        "openai": bool(cfg.OPENAI_KEY),
        "anthropic_model": cfg.ANTHROPIC_MODEL,
        "openai_model": cfg.OPENAI_MODEL,
        "openai_base": cfg.OPENAI_BASE,
    }


class RateLimited(RuntimeError):
    """The provider said slow down. Carries how long it asked us to wait."""

    def __init__(self, message: str, retry_after: float = 0.0):
        super().__init__(message)
        self.retry_after = retry_after


# ------------------------------------------------------------------- caching

def cache_key(text: str, model: str, target: int) -> str:
    h = hashlib.sha256()
    h.update(f"{PROMPT_VERSION}\x00{model}\x00{target}\x00".encode())
    h.update(text.encode("utf-8", "replace"))
    return h.hexdigest()[:40]


def cache_get(key: str) -> str | None:
    if not cfg.EXPLAIN_CACHE:
        return None
    path = Path(cfg.CACHE_DIR) / f"{key}.txt"
    try:
        return path.read_text(encoding="utf-8") if path.exists() else None
    except OSError:
        return None


def cache_put(key: str, value: str) -> None:
    if not cfg.EXPLAIN_CACHE or not value:
        return
    try:
        d = Path(cfg.CACHE_DIR)
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{key}.txt").write_text(value, encoding="utf-8")
    except OSError as exc:                     # a read-only disk is not fatal
        log.warning("could not cache explanation: %s", exc)


# ----------------------------------------------------------------- transport

def _check_base(url: str) -> None:
    """A caller-supplied base URL must not point back into our own network."""
    from .extract import assert_public_url

    if not url.startswith("https://"):
        raise RuntimeError("The API base URL must start with https://")
    assert_public_url(url)


def _post(url: str, payload: dict, headers: dict) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        # urllib's default user-agent is blocked outright by some providers'
        # bot protection (Groq's Cloudflare answers 1010 before the key).
        headers={"Content-Type": "application/json",
                 "User-Agent": "AudioReader/0.1",
                 "Accept": "application/json", **headers},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=cfg.EXPLAIN_TIMEOUT) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = cfg.redact(exc.read().decode("utf-8", "replace")[:300])
        if exc.code == 429:
            try:
                wait = float(exc.headers.get("Retry-After") or 0)
            except ValueError:
                wait = 0.0
            raise RateLimited(f"Rate limited: {detail}", wait) from None
        if exc.code >= 500:
            raise RateLimited(f"Provider error {exc.code}: {detail}", 0) from None
        raise RuntimeError(f"The explanation API returned {exc.code}: {detail}") from None
    except urllib.error.URLError as exc:
        raise RateLimited(f"Could not reach the explanation API: {exc.reason}") from None
    except json.JSONDecodeError:
        raise RuntimeError("The explanation API did not return JSON.") from None


def _with_retries(fn):
    """Retry 429s and 5xx with exponential backoff, respecting Retry-After."""
    last: Exception | None = None
    for attempt in range(cfg.EXPLAIN_RETRIES):
        try:
            return fn()
        except RateLimited as exc:
            last = exc
            if attempt == cfg.EXPLAIN_RETRIES - 1:
                break
            wait = exc.retry_after or min(2 ** attempt * 1.5, 30)
            log.warning("backing off %.1fs (attempt %d): %s",
                        wait, attempt + 1, cfg.redact(str(exc))[:120])
            time.sleep(wait)
    raise last if last else RuntimeError("Explanation failed.")


# ------------------------------------------------------------------ providers

def _anthropic(system: str, user: str, creds: dict | None = None) -> str:
    creds = creds or {}
    key = creds.get("key") or cfg.ANTHROPIC_KEY
    if not key:
        raise RuntimeError("No Anthropic key. Set ANTHROPIC_API_KEY, paste one "
                           "in the page, or use another engine.")
    model = creds.get("model") or cfg.ANTHROPIC_MODEL
    data = _with_retries(lambda: _post(
        ANTHROPIC_URL,
        {"model": model, "max_tokens": 2000, "system": system,
         "messages": [{"role": "user", "content": user}]},
        {"x-api-key": key, "anthropic-version": "2023-06-01"},
    ))
    text = "".join(b.get("text", "") for b in data.get("content", [])
                   if b.get("type") == "text").strip()
    if not text:
        raise RuntimeError("The explanation API returned an empty answer.")
    return text


def _openai(system: str, user: str, creds: dict | None = None) -> str:
    creds = creds or {}
    key = creds.get("key") or cfg.OPENAI_KEY
    if not key:
        raise RuntimeError("No key for the OpenAI-compatible engine. Set "
                           "OPENAI_API_KEY or paste one in the page.")
    base = cfg.OPENAI_BASE
    if creds.get("base_url"):
        base = creds["base_url"].rstrip("/")
        _check_base(base)
    model = creds.get("model") or cfg.OPENAI_MODEL
    data = _with_retries(lambda: _post(
        f"{base}/chat/completions",
        {"model": model, "max_tokens": 2000,
         "messages": [{"role": "system", "content": system},
                      {"role": "user", "content": user}]},
        {"Authorization": f"Bearer {key}"},
    ))
    try:
        text = data["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, AttributeError, TypeError):
        raise RuntimeError(
            f"Unexpected reply from the explanation API: {cfg.redact(str(data))[:200]}"
        ) from None
    if not text:
        raise RuntimeError("The explanation API returned an empty answer.")
    return text


PROVIDERS = {"anthropic": _anthropic, "openai": _openai}


def list_models(base_url: str = "", api_key: str = "") -> list[str]:
    """Ask an OpenAI-compatible provider what models it offers.

    Model names go stale faster than anything else in this file, so let the
    provider answer rather than hard-coding a list that rots.
    """
    base = (base_url or cfg.OPENAI_BASE).rstrip("/")
    if base_url:
        _check_base(base)
    key = api_key or cfg.OPENAI_KEY or ""
    req = urllib.request.Request(
        f"{base}/models",
        headers={"Authorization": f"Bearer {key}", "User-Agent": "AudioReader/0.1",
                 "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = cfg.redact(exc.read().decode("utf-8", "replace")[:200])
        raise RuntimeError(f"{base} returned {exc.code}: {detail}") from None
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Could not reach {base}: {exc.reason}") from None
    except json.JSONDecodeError:
        raise RuntimeError(f"{base} did not return JSON.") from None

    rows = data.get("data") if isinstance(data, dict) else data
    out = []
    for m in rows or []:
        name = (m.get("id") or m.get("name")) if isinstance(m, dict) else str(m)
        if name:
            out.append(name[len("models/"):] if name.startswith("models/") else name)
    return sorted(set(out))


# ---------------------------------------------------------------------- entry

def explain_section(section: Section, doc_title: str, target: int = 320,
                    backend: str = "local", creds: dict | None = None,
                    report: list | None = None) -> str:
    """Explain one section.

    `creds` lets the caller pass their own key for this request only; nothing
    about it is stored or logged. `backend` of "auto" walks EXPLAIN_CHAIN.
    `report`, if given, receives the engine that actually answered, so the
    caller can tell the reader when it quietly degraded to the outline.
    """
    backend = ALIASES.get(backend, backend)
    system = SYSTEM.format(target=target)
    user = (f"Document: {doc_title}\nSection: {section.title}\n\n"
            f"---\n{section.text[:120_000]}\n---")

    order = cfg.EXPLAIN_CHAIN if backend == "auto" else [backend]
    errors: list[str] = []

    for name in order:
        if name == "local":
            if report is not None:
                report.append("local")
            return _extractive(section, target)
        fn = PROVIDERS.get(name)
        if not fn:
            errors.append(f"{name}: unknown engine")
            continue

        model = (creds or {}).get("model") or (
            cfg.ANTHROPIC_MODEL if name == "anthropic" else cfg.OPENAI_MODEL)
        key = cache_key(user, f"{name}:{model}", target)
        hit = cache_get(key)
        if hit:
            log.info("cache hit for %s", section.title[:60])
            if report is not None:
                report.append(f"{name} (cached)")
            return hit

        try:
            text = fn(system, user, creds)
            cache_put(key, text)
            if report is not None:
                report.append(name)
            if cfg.EXPLAIN_GAP_MS:
                time.sleep(cfg.EXPLAIN_GAP_MS / 1000)
            return text
        except Exception as exc:
            msg = cfg.redact(str(exc))
            errors.append(f"{name}: {msg[:160]}")
            log.warning("engine %s failed: %s", name, msg[:200])
            if backend != "auto":
                raise RuntimeError(msg) from None

    raise RuntimeError("Every explanation engine failed — " + "; ".join(errors))


def explain_document(doc: Document, target: int = 320, backend: str = "local",
                     on_progress=None, creds: dict | None = None) -> Document:
    out = Document(title=doc.title, source=doc.source, kind=doc.kind, sections=[])
    for i, sec in enumerate(doc.sections, 1):
        out.sections.append(
            Section(sec.title, explain_section(sec, doc.title, target, backend, creds))
        )
        if on_progress:
            on_progress(i, len(doc.sections))
    return out


# --------------------------------------------------- offline extractive digest

_STOP = set(
    """a an the and or but if then than that this these those of in on at to for from by
    with as is are was were be been being it its he she they them his her their we you i
    not no so such which who whom what when where how there here also very more most can
    could would should may might will just only own same too s t don now""".split()
)


def _extractive(section: Section, target: int) -> str:
    """Pick the highest-signal sentences by word frequency. No network."""
    text = section.text
    sentences, seen = [], set()
    for s in re.split(r"(?<=[.!?])\s+", text):
        s = s.strip()
        key = re.sub(r"\W+", " ", s.lower()).strip()
        if len(s.split()) > 6 and key not in seen:   # skip repeated boilerplate
            seen.add(key)
            sentences.append(s)
    if not sentences:
        return text[: target * 6]

    freq: dict[str, int] = {}
    for w in re.findall(r"[a-z']+", text.lower()):
        if w not in _STOP and len(w) > 2:
            freq[w] = freq.get(w, 0) + 1
    if not freq:
        return " ".join(sentences[:6])

    peak = max(freq.values())
    scored = []
    for i, s in enumerate(sentences):
        words = re.findall(r"[a-z']+", s.lower())
        if not words:
            continue
        score = sum(freq.get(w, 0) / peak for w in words) / (len(words) ** 0.5)
        if i < 3:
            score *= 1.25  # opening sentences usually frame the section
        scored.append((score, i, s))

    scored.sort(reverse=True)
    picked, count = [], 0
    for _score, i, s in scored:
        picked.append((i, s))
        count += len(s.split())
        if count >= target:
            break
    picked.sort()

    return f"{section.title}. Here are the key points. " + " ".join(s for _i, s in picked)
