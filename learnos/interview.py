"""Spoken mock interview.

Reading a question bank aloud does not rehearse anyone. This asks a question,
listens to the answer the person actually says, marks it against the model
answer in their own document, and says what was missing.

Everything is grounded in the uploaded source: the questions are the ones in
the document, and the model answer is the document's, not invented.
"""
from __future__ import annotations

import json
import logging
import re

from . import ai, store

log = logging.getLogger("learnos.interview")

EXTRACT_SYSTEM = """You are given one part of an interview preparation document.
Pull out the interview questions it contains, with the answer the document gives
for each.

Reply as JSON and nothing else:

{"questions": [{"question": "<the question, verbatim where possible>",
                "model_answer": "<the document's answer, condensed to its substance>"}]}

Rules:
- Only questions the document actually poses. Do not invent any.
- If a question has no answer in this part, give "model_answer": "".
- If the part contains no interview questions, return {"questions": []}.
- Keep each model answer under 120 words."""

SCORE_SYSTEM = """You are an interview coach marking a spoken answer. The candidate
answered out loud, so the transcript may have filler words, false starts and
transcription errors — mark the substance, not the grammar.

Reply as JSON and nothing else:

{"score": <0-100>,
 "verdict": "strong" | "adequate" | "weak",
 "covered": ["<point they made well>"],
 "missing": ["<point the model answer has that they did not say>"],
 "feedback": "<2-3 sentences, direct and kind, addressed to them as 'you'>",
 "better_answer": "<a stronger version of THEIR answer, in their voice, 60-90 words, spoken style>"}

Be honest. A vague answer that uses the right words is still weak. If they said
almost nothing, say so and score it low."""


def _json(system: str, user: str, creds: dict | None) -> dict:
    raw = (ai.complete(system, user, creds) or "").strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.S)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        a, b = raw.find("{"), raw.rfind("}")
        if a >= 0 and b > a:
            try:
                return json.loads(raw[a:b + 1])
            except json.JSONDecodeError:
                pass
    raise ValueError(f"The coach did not return usable JSON: {raw[:200]}")


# Fallback when no model is reachable: the document's own numbered questions.
_Q = re.compile(r"(?:^|\n)\s*(?:Q\s*)?(\d{1,3})[.)]\s*(.+?\?)", re.S)


def _offline_questions(text: str) -> list[dict]:
    out = []
    for m in _Q.finditer(text):
        q = re.sub(r"\s+", " ", m.group(2)).strip()
        tail = text[m.end():m.end() + 600]
        answer = re.split(r"\n\s*(?:Q\s*)?\d{1,3}[.)]", tail)[0].strip()
        out.append({"question": q, "model_answer": re.sub(r"\s+", " ", answer)[:600]})
    if not out:
        for line in text.splitlines():
            line = line.strip()
            if line.endswith("?") and len(line.split()) >= 4:
                out.append({"question": line, "model_answer": ""})
    return out[:12]


def questions_for(source_id: str, ord_: int, creds: dict | None = None) -> dict:
    """The questions in one part of a source, with the document's answers."""
    chunk = store.get_chunk(source_id, ord_)
    if not chunk:
        raise ValueError("No such part.")
    text = chunk["text"]

    try:
        data = _json(EXTRACT_SYSTEM, f"---\n{text[:12000]}\n---", creds)
        rows = [q for q in data.get("questions", [])
                if isinstance(q, dict) and (q.get("question") or "").strip()]
    except Exception as exc:
        log.warning("question extraction fell back to the document itself: %s",
                    ai.redact(exc)[:160])
        rows = []

    if not rows:
        rows = _offline_questions(text)

    return {"ord": ord_, "heading": chunk["heading"],
            "questions": [{"question": r["question"].strip(),
                           "model_answer": (r.get("model_answer") or "").strip()}
                          for r in rows]}


def score(question: str, model_answer: str, answer: str,
          creds: dict | None = None) -> dict:
    """Mark what the candidate actually said."""
    answer = (answer or "").strip()
    if len(answer.split()) < 3:
        return {"score": 0, "verdict": "weak", "covered": [], "missing": [],
                "feedback": "I did not catch an answer. Try again — speak for "
                            "twenty seconds or so.",
                "better_answer": ""}

    user = (f"Question asked: {question}\n\n"
            f"The document's model answer: {model_answer or '(none given)'}\n\n"
            f"What the candidate said out loud: {answer}")
    try:
        d = _json(SCORE_SYSTEM, user, creds)
    except Exception as exc:
        # Never leave the candidate with nothing.
        said = len(answer.split())
        return {"score": min(60, said), "verdict": "adequate" if said > 40 else "weak",
                "covered": [], "missing": [],
                "feedback": f"Could not reach the coach ({ai.redact(exc)[:80]}). "
                            f"You spoke about {said} words.",
                "better_answer": model_answer}

    return {
        "score": int(d.get("score") or 0),
        "verdict": (d.get("verdict") or "adequate").lower(),
        "covered": [str(x) for x in (d.get("covered") or [])][:5],
        "missing": [str(x) for x in (d.get("missing") or [])][:5],
        "feedback": (d.get("feedback") or "").strip(),
        "better_answer": (d.get("better_answer") or "").strip() or model_answer,
    }
