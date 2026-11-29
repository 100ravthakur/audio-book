"""The workflow the build prompt calls the highest priority:

    teach -> ask -> answer -> evaluate -> close -> return -> resume with context

Runs entirely offline: no key, no network, no services.
"""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture()
def mod(tmp_path, monkeypatch):
    """A fresh database per test."""
    monkeypatch.setenv("LEARNOS_DB", str(tmp_path / "t.db"))
    monkeypatch.setenv("AI_CHAIN", "offline")
    # A developer's .env may point at a real Atlas cluster. Tests must never
    # touch it: they would be slow, shared, and could corrupt real progress.
    monkeypatch.delenv("MONGODB_URI", raising=False)
    from learnos import ai, store, teach
    importlib.reload(store)
    importlib.reload(ai)
    importlib.reload(teach)
    store.init()
    return store, teach


PASSAGE = """# Compound interest

Compound interest is interest calculated on the original principal and also on
the accumulated interest of previous periods. It is the reason small regular
savings grow into large sums given enough time.

The compounding frequency is how often the accumulated interest is added to
the balance. Interest compounded monthly grows faster than the same rate
compounded annually, because each addition starts earning on its own.

A fee of two percent a year is charged on the whole balance, including gains
that have already compounded, so over thirty years a small fee removes a large
share of the final amount.

# Time in the market

An investor who starts at twenty five and stops at thirty five often ends with
more than one who starts at thirty five and never stops. The first investor
bought time, which is the only input to compounding that cannot be purchased
later on.
"""


def _source(store, title="Interest"):
    from learnos import ingest
    _kind, name, chunks = ingest.from_text(PASSAGE, title)
    return store.add_source("local", "text", name, "pasted", chunks)


def test_a_source_is_chunked_by_heading(mod):
    store, _ = mod
    sid = _source(store)
    chunks = store.get_chunks(sid)
    assert chunks
    assert chunks[0]["heading"] == "Compound interest"
    assert "principal" in chunks[0]["text"]


def test_the_first_visit_has_nothing_to_recap(mod):
    store, teach = mod
    sid = _source(store)
    opened = teach.start_or_resume("local", sid)
    assert opened["returning"] is False
    assert opened["recap"] is None
    assert opened["total"] >= 1


def test_a_lesson_stops_and_waits_for_an_answer(mod):
    store, teach = mod
    sid = _source(store)
    s = teach.start_or_resume("local", sid)["session"]
    lesson = teach.next_lesson(s["id"])

    assert lesson["question"], "a lesson must end by asking something"
    assert lesson["explain"]
    # It must NOT have advanced: the learner has not answered yet.
    assert store.get_session(s["id"])["cursor"] == 0
    assert store.get_session(s["id"])["phase"] == "await_answer"


def test_a_good_answer_advances_and_is_remembered(mod):
    store, teach = mod
    sid = _source(store)
    s = teach.start_or_resume("local", sid)["session"]
    teach.next_lesson(s["id"])

    good = ("Compound interest is interest calculated on the original principal "
            "and also on the accumulated interest of previous periods, which is "
            "why small regular savings grow into large sums given enough time.")
    result = teach.answer(s["id"], good)

    assert result["verdict"] == "correct"
    assert result["advanced"] is True
    after = store.get_session(s["id"])
    assert after["cursor"] == 1
    assert after["state"]["completed"][0]["concept"]


def test_a_poor_answer_reteaches_instead_of_moving_on(mod):
    store, teach = mod
    sid = _source(store)
    s = teach.start_or_resume("local", sid)["session"]
    teach.next_lesson(s["id"])

    result = teach.answer(s["id"], "no idea")
    assert result["verdict"] == "incorrect"
    assert result["advanced"] is False
    assert result["reteach"], "a wrong answer must be met with another explanation"
    assert store.get_session(s["id"])["cursor"] == 0, "must not skip ahead"
    assert result["weak_concepts"], "the concept is now a known weak spot"


def test_the_weak_concept_survives_and_can_be_cleared(mod):
    store, teach = mod
    sid = _source(store)
    s = teach.start_or_resume("local", sid)["session"]
    teach.next_lesson(s["id"])
    concept = teach.answer(s["id"], "dunno")["weak_concepts"][0]

    assert concept in store.get_session(s["id"])["state"]["weak_concepts"]
    teach.mark_reviewed(s["id"], concept)
    assert concept not in store.get_session(s["id"])["state"]["weak_concepts"]


def test_coming_back_reconstructs_the_teaching_context(mod):
    """The differentiator: not a page number, the actual lesson."""
    store, teach = mod
    sid = _source(store)
    s = teach.start_or_resume("local", sid)["session"]
    lesson = teach.next_lesson(s["id"])
    teach.answer(s["id"], "no idea what that means")

    # ---- the learner closes the app; nothing is held in memory ----
    reopened = teach.start_or_resume("local", sid)
    recap = reopened["recap"]

    assert reopened["returning"] is True
    assert recap is not None
    assert recap["last_concept"] == lesson["concept"]
    assert recap["last_question"] == lesson["question"]
    assert recap["last_explanation"], "it remembers what it actually said"
    assert recap["weak"], "and what the learner struggled with"
    assert any(a["action"] == "review" for a in recap["actions"]), \
        "the weak concept should be offered for review first"
    assert recap["sessions"] >= 1


def test_progress_and_outline_reflect_what_was_learned(mod):
    store, teach = mod
    sid = _source(store)
    s = teach.start_or_resume("local", sid)["session"]
    teach.next_lesson(s["id"])
    teach.answer(s["id"], "Compound interest is interest on the principal and on "
                          "the accumulated interest of previous periods over time.")

    lib = store.list_sources("local")[0]
    assert lib["progress"] > 0
    outline = teach.start_or_resume("local", sid)["outline"]
    assert outline[0]["done"] is True
    assert outline[-1]["done"] is False


def test_the_conversation_is_kept_in_order(mod):
    store, teach = mod
    sid = _source(store)
    s = teach.start_or_resume("local", sid)["session"]
    teach.next_lesson(s["id"])
    teach.answer(s["id"], "something vague")

    actions = [m["action"] for m in store.get_messages(s["id"])]
    assert actions[0] == "explain"
    assert "question" in actions
    assert "answer" in actions
    assert "evaluate" in actions


def test_stats_count_what_was_mastered(mod):
    store, teach = mod
    sid = _source(store)
    s = teach.start_or_resume("local", sid)["session"]
    teach.next_lesson(s["id"])
    teach.answer(s["id"], "Compound interest is interest calculated on the original "
                          "principal and also the accumulated interest of previous periods.")
    stats = store.user_stats("local")
    assert stats["sources"] == 1
    assert stats["concepts_mastered"] >= 1
