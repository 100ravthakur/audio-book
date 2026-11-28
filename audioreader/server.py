"""Web API + local UI.

Run locally:   audioreader serve
Run hosted:    uvicorn audioreader.server:app --host 0.0.0.0 --port $PORT

Configuration (all optional, read from the environment):
  ALLOWED_ORIGINS   comma-separated origins allowed to call the API ("*" default)
  APP_TOKEN         if set, every /api call must send  X-App-Token: <value>
  MAX_UPLOAD_MB     largest file accepted            (default 120)
  MAX_SECTIONS      most sections per render job     (default 0 = no limit)
  JOB_TTL_MIN       delete a finished job's audio after N minutes (default 60)
"""
from __future__ import annotations

import asyncio
import logging
import shutil
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response

from . import __version__
from . import config as cfg
from .extract import load
from .model import Document
from .tts import DEFAULT_VOICE, PRESETS, list_voices, resolve_voice, speak_async

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"

WORK = Path(cfg.WORK_DIR)
try:
    WORK.mkdir(parents=True, exist_ok=True)
except OSError:                      # hosted disks are often read-only
    WORK = Path("/tmp/audioreader")
    WORK.mkdir(parents=True, exist_ok=True)

MAX_UPLOAD = cfg.MAX_UPLOAD_MB * 1024 * 1024
MAX_SECTIONS = cfg.MAX_SECTIONS
JOB_TTL = cfg.JOB_TTL_MIN * 60
APP_TOKEN = cfg.APP_TOKEN
ORIGINS = cfg.ALLOWED_ORIGINS

logging.basicConfig(
    level=getattr(logging, cfg.LOG_LEVEL, logging.INFO),
    format="%(asctime)s %(levelname)-7s %(name)s  %(message)s",
)
log = logging.getLogger("audioreader")

app = FastAPI(title="AudioReader", version=__version__)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ORIGINS,
    allow_credentials=False,   # no cookies: a wildcard origin is safe here
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

DOCS: dict[str, Document] = {}
JOBS: dict[str, "Job"] = {}


@dataclass
class Job:
    id: str
    title: str
    total: int
    done: int = 0
    state: str = "running"  # running | done | error
    message: str = ""
    created: float = field(default_factory=time.time)
    tracks: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def check_token(token: str | None) -> None:
    if APP_TOKEN and token != APP_TOKEN:
        raise HTTPException(401, "Missing or wrong X-App-Token.")


def sweep() -> None:
    """Drop expired jobs and their audio so a long-lived instance stays small."""
    now = time.time()
    for jid, job in list(JOBS.items()):
        if job.state != "running" and now - job.created > JOB_TTL:
            shutil.rmtree(WORK / jid, ignore_errors=True)
            JOBS.pop(jid, None)
    for doc_id in list(DOCS):
        if len(DOCS) > 40:
            DOCS.pop(doc_id, None)


# ---------------------------------------------------------------------- routes

@app.get("/", response_class=HTMLResponse)
async def index() -> str:
    return (WEB / "index.html").read_text(encoding="utf-8")


@app.get("/config.js")
async def config_js() -> Response:
    path = WEB / "config.js"
    body = path.read_text(encoding="utf-8") if path.exists() else ""
    return Response(body, media_type="application/javascript")


@app.get("/api/health")
async def health() -> dict:
    from .explain import available

    return {
        "ok": True,
        "version": __version__,
        "auth": bool(APP_TOKEN),
        "max_upload_mb": MAX_UPLOAD // 1024 // 1024,
        "max_sections": MAX_SECTIONS or None,
        "jobs": len(JOBS),
        "config": cfg.summary(),
        "explain": available(),
    }


@app.get("/api/voices")
async def api_voices(q: str = "") -> dict:
    rows = await list_voices(q)
    return {"presets": PRESETS, "voices": rows}


@app.post("/api/analyze")
async def api_analyze(
    url: str = Form(""),
    file: UploadFile | None = File(None),
    x_app_token: str | None = Header(None),
) -> JSONResponse:
    """Read the source and return its structure. No audio yet."""
    check_token(x_app_token)
    sweep()

    source: str
    if file and file.filename:
        suffix = Path(file.filename).suffix.lower()
        if suffix not in (".pdf", ".epub", ".txt", ".md"):
            raise HTTPException(400, f"Unsupported file type: {suffix or 'unknown'}")
        dest = WORK / f"{uuid.uuid4().hex}{suffix}"
        size = 0
        with dest.open("wb") as out:
            while chunk := await file.read(1 << 20):
                size += len(chunk)
                if size > MAX_UPLOAD:
                    out.close()
                    dest.unlink(missing_ok=True)
                    raise HTTPException(
                        413, f"File larger than {MAX_UPLOAD // 1024 // 1024} MB."
                    )
                out.write(chunk)
        source = str(dest)
    elif url.strip():
        source = url.strip()
    else:
        raise HTTPException(400, "Give a URL or choose a file.")

    try:
        doc = await asyncio.to_thread(load, source)
    except Exception as exc:
        raise HTTPException(400, str(exc)) from exc

    doc_id = uuid.uuid4().hex[:12]
    DOCS[doc_id] = doc
    return JSONResponse(
        {
            "doc_id": doc_id,
            "title": doc.title,
            "kind": doc.kind,
            "words": doc.words,
            "minutes": round(doc.est_minutes()),
            "sections": [
                {"n": i + 1, "title": s.title, "words": s.words,
                 "minutes": round(s.words / 165, 1)}
                for i, s in enumerate(doc.sections)
            ],
        }
    )


@app.get("/api/section/{doc_id}/{n}")
async def api_section(doc_id: str, n: int, x_app_token: str | None = Header(None)) -> dict:
    """The extracted text of one section, for the reading pane."""
    check_token(x_app_token)
    doc = DOCS.get(doc_id)
    if not doc:
        raise HTTPException(404, "That document is no longer loaded. Analyze again.")
    if not 1 <= n <= len(doc.sections):
        raise HTTPException(404, "No such section.")
    sec = doc.sections[n - 1]
    return {"n": n, "title": sec.title, "words": sec.words, "text": sec.text[:200_000]}


@app.post("/api/models")
async def api_models(payload: dict, x_app_token: str | None = Header(None)) -> dict:
    """What models the chosen provider offers, asked with the caller's key."""
    check_token(x_app_token)
    from .explain import list_models

    try:
        names = await asyncio.to_thread(
            list_models,
            (payload.get("base_url") or "").strip(),
            (payload.get("api_key") or "").strip(),
        )
    except Exception as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"models": names}


@app.get("/api/search/{doc_id}")
async def api_search(doc_id: str, q: str = "",
                     x_app_token: str | None = Header(None)) -> dict:
    """Find a phrase across the whole document, with a little context."""
    import re as _re

    check_token(x_app_token)
    doc = DOCS.get(doc_id)
    if not doc:
        raise HTTPException(404, "That document is no longer loaded. Analyze again.")
    q = q.strip()
    if len(q) < 2:
        return {"q": q, "hits": [], "total": 0}

    pat = _re.compile(_re.escape(q), _re.I)
    hits, total = [], 0
    for i, sec in enumerate(doc.sections, 1):
        found = list(pat.finditer(sec.text))
        if not found:
            continue
        total += len(found)
        snippets = []
        for m in found[:4]:
            a, b = max(0, m.start() - 60), min(len(sec.text), m.end() + 80)
            snippets.append({
                "before": ("…" if a else "") + sec.text[a:m.start()].replace("\n", " "),
                "match": sec.text[m.start():m.end()],
                "after": sec.text[m.end():b].replace("\n", " ") + ("…" if b < len(sec.text) else ""),
                "at": m.start(),
            })
        hits.append({"n": i, "title": sec.title, "count": len(found),
                     "snippets": snippets})
    return {"q": q, "hits": hits, "total": total}


@app.post("/api/render")
async def api_render(payload: dict, x_app_token: str | None = Header(None)) -> dict:
    check_token(x_app_token)
    sweep()

    doc = DOCS.get(payload.get("doc_id", ""))
    if not doc:
        raise HTTPException(
            404,
            "That document is no longer loaded — the server restarted, or it "
            "has been idle a while. Press Analyze again.",
        )

    wanted = payload.get("sections") or list(range(1, len(doc.sections) + 1))
    picked = [(n, doc.sections[n - 1]) for n in wanted if 1 <= n <= len(doc.sections)]
    if not picked:
        raise HTTPException(400, "No sections selected.")
    if MAX_SECTIONS and len(picked) > MAX_SECTIONS:
        raise HTTPException(
            400,
            f"This instance renders at most {MAX_SECTIONS} sections at a time. "
            f"Pick fewer, or run AudioReader locally for the whole book.",
        )

    mode = payload.get("mode", "read")
    backend = payload.get("backend", "local")
    voice = resolve_voice(payload.get("voice") or DEFAULT_VOICE)
    rate = payload.get("rate") or "+0%"
    target = int(payload.get("target") or 320)

    # The caller may bring their own API key for this request. It is held only
    # for the length of the job, never written to disk and never logged.
    creds = {
        "key": (payload.get("api_key") or "").strip(),
        "base_url": (payload.get("base_url") or "").strip(),
        "model": (payload.get("model") or "").strip(),
    }
    creds = {k: v for k, v in creds.items() if v} or None

    job = Job(id=uuid.uuid4().hex[:12], title=doc.title, total=len(picked))
    JOBS[job.id] = job
    out_dir = WORK / job.id
    out_dir.mkdir(parents=True, exist_ok=True)

    asyncio.create_task(
        _run_job(job, doc, picked, out_dir, mode, backend, voice, rate, target, creds)
    )
    return {"job_id": job.id, "total": job.total}


async def _run_job(job, doc, picked, out_dir, mode, backend, voice, rate, target,
                   creds=None):
    from .explain import explain_section

    started = time.time()
    log.info("job %s started: %d section(s), mode=%s engine=%s voice=%s",
             job.id, len(picked), mode, backend, voice)
    try:
        for n, sec in picked:
            text = sec.text
            if mode == "explain":
                used: list[str] = []
                try:
                    text = await asyncio.to_thread(
                        explain_section, sec, doc.title, target, backend, creds, used
                    )
                    # The chain can quietly end at the outline; say so.
                    if backend == "auto" and used and used[-1] == "local"                             and cfg.EXPLAIN_CHAIN[:1] != ["local"]:
                        job.notes.append(
                            f"Section {n}: no explanation engine answered, "
                            f"used the offline outline.")
                except Exception as exc:
                    # One chapter failing must not lose the whole book: say so
                    # and carry on with the offline outline for this one.
                    log.warning("job %s: explanation fell back to offline on "
                                "section %s: %s", job.id, n, cfg.redact(str(exc))[:200])
                    job.notes.append(f"Section {n}: {cfg.redact(str(exc))[:160]}")
                    text = await asyncio.to_thread(
                        explain_section, sec, doc.title, target, "local", None
                    )
            path = out_dir / f"{n:03d}.mp3"
            await speak_async(f"{sec.title}.\n\n{text}", path, voice=voice, rate=rate,
                              cue_path=out_dir / f"{n:03d}.json")
            (out_dir / f"{n:03d}.txt").write_text(text, encoding="utf-8")
            job.tracks.append(
                {
                    "n": n,
                    "title": sec.title,
                    "url": f"/api/audio/{job.id}/{n:03d}",
                    "text_url": f"/api/text/{job.id}/{n:03d}",
                    "cues_url": f"/api/cues/{job.id}/{n:03d}",
                    "size_mb": round(path.stat().st_size / 1024 / 1024, 2),
                }
            )
            job.done += 1
        job.state = "done"
        log.info("job %s finished: %d track(s) in %.0fs%s", job.id, job.done,
                 time.time() - started,
                 f" ({len(job.notes)} fell back)" if job.notes else "")
    except Exception as exc:
        job.state = "error"
        job.message = cfg.redact(str(exc))
        log.error("job %s failed: %s", job.id, job.message[:300])


@app.get("/api/job/{job_id}")
async def api_job(job_id: str) -> dict:
    job = JOBS.get(job_id)
    if not job:
        # Jobs live in memory, so a restart (a deploy, or a free-plan instance
        # waking from sleep) loses them. Say so rather than "unknown".
        raise HTTPException(
            404,
            "That job is gone — the server restarted while it was running. "
            "Nothing is lost on your side: press Generate again.",
        )
    return {
        "state": job.state,
        "done": job.done,
        "total": job.total,
        "message": job.message,
        "notes": job.notes,
        "title": job.title,
        "tracks": job.tracks,
    }


def _safe_file(job_id: str, name: str, suffix: str) -> Path:
    if not job_id.isalnum() or not name.isdigit():
        raise HTTPException(400, "Bad path.")
    path = (WORK / job_id / f"{name}{suffix}").resolve()
    if not str(path).startswith(str(WORK.resolve())) or not path.exists():
        raise HTTPException(404, "Not found.")
    return path


@app.get("/api/audio/{job_id}/{name}")
async def api_audio(job_id: str, name: str) -> FileResponse:
    return FileResponse(_safe_file(job_id, name, ".mp3"), media_type="audio/mpeg")


@app.get("/api/text/{job_id}/{name}")
async def api_text(job_id: str, name: str) -> FileResponse:
    return FileResponse(_safe_file(job_id, name, ".txt"), media_type="text/plain")


@app.get("/api/cues/{job_id}/{name}")
async def api_cues(job_id: str, name: str) -> FileResponse:
    """Word timings: what was said, and exactly when."""
    return FileResponse(_safe_file(job_id, name, ".json"), media_type="application/json")


@app.post("/api/cleanup")
async def api_cleanup(x_app_token: str | None = Header(None)) -> dict:
    check_token(x_app_token)
    shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir(parents=True, exist_ok=True)
    DOCS.clear()
    JOBS.clear()
    return {"ok": True}
