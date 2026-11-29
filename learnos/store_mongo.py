"""MongoDB behind the same functions as the SQLite store.

Needed because hosted free tiers give you an ephemeral disk: a restart or a
deploy wipes a SQLite file, and with it every bit of learning memory — the
one thing this product exists to keep. MongoDB Atlas M0 is free forever and
survives both.

`store.py` switches to this module when MONGODB_URI is set. Nothing else in
the codebase knows which one is in use.
"""
from __future__ import annotations

import os
import time
import uuid
from typing import Any

_client = None
_db = None


def _conn():
    global _client, _db
    if _db is None:
        from pymongo import ASCENDING, DESCENDING, MongoClient

        uri = os.environ["MONGODB_URI"]
        _client = MongoClient(uri, serverSelectionTimeoutMS=8000, tz_aware=False)
        _db = _client[os.environ.get("MONGODB_DB", "learnos")]
        _db.sources.create_index([("user_id", ASCENDING), ("updated_at", DESCENDING)])
        _db.chunks.create_index([("source_id", ASCENDING), ("ord", ASCENDING)])
        _db.sessions.create_index([("user_id", ASCENDING), ("source_id", ASCENDING)],
                                  unique=True)
        _db.messages.create_index([("session_id", ASCENDING), ("created_at", ASCENDING)])
    return _db


def init() -> None:
    _conn()


def _id() -> str:
    return uuid.uuid4().hex[:16]


def _clean(doc: dict | None) -> dict | None:
    if doc is None:
        return None
    doc.pop("_id", None)
    return doc


# ------------------------------------------------------------------- sources

def add_source(user_id: str, kind: str, title: str, origin: str,
               chunks: list[dict], meta: dict | None = None) -> str:
    db = _conn()
    now = time.time()
    sid = _id()
    db.sources.insert_one({
        "id": sid, "user_id": user_id, "kind": kind, "title": title,
        "origin": origin, "status": "ready", "error": None, "meta": meta or {},
        "created_at": now, "updated_at": now,
    })
    if chunks:
        db.chunks.insert_many([
            {"id": _id(), "source_id": sid, "ord": i, "heading": c.get("heading"),
             "page": c.get("page"), "text": c["text"]}
            for i, c in enumerate(chunks)])
    return sid


def get_source(source_id: str) -> dict | None:
    return _clean(_conn().sources.find_one({"id": source_id}))


def list_sources(user_id: str, limit: int = 50) -> list[dict]:
    db = _conn()
    out = []
    for s in db.sources.find({"user_id": user_id}).sort("updated_at", -1).limit(limit):
        s = _clean(s)
        total = db.chunks.count_documents({"source_id": s["id"]})
        sess = db.sessions.find_one({"user_id": user_id, "source_id": s["id"]})
        cursor = (sess or {}).get("cursor", 0)
        s["chunk_count"] = total
        s["cursor"] = cursor
        s["last_seen"] = (sess or {}).get("updated_at")
        s["progress"] = round(100 * cursor / total) if total else 0
        out.append(s)
    return out


def get_chunks(source_id: str) -> list[dict]:
    return [_clean(c) for c in
            _conn().chunks.find({"source_id": source_id}).sort("ord", 1)]


def get_chunk(source_id: str, ord_: int) -> dict | None:
    return _clean(_conn().chunks.find_one({"source_id": source_id, "ord": ord_}))


def delete_source(source_id: str) -> None:
    db = _conn()
    for sess in db.sessions.find({"source_id": source_id}):
        db.messages.delete_many({"session_id": sess["id"]})
    db.sessions.delete_many({"source_id": source_id})
    db.chunks.delete_many({"source_id": source_id})
    db.sources.delete_one({"id": source_id})


# ------------------------------------------------------------------ sessions

def get_or_create_session(user_id: str, source_id: str, mode: str = "teach",
                          difficulty: str = "beginner") -> dict:
    from .store import VISIT_GAP_SECONDS, new_state

    db = _conn()
    now = time.time()
    row = db.sessions.find_one({"user_id": user_id, "source_id": source_id})
    if row:
        fresh = (now - row.get("updated_at", 0)) > VISIT_GAP_SECONDS
        if fresh:
            db.sessions.update_one({"id": row["id"]},
                                   {"$inc": {"sessions_count": 1},
                                    "$set": {"updated_at": now}})
            row["sessions_count"] = row.get("sessions_count", 1) + 1
        return _clean(row)

    doc = {"id": _id(), "user_id": user_id, "source_id": source_id, "mode": mode,
           "difficulty": difficulty, "cursor": 0, "phase": "explain",
           "state": new_state(), "total_seconds": 0.0, "sessions_count": 1,
           "created_at": now, "updated_at": now}
    db.sessions.insert_one(dict(doc))
    return doc


def get_session(session_id: str) -> dict | None:
    return _clean(_conn().sessions.find_one({"id": session_id}))


def save_session(session_id: str, **fields: Any) -> None:
    if not fields:
        return
    fields["updated_at"] = time.time()
    _conn().sessions.update_one({"id": session_id}, {"$set": fields})


def list_sessions(user_id: str, limit: int = 20) -> list[dict]:
    db = _conn()
    out = []
    for s in db.sessions.find({"user_id": user_id}).sort("updated_at", -1).limit(limit):
        s = _clean(s)
        src = db.sources.find_one({"id": s["source_id"]}) or {}
        total = db.chunks.count_documents({"source_id": s["source_id"]})
        s["title"] = src.get("title", "Untitled")
        s["kind"] = src.get("kind", "text")
        s["chunk_count"] = total
        s["progress"] = round(100 * s["cursor"] / total) if total else 0
        out.append(s)
    return out


# ------------------------------------------------------------------ messages

def add_message(session_id: str, role: str, content: str, action: str | None = None,
                concept: str | None = None, citations: list | None = None) -> dict:
    doc = {"id": _id(), "session_id": session_id, "role": role, "action": action,
           "content": content, "concept": concept, "citations": citations or [],
           "created_at": time.time()}
    _conn().messages.insert_one(dict(doc))
    return doc


def get_messages(session_id: str, limit: int = 200) -> list[dict]:
    return [_clean(m) for m in
            _conn().messages.find({"session_id": session_id})
            .sort("created_at", 1).limit(limit)]


# --------------------------------------------------------------- statistics

def user_stats(user_id: str) -> dict:
    db = _conn()
    sessions = [_clean(s) for s in db.sessions.find({"user_id": user_id})]
    mastered = sum(len(s.get("state", {}).get("completed") or []) for s in sessions)
    weak = sum(len(s.get("state", {}).get("weak_concepts") or []) for s in sessions)
    seconds = sum(s.get("total_seconds") or 0 for s in sessions)
    return {"sources": db.sources.count_documents({"user_id": user_id}),
            "sessions": len(sessions), "concepts_mastered": mastered,
            "weak_concepts": weak, "study_minutes": round(seconds / 60)}
