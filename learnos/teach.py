"""The teaching loop.

Every other product in the research answers questions or generates study
material. This runs a lesson:

    explain -> example -> ask -> wait -> evaluate -> adapt -> next

The waiting is the important part. After asking a question the engine stops
and returns; nothing advances until the learner answers. Evaluation decides
whether the concept is understood, re-taught differently, or marked weak.

Everything the loop learns is written into the session state, so the next
visit can be reconstructed rather than restarted.
"""
from __future__ import annotations

import json
import re
import time
from typing import Any

from . import ai, store

# ----------------------------------------------------------------- prompting

DIFFICULTY = {
    "beginner": ("Assume no background at all. Everyday analogies. Define every "
                 "term you use. Short sentences."),
    "intermediate": ("Use correct terminology with practical examples. Connect to "
                     "related ideas. Assume basic familiarity."),
    "advanced": ("Go deep. Edge cases, trade-offs, performance and design "
                 "implications. Assume strong background."),
}

TEACH_SYSTEM = """You are a patient tutor teaching from one specific passage of a \
document. You are not a chatbot and you do not summarise.

{level}

Teach exactly one concept from the passage. Reply as JSON, nothing else:

{{
  "concept": "<short name of the single concept you are teaching>",
  "explain": "<2-4 short paragraphs teaching it, written to be read aloud>",
  "example": "<one concrete worked example>",
  "question": "<one question that checks understanding; open-ended, not yes/no>"
}}

Rules:
- Teach only what the passage supports. Do not invent facts, numbers or quotes.
- If you add context beyond the passage, say "outside the text" in the explanation.
- Never include the answer to your own question.
- Do not greet or sign off."""

EVAL_SYSTEM = """You are marking a learner's answer to a tutor's question. Reply as \
JSON, nothing else:

{{
  "verdict": "correct" | "partial" | "incorrect",
  "score": <0-100>,
  "feedback": "<2-3 sentences: what was right, what was missing, said kindly>",
  "reteach": "<empty string if correct; otherwise explain the idea a DIFFERENT way, \
with a different example>"
}}

Be honest. A confident wrong answer is still incorrect. "I don't know" is incorrect,
not partial."""


def _json_reply(system: str, user: str, creds: dict | None) -> dict:
    """Ask the model for JSON and cope with it wrapping the object in prose."""
    raw = ai.complete(system, user, creds)
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.S)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start >= 0 and end > start:
            try:
                return json.loads(text[start:end + 1])
            except json.JSONDecodeError:
                pass
    raise ValueError(f"The tutor did not return usable JSON: {text[:200]}")


# -------------------------------------------------------------- the loop

def _passage(session: dict) -> dict | None:
    return store.get_chunk(session["source_id"], session["cursor"])


def _cite(chunk: dict) -> dict:
    return {"ord": chunk["ord"], "heading": chunk["heading"], "page": chunk["page"]}


def start_or_resume(user_id: str, source_id: str, mode: str = "teach",
                    difficulty: str = "beginner") -> dict:
    """Open a session and describe where the learner stands.

    This is the "welcome back" the research says nobody does: it reports the
    actual last explanation and question, not just a page number.
    """
    session = store.get_or_create_session(user_id, source_id, mode, difficulty)
    src = store.get_source(source_id)
    chunks = store.get_chunks(source_id)
    st = session["state"]
    # "Returning" means there is something to recap, not merely that the page
    # was opened before.
    returning = bool(st.get("completed")) or bool(st.get("last_concept")) \
        or session["cursor"] > 0

    return {
        "session": session,
        "source": src,
        "total": len(chunks),
        "returning": returning,
        "recap": recap(session, src, len(chunks)) if returning else None,
        "outline": [{"ord": c["ord"], "heading": c["heading"], "page": c["page"],
                     "done": c["ord"] < session["cursor"]} for c in chunks],
        "messages": store.get_messages(session["id"]),
    }


def recap(session: dict, source: dict, total: int) -> dict:
    """The reconstruction shown on return."""
    st = session["state"]
    done = [c["concept"] for c in st.get("completed", [])]
    weak = list(st.get("weak_concepts", []))
    actions = []
    if weak:
        actions.append({"action": "review", "label": f"Review {weak[0]}",
                        "why": "you struggled with this"})
    if session["cursor"] < total:
        actions.append({"action": "continue",
                        "label": f"Continue from part {session['cursor'] + 1}",
                        "why": "where we stopped"})
    if done:
        actions.append({"action": "quiz", "label": "Quiz me on what we covered",
                        "why": f"{len(done)} concept(s) so far"})
    if not actions:
        actions.append({"action": "continue", "label": "Start the first lesson",
                        "why": "nothing covered yet"})

    return {
        "title": source["title"],
        "position": session["cursor"],
        "total": total,
        "completed": done,
        "weak": weak,
        "last_concept": st.get("last_concept"),
        "last_explanation": st.get("last_explanation"),
        "last_question": st.get("last_question"),
        "sessions": session["sessions_count"],
        "actions": actions,
    }


def next_lesson(session_id: str, creds: dict | None = None) -> dict:
    """Teach the concept at the cursor, then stop and wait for an answer."""
    session = store.get_session(session_id)
    if not session:
        raise ValueError("No such session.")
    chunk = _passage(session)
    if not chunk:
        return {"done": True, "message": "That is the end of this source."}

    st = session["state"]
    known = [c["concept"] for c in st.get("completed", [])]
    user = (
        f"Document: {store.get_source(session['source_id'])['title']}\n"
        f"Passage ({chunk['heading'] or 'part ' + str(chunk['ord'] + 1)}):\n"
        f"---\n{chunk['text'][:12000]}\n---\n"
        + (f"\nThe learner already understands: {', '.join(known[-12:])}. "
           f"Do not re-teach those.\n" if known else "")
    )
    lesson = _json_reply(
        TEACH_SYSTEM.format(level=DIFFICULTY.get(session["difficulty"],
                                                 DIFFICULTY["beginner"])),
        user, creds)

    concept = (lesson.get("concept") or chunk["heading"] or "this section").strip()
    body = (lesson.get("explain") or "").strip()
    example = (lesson.get("example") or "").strip()
    question = (lesson.get("question") or "").strip()

    st["last_concept"] = concept
    st["last_explanation"] = body
    st["last_question"] = question
    st["in_progress"] = {"concept": concept, "attempts": st.get("attempts", 0)}
    store.save_session(session_id, state=st, phase="await_answer")

    cite = [_cite(chunk)]
    store.add_message(session_id, "tutor", body, "explain", concept, cite)
    if example:
        store.add_message(session_id, "tutor", example, "example", concept, cite)
    store.add_message(session_id, "tutor", question, "question", concept, cite)

    return {"done": False, "concept": concept, "explain": body, "example": example,
            "question": question, "citation": cite[0],
            "position": session["cursor"], "phase": "await_answer"}


def answer(session_id: str, text: str, creds: dict | None = None) -> dict:
    """Mark the learner's answer and decide what happens next."""
    session = store.get_session(session_id)
    if not session:
        raise ValueError("No such session.")
    st = session["state"]
    concept = st.get("last_concept") or "this concept"
    question = st.get("last_question") or ""
    store.add_message(session_id, "user", text, "answer", concept)

    chunk = _passage(session)
    user = (
        f"Passage:\n---\n{(chunk['text'][:8000] if chunk else '')}\n---\n"
        f"Concept being taught: {concept}\n"
        f"Tutor asked: {question}\n"
        f"Learner answered: {text}"
    )
    verdict = _json_reply(EVAL_SYSTEM, user, creds)

    v = (verdict.get("verdict") or "partial").lower()
    score = int(verdict.get("score") or 0)
    feedback = (verdict.get("feedback") or "").strip()
    reteach = (verdict.get("reteach") or "").strip()

    st["last_user_answer"] = text
    attempts = int(st.get("attempts", 0)) + 1
    now = time.time()

    if v == "correct" or (v == "partial" and attempts >= 2):
        st.setdefault("completed", []).append(
            {"concept": concept, "mastery": score, "at": now})
        if v == "partial":
            _mark_weak(st, concept, score, attempts)
        st["attempts"] = 0
        st["in_progress"] = None
        advanced = True
        store.save_session(session_id, state=st, phase="explain",
                           cursor=session["cursor"] + 1)
    else:
        _mark_weak(st, concept, score, attempts)
        st["attempts"] = attempts
        advanced = False
        store.save_session(session_id, state=st, phase="explain")

    store.add_message(session_id, "tutor", feedback, "evaluate", concept)
    if reteach and not advanced:
        store.add_message(session_id, "tutor", reteach, "explain", concept)

    return {"verdict": v, "score": score, "feedback": feedback,
            "reteach": reteach if not advanced else "",
            "advanced": advanced, "attempts": st["attempts"],
            "weak_concepts": st["weak_concepts"],
            "completed": [c["concept"] for c in st.get("completed", [])]}


def _mark_weak(state: dict, concept: str, score: int, attempts: int) -> None:
    for row in state.setdefault("struggled", []):
        if row["concept"] == concept:
            row.update(attempts=attempts, last_score=score, needs_review=True)
            break
    else:
        state["struggled"].append({"concept": concept, "attempts": attempts,
                                   "last_score": score, "needs_review": True})
    if concept not in state.setdefault("weak_concepts", []):
        state["weak_concepts"].append(concept)


def jump(session_id: str, ord_: int) -> dict:
    store.save_session(session_id, cursor=max(0, ord_), phase="explain")
    return {"cursor": max(0, ord_)}


def mark_reviewed(session_id: str, concept: str) -> dict:
    """Clear a weak concept once the learner gets it on review."""
    session = store.get_session(session_id)
    st = session["state"]
    st["weak_concepts"] = [c for c in st.get("weak_concepts", []) if c != concept]
    for row in st.get("struggled", []):
        if row["concept"] == concept:
            row["needs_review"] = False
    store.save_session(session_id, state=st)
    return {"weak_concepts": st["weak_concepts"]}
