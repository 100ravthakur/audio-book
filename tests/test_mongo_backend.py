"""The MongoDB store must behave exactly like the SQLite one.

Hosted free tiers wipe the disk, so Atlas is what keeps learning memory
alive in production — which means this path has to be proven, not assumed.
Runs against an in-memory Mongo, so no server and no credentials.
"""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

mongomock = pytest.importorskip("mongomock")


@pytest.fixture()
def mod(monkeypatch):
    """store.py, but every call served by MongoDB."""
    monkeypatch.setenv("MONGODB_URI", "mongodb://localhost:27017/test")
    monkeypatch.setenv("AI_CHAIN", "offline")
    from learnos import ai, store, store_mongo, teach

    importlib.reload(store_mongo)
    importlib.reload(store)          # picks up the Mongo branch
    importlib.reload(ai)
    importlib.reload(teach)

    store_mongo._db = mongomock.MongoClient()["learnos"]
    assert store.BACKEND == "mongodb"
    return store, teach


PASSAGE = """# Compound interest

Compound interest is interest calculated on the original principal and also on
the accumulated interest of previous periods. It is the reason small regular
savings grow into large sums given enough time.

# Time in the market

An investor who starts at twenty five and stops at thirty five often ends with
more than one who starts at thirty five and never stops, because the first
bought time, the only input to compounding you cannot purchase later.
"""


def _source(store):
    from learnos import ingest
    _k, title, chunks = ingest.from_text(PASSAGE, "Interest")
    return store.add_source("local", "text", title, "pasted", chunks)


def test_a_source_round_trips(mod):
    store, _ = mod
    sid = _source(store)
    assert store.get_source(sid)["title"] == "Interest"
    chunks = store.get_chunks(sid)
    assert len(chunks) >= 2
    assert chunks[0]["ord"] == 0
    assert store.get_chunk(sid, 1)["ord"] == 1


def test_one_session_per_learner_per_source(mod):
    store, _ = mod
    sid = _source(store)
    a = store.get_or_create_session("local", sid)
    b = store.get_or_create_session("local", sid)
    assert a["id"] == b["id"], "reopening must not start a second session"


def test_the_whole_loop_survives_in_mongo(mod):
    """The same workflow the SQLite tests cover, on the production store."""
    store, teach = mod
    sid = _source(store)
    s = teach.start_or_resume("local", sid)["session"]

    lesson = teach.next_lesson(s["id"])
    assert lesson["question"]
    assert store.get_session(s["id"])["cursor"] == 0, "must wait for an answer"

    bad = teach.answer(s["id"], "no idea")
    assert bad["verdict"] == "incorrect"
    assert bad["advanced"] is False
    assert bad["weak_concepts"]

    good = teach.answer(s["id"],
                        "Compound interest is interest calculated on the original "
                        "principal and also on the accumulated interest of previous "
                        "periods, so savings grow given enough time.")
    assert good["advanced"] is True
    assert store.get_session(s["id"])["cursor"] == 1

    # ---- the learner leaves; everything must come back from the database ----
    again = teach.start_or_resume("local", sid)
    assert again["returning"] is True
    assert again["recap"]["last_concept"] == lesson["concept"]
    assert again["recap"]["last_question"] == lesson["question"]
    assert again["recap"]["weak"]
    assert again["outline"][0]["done"] is True


def test_messages_keep_their_order(mod):
    store, teach = mod
    sid = _source(store)
    s = teach.start_or_resume("local", sid)["session"]
    teach.next_lesson(s["id"])
    teach.answer(s["id"], "something vague")
    actions = [m["action"] for m in store.get_messages(s["id"])]
    assert actions[0] == "explain"
    assert "question" in actions and "answer" in actions and "evaluate" in actions


def test_library_and_stats_report_progress(mod):
    store, teach = mod
    sid = _source(store)
    s = teach.start_or_resume("local", sid)["session"]
    teach.next_lesson(s["id"])
    teach.answer(s["id"], "Compound interest is interest on the original principal "
                          "and on accumulated interest of previous periods.")
    lib = store.list_sources("local")[0]
    assert lib["chunk_count"] >= 2
    assert lib["progress"] > 0
    assert store.list_sessions("local")[0]["title"] == "Interest"
    stats = store.user_stats("local")
    assert stats["sources"] == 1 and stats["concepts_mastered"] >= 1


def test_deleting_a_source_takes_its_chunks_and_session(mod):
    store, teach = mod
    sid = _source(store)
    s = teach.start_or_resume("local", sid)["session"]
    teach.next_lesson(s["id"])
    store.delete_source(sid)
    assert store.get_source(sid) is None
    assert store.get_chunks(sid) == []
    assert store.get_session(s["id"]) is None
