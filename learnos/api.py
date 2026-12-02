"""HTTP API for LearnOS.

Run:  uvicorn learnos.api:app --reload --port 8800
"""
from __future__ import annotations

import asyncio
import logging
import os
import secrets
import re
import uuid
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from . import ai, ingest, interview, store, teach, voice

logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO").upper(),
                    format="%(asctime)s %(levelname)-7s %(name)s  %(message)s")
log = logging.getLogger("learnos")

UPLOADS = Path(os.environ.get("UPLOAD_DIR") or
               Path(__file__).resolve().parent.parent / "data" / "uploads")
MAX_UPLOAD = int(os.environ.get("MAX_UPLOAD_MB", "60")) * 1024 * 1024
ORIGINS = [o.strip() for o in
           os.environ.get("ALLOWED_ORIGINS", "http://localhost:3000").split(",") if o.strip()]

APP_TOKEN = os.environ.get("APP_TOKEN", "").strip()

app = FastAPI(title="LearnOS", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=ORIGINS, allow_credentials=False,
                   allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def require_token(request, call_next):
    """With APP_TOKEN set, every API call needs it.

    A deployed tutor is an open wallet otherwise: whoever finds the URL can
    spend the model quota and write into the database. Health stays open so
    the platform can probe it, and OPTIONS so CORS preflight still works.
    """
    path = request.url.path
    if (APP_TOKEN
            and path.startswith("/api/")
            and path != "/api/health"
            and request.method != "OPTIONS"):
        if not secrets.compare_digest(request.headers.get("x-app-token", ""), APP_TOKEN):
            return JSONResponse({"detail": "Missing or wrong X-App-Token."},
                                status_code=401)
    return await call_next(request)

# Single local learner until auth lands; every query is already scoped by it.
USER = os.environ.get("LEARNOS_USER", "local")


@app.on_event("startup")
def _startup() -> None:
    store.init()
    UPLOADS.mkdir(parents=True, exist_ok=True)
    log.info("LearnOS ready — db=%s chain=%s", store.DB_PATH, ai.CHAIN)


def _creds(body: dict) -> dict:
    """A key the browser supplied for this request only. Never stored."""
    return {k: v for k, v in {
        "provider": (body.get("provider") or "").strip() or None,
        "key": (body.get("api_key") or "").strip() or None,
        "base_url": (body.get("base_url") or "").strip() or None,
        "model": (body.get("model") or "").strip() or None,
    }.items() if v}


@app.get("/api/health")
def health() -> dict:
    import hashlib
    fp = hashlib.sha256(APP_TOKEN.encode()).hexdigest()[:10] if APP_TOKEN else None
    return {"ok": True, "version": app.version, "ai": ai.available(),
            "token_fingerprint": fp,
            "store": store.BACKEND, "voice": voice.available(),
            "stats": store.user_stats(USER)}


# ------------------------------------------------------------------ library

@app.get("/api/sources")
def sources() -> dict:
    return {"sources": store.list_sources(USER)}


@app.post("/api/sources")
async def add_source(url: str = Form(""), text: str = Form(""), title: str = Form(""),
                     file: UploadFile | None = File(None)) -> dict:
    try:
        if file and file.filename:
            suffix = Path(file.filename).suffix.lower()
            if suffix not in (".pdf", ".epub", ".txt", ".md", ".markdown"):
                raise HTTPException(400, f"Unsupported file type: {suffix or 'unknown'}")
            dest = UPLOADS / f"{uuid.uuid4().hex}{suffix}"
            size = 0
            with dest.open("wb") as fh:
                while block := await file.read(1 << 20):
                    size += len(block)
                    if size > MAX_UPLOAD:
                        dest.unlink(missing_ok=True)
                        raise HTTPException(413, f"Larger than {MAX_UPLOAD >> 20} MB.")
                    fh.write(block)
            kind, name, chunks = await asyncio.to_thread(
                ingest.from_source, str(dest), title or Path(file.filename).stem)
            origin = file.filename
        elif url.strip():
            kind, name, chunks = await asyncio.to_thread(ingest.from_source, url.strip(), title)
            origin = url.strip()
        elif text.strip():
            kind, name, chunks = ingest.from_text(text, title or "Pasted text")
            origin = "pasted"
        else:
            raise HTTPException(400, "Give a URL, a file, or some text.")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(400, str(exc)) from exc

    if not chunks:
        raise HTTPException(400, "Nothing readable in that source.")
    sid = store.add_source(USER, kind, name, origin, chunks)
    log.info("source %s added: %s (%d chunks)", sid, name, len(chunks))
    return {"source_id": sid, "title": name, "kind": kind, "chunks": len(chunks)}


@app.delete("/api/sources/{source_id}")
def remove_source(source_id: str) -> dict:
    store.delete_source(source_id)
    return {"ok": True}


@app.get("/api/sources/{source_id}/chunks/{ord_}")
def chunk(source_id: str, ord_: int) -> dict:
    c = store.get_chunk(source_id, ord_)
    if not c:
        raise HTTPException(404, "No such passage.")
    return c


@app.post("/api/interview/questions")
async def interview_questions(body: dict) -> dict:
    """The questions in one part, with the document's own answers."""
    try:
        return await asyncio.to_thread(
            interview.questions_for, body.get("source_id", ""),
            int(body.get("ord") or 0), _creds(body))
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, ai.redact(exc)) from exc


@app.post("/api/interview/score")
async def interview_score(body: dict) -> dict:
    """Mark a spoken answer against the model answer."""
    return await asyncio.to_thread(
        interview.score, (body.get("question") or "").strip(),
        (body.get("model_answer") or "").strip(),
        (body.get("answer") or "").strip(), _creds(body))


@app.get("/api/sources/{source_id}/parts")
def parts(source_id: str) -> dict:
    """Every part of the document in order, for reading straight through."""
    if not store.get_source(source_id):
        raise HTTPException(404, "No such source.")
    chunks = store.get_chunks(source_id)
    pages = [c["page"] for c in chunks if c["page"]]
    return {"parts": [{"ord": c["ord"], "heading": c["heading"],
                       "page": c["page"], "text": c["text"]} for c in chunks],
            "words": sum(len(c["text"].split()) for c in chunks),
            "first_page": min(pages) if pages else None,
            "last_page": max(pages) if pages else None}


@app.get("/api/sources/{source_id}/search")
def search(source_id: str, q: str = "") -> dict:
    """Lexical search across the source — free, instant, no embeddings."""
    q = q.strip()
    if len(q) < 2:
        return {"q": q, "hits": []}
    pat = re.compile(re.escape(q), re.I)
    hits = []
    for c in store.get_chunks(source_id):
        found = list(pat.finditer(c["text"]))
        if not found:
            continue
        m = found[0]
        a, b = max(0, m.start() - 70), min(len(c["text"]), m.end() + 90)
        hits.append({"ord": c["ord"], "heading": c["heading"], "count": len(found),
                     "snippet": c["text"][a:m.start()], "match": m.group(0),
                     "after": c["text"][m.end():b]})
    return {"q": q, "hits": hits, "total": sum(h["count"] for h in hits)}


# ----------------------------------------------------------------- learning

@app.get("/api/sessions")
def sessions() -> dict:
    return {"sessions": store.list_sessions(USER)}


@app.post("/api/learn/start")
def start(body: dict) -> dict:
    source_id = body.get("source_id")
    if not source_id or not store.get_source(source_id):
        raise HTTPException(404, "No such source.")
    return teach.start_or_resume(USER, source_id,
                                 body.get("mode") or "teach",
                                 body.get("difficulty") or "beginner")


@app.post("/api/learn/next")
async def next_lesson(body: dict) -> dict:
    try:
        return await asyncio.to_thread(teach.next_lesson,
                                       body.get("session_id", ""), _creds(body))
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, ai.redact(exc)) from exc


@app.post("/api/learn/answer")
async def answer(body: dict) -> dict:
    text = (body.get("text") or "").strip()
    if not text:
        raise HTTPException(400, "Write an answer first.")
    try:
        return await asyncio.to_thread(teach.answer, body.get("session_id", ""),
                                       text, _creds(body))
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, ai.redact(exc)) from exc


@app.post("/api/learn/jump")
def jump(body: dict) -> dict:
    return teach.jump(body.get("session_id", ""), int(body.get("ord") or 0))


@app.post("/api/learn/reviewed")
def reviewed(body: dict) -> dict:
    return teach.mark_reviewed(body.get("session_id", ""), body.get("concept", ""))


@app.get("/api/sessions/{session_id}/messages")
def messages(session_id: str) -> dict:
    return {"messages": store.get_messages(session_id)}


@app.get("/api/voices")
def voices() -> dict:
    return {"available": voice.available(), "default": voice.DEFAULT_VOICE,
            "voices": [{"id": v, "label": l} for v, l in voice.VOICES]}


@app.post("/api/speak")
async def speak(body: dict) -> dict:
    """Narrate a lesson. Returns URLs for the audio and the word timings."""
    try:
        out = await voice.speak((body.get("text") or ""),
                                (body.get("voice") or "").strip(),
                                (body.get("rate") or "+0%").strip())
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, str(exc)) from exc
    return {**out, "audio_url": f"/api/audio/{out['key']}",
            "cues_url": f"/api/audio/{out['key']}/cues"}


def _audio_path(key: str, suffix: str) -> Path:
    if not re.fullmatch(r"[0-9a-f]{8,64}", key):
        raise HTTPException(400, "Bad key.")
    path = (voice.AUDIO_DIR / f"{key}{suffix}").resolve()
    if not str(path).startswith(str(voice.AUDIO_DIR.resolve())) or not path.exists():
        raise HTTPException(404, "Not found.")
    return path


@app.get("/api/audio/{key}")
def audio(key: str) -> FileResponse:
    return FileResponse(_audio_path(key, ".mp3"), media_type="audio/mpeg")


@app.get("/api/audio/{key}/cues")
def audio_cues(key: str) -> FileResponse:
    """[[start, length, word], ...] so the text can follow the voice."""
    return FileResponse(_audio_path(key, ".json"), media_type="application/json")


@app.post("/api/models")
def models(body: dict) -> dict:
    """Ask an OpenAI-compatible provider what it offers, so no list goes stale."""
    import json as _json
    import urllib.request as _u

    base = (body.get("base_url") or ai.OPENAI_BASE).rstrip("/")
    if not base.startswith("https://") and "localhost" not in base:
        raise HTTPException(400, "The base URL must be https.")
    key = (body.get("api_key") or ai.OPENAI_KEY or "").strip()
    req = _u.Request(f"{base}/models",
                     headers={"Authorization": f"Bearer {key}",
                              "User-Agent": "LearnOS/0.1"})
    try:
        with _u.urlopen(req, timeout=30) as r:
            data = _json.loads(r.read().decode())
    except Exception as exc:
        raise HTTPException(400, ai.redact(exc)) from exc
    rows = data.get("data") if isinstance(data, dict) else data
    names = sorted({(m.get("id") or m.get("name")) for m in rows or []
                    if isinstance(m, dict) and (m.get("id") or m.get("name"))})
    return {"models": names}
