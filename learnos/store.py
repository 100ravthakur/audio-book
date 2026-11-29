"""Persistence for LearnOS.

SQLite today, because it needs no service and the app has to run on a laptop
with nothing installed. Everything goes through the functions in this module,
so moving to MongoDB later is a rewrite of this file and nothing else.

The learning session is the heart of the product: it is what no competitor
keeps. It is stored as indexed columns for the things we query on, plus one
JSON blob for the parts whose shape will keep changing.
"""
from __future__ import annotations

import json
import os
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

DB_PATH = Path(os.environ.get("LEARNOS_DB") or
               Path(__file__).resolve().parent.parent / "data" / "learnos.db")

# How long away counts as coming back rather than still being here.
VISIT_GAP_SECONDS = int(os.environ.get("VISIT_GAP_SECONDS", "600"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS sources (
  id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL,
  kind TEXT NOT NULL,                 -- pdf | web | epub | text | youtube | code
  title TEXT NOT NULL,
  origin TEXT,                        -- url or filename
  status TEXT NOT NULL DEFAULT 'ready',
  error TEXT,
  meta TEXT NOT NULL DEFAULT '{}',
  created_at REAL NOT NULL,
  updated_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sources_user ON sources(user_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS chunks (
  id TEXT PRIMARY KEY,
  source_id TEXT NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
  ord INTEGER NOT NULL,               -- position in the document
  heading TEXT,
  page INTEGER,
  text TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_chunks_source ON chunks(source_id, ord);

CREATE TABLE IF NOT EXISTS sessions (
  id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL,
  source_id TEXT NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
  mode TEXT NOT NULL DEFAULT 'teach',
  difficulty TEXT NOT NULL DEFAULT 'beginner',
  cursor INTEGER NOT NULL DEFAULT 0,  -- which chunk we are teaching
  phase TEXT NOT NULL DEFAULT 'explain',
  state TEXT NOT NULL DEFAULT '{}',   -- the flexible part, see new_state()
  total_seconds REAL NOT NULL DEFAULT 0,
  sessions_count INTEGER NOT NULL DEFAULT 1,
  created_at REAL NOT NULL,
  updated_at REAL NOT NULL,
  UNIQUE(user_id, source_id)
);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS messages (
  id TEXT PRIMARY KEY,
  session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
  role TEXT NOT NULL,                 -- user | tutor
  action TEXT,                        -- explain | example | question | evaluate | answer
  content TEXT NOT NULL,
  concept TEXT,
  citations TEXT NOT NULL DEFAULT '[]',
  created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, created_at);
"""


def new_state() -> dict:
    """The shape of the learning memory blob."""
    return {
        "last_concept": None,
        "last_explanation": None,
        "last_question": None,
        "last_user_answer": None,
        "completed": [],      # [{concept, mastery, at}]
        "struggled": [],      # [{concept, attempts, last_score, needs_review}]
        "in_progress": None,  # {concept, attempts}
        "weak_concepts": [],
        "quiz_history": [],   # [{concept, score, at}]
        "attempts": 0,
    }


@contextmanager
def db() -> Iterator[sqlite3.Connection]:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")   # survives a crash mid-lesson
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init() -> None:
    with db() as conn:
        conn.executescript(SCHEMA)


def _id() -> str:
    return uuid.uuid4().hex[:16]


def _row(r: sqlite3.Row | None) -> dict | None:
    return dict(r) if r is not None else None


# ------------------------------------------------------------------- sources

def add_source(user_id: str, kind: str, title: str, origin: str,
               chunks: list[dict], meta: dict | None = None) -> str:
    """Store a parsed document and its chunks. Returns the source id."""
    now = time.time()
    sid = _id()
    with db() as conn:
        conn.execute(
            "INSERT INTO sources (id,user_id,kind,title,origin,status,meta,"
            "created_at,updated_at) VALUES (?,?,?,?,?,'ready',?,?,?)",
            (sid, user_id, kind, title, origin, json.dumps(meta or {}), now, now),
        )
        conn.executemany(
            "INSERT INTO chunks (id,source_id,ord,heading,page,text) VALUES (?,?,?,?,?,?)",
            [(_id(), sid, i, c.get("heading"), c.get("page"), c["text"])
             for i, c in enumerate(chunks)],
        )
    return sid


def get_source(source_id: str) -> dict | None:
    with db() as conn:
        row = _row(conn.execute("SELECT * FROM sources WHERE id=?", (source_id,)).fetchone())
    if row:
        row["meta"] = json.loads(row["meta"])
    return row


def list_sources(user_id: str, limit: int = 50) -> list[dict]:
    """Library view: every source with how far through it the learner is."""
    with db() as conn:
        rows = conn.execute(
            "SELECT s.*, "
            "  (SELECT COUNT(*) FROM chunks c WHERE c.source_id=s.id) AS chunk_count, "
            "  (SELECT cursor FROM sessions x WHERE x.source_id=s.id "
            "     AND x.user_id=s.user_id) AS cursor, "
            "  (SELECT updated_at FROM sessions x WHERE x.source_id=s.id "
            "     AND x.user_id=s.user_id) AS last_seen "
            "FROM sources s WHERE s.user_id=? ORDER BY s.updated_at DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["meta"] = json.loads(d["meta"])
        total = d["chunk_count"] or 0
        d["progress"] = round(100 * (d["cursor"] or 0) / total) if total else 0
        out.append(d)
    return out


def get_chunks(source_id: str) -> list[dict]:
    with db() as conn:
        return [dict(r) for r in conn.execute(
            "SELECT * FROM chunks WHERE source_id=? ORDER BY ord", (source_id,))]


def get_chunk(source_id: str, ord_: int) -> dict | None:
    with db() as conn:
        return _row(conn.execute(
            "SELECT * FROM chunks WHERE source_id=? AND ord=?", (source_id, ord_)).fetchone())


def delete_source(source_id: str) -> None:
    with db() as conn:
        conn.execute("DELETE FROM sources WHERE id=?", (source_id,))


# ------------------------------------------------------------------ sessions

def get_or_create_session(user_id: str, source_id: str, mode: str = "teach",
                          difficulty: str = "beginner") -> dict:
    """One session per learner per source — that is what makes resume possible."""
    now = time.time()
    with db() as conn:
        row = conn.execute(
            "SELECT * FROM sessions WHERE user_id=? AND source_id=?",
            (user_id, source_id)).fetchone()
        if row:
            # A visit is a return after a real gap, not every page render —
            # Next.js alone opens this several times per navigation.
            fresh_visit = (now - row["updated_at"]) > VISIT_GAP_SECONDS
            if fresh_visit:
                conn.execute(
                    "UPDATE sessions SET sessions_count = sessions_count + 1, "
                    "updated_at=? WHERE id=?", (now, row["id"]))
            out = dict(row)
            out["sessions_count"] += 1 if fresh_visit else 0
        else:
            sid = _id()
            conn.execute(
                "INSERT INTO sessions (id,user_id,source_id,mode,difficulty,state,"
                "created_at,updated_at) VALUES (?,?,?,?,?,?,?,?)",
                (sid, user_id, source_id, mode, difficulty,
                 json.dumps(new_state()), now, now))
            out = dict(conn.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone())
    out["state"] = json.loads(out["state"])
    return out


def get_session(session_id: str) -> dict | None:
    with db() as conn:
        row = _row(conn.execute("SELECT * FROM sessions WHERE id=?", (session_id,)).fetchone())
    if row:
        row["state"] = json.loads(row["state"])
    return row


def save_session(session_id: str, **fields: Any) -> None:
    """Persist whatever changed. `state` may be passed as a dict."""
    if not fields:
        return
    if isinstance(fields.get("state"), dict):
        fields["state"] = json.dumps(fields["state"])
    fields["updated_at"] = time.time()
    cols = ", ".join(f"{k}=?" for k in fields)
    with db() as conn:
        conn.execute(f"UPDATE sessions SET {cols} WHERE id=?",
                     (*fields.values(), session_id))


def list_sessions(user_id: str, limit: int = 20) -> list[dict]:
    with db() as conn:
        rows = conn.execute(
            "SELECT s.*, src.title, src.kind, "
            "  (SELECT COUNT(*) FROM chunks c WHERE c.source_id=s.source_id) AS chunk_count "
            "FROM sessions s JOIN sources src ON src.id = s.source_id "
            "WHERE s.user_id=? ORDER BY s.updated_at DESC LIMIT ?",
            (user_id, limit)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["state"] = json.loads(d["state"])
        total = d["chunk_count"] or 0
        d["progress"] = round(100 * d["cursor"] / total) if total else 0
        out.append(d)
    return out


# ------------------------------------------------------------------ messages

def add_message(session_id: str, role: str, content: str, action: str | None = None,
                concept: str | None = None, citations: list | None = None) -> dict:
    now = time.time()
    mid = _id()
    with db() as conn:
        conn.execute(
            "INSERT INTO messages (id,session_id,role,action,content,concept,"
            "citations,created_at) VALUES (?,?,?,?,?,?,?,?)",
            (mid, session_id, role, action, content, concept,
             json.dumps(citations or []), now))
    return {"id": mid, "session_id": session_id, "role": role, "action": action,
            "content": content, "concept": concept, "citations": citations or [],
            "created_at": now}


def get_messages(session_id: str, limit: int = 200) -> list[dict]:
    with db() as conn:
        rows = conn.execute(
            "SELECT * FROM messages WHERE session_id=? ORDER BY created_at LIMIT ?",
            (session_id, limit)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["citations"] = json.loads(d["citations"])
        out.append(d)
    return out


# --------------------------------------------------------------- statistics

def user_stats(user_id: str) -> dict:
    with db() as conn:
        sources = conn.execute(
            "SELECT COUNT(*) c FROM sources WHERE user_id=?", (user_id,)).fetchone()["c"]
        rows = conn.execute(
            "SELECT state, total_seconds FROM sessions WHERE user_id=?", (user_id,)).fetchall()
    mastered = weak = 0
    seconds = 0.0
    for r in rows:
        st = json.loads(r["state"])
        mastered += len(st.get("completed") or [])
        weak += len(st.get("weak_concepts") or [])
        seconds += r["total_seconds"] or 0
    return {"sources": sources, "sessions": len(rows), "concepts_mastered": mastered,
            "weak_concepts": weak, "study_minutes": round(seconds / 60)}


# ---------------------------------------------------------------- backend swap
#
# Hosted free tiers hand you an ephemeral disk: a restart wipes a SQLite file
# and every bit of learning memory with it. Set MONGODB_URI and the same
# functions are served from MongoDB Atlas instead. Nothing else changes.

if os.environ.get("MONGODB_URI"):
    from . import store_mongo as _m

    init = _m.init
    add_source = _m.add_source
    get_source = _m.get_source
    list_sources = _m.list_sources
    get_chunks = _m.get_chunks
    get_chunk = _m.get_chunk
    delete_source = _m.delete_source
    get_or_create_session = _m.get_or_create_session
    get_session = _m.get_session
    save_session = _m.save_session
    list_sessions = _m.list_sessions
    add_message = _m.add_message
    get_messages = _m.get_messages
    user_stats = _m.user_stats
    BACKEND = "mongodb"
else:
    BACKEND = "sqlite"
