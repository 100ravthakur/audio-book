"""Turn anything into a source plus ordered, teachable chunks.

Parsing is borrowed from the reader project (audioreader) when it is
installed — it already handles PDF table-of-contents chapters, article
extraction, EPUB and PDF-behind-a-URL. Without it, plain text and simple
PDF/HTML still work, so this module never hard-fails on a missing import.

Chunking is semantic, not by character count: a chunk is a heading's worth
of text, split only when it grows too long to teach in one go.
"""
from __future__ import annotations

import re
from pathlib import Path

TARGET_WORDS = 450          # about one lesson's worth
MAX_WORDS = 900


def _reader_load():
    """The reader's parsers. Same project now, so this is a plain import."""
    try:
        from audioreader.extract import load
        return load
    except ImportError:          # reader not installed alongside
        return None


def _split_long(text: str, heading: str | None) -> list[dict]:
    paras = [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]
    out, buf, n = [], [], 0
    for p in paras:
        words = len(p.split())
        if n + words > MAX_WORDS and buf:
            out.append({"heading": heading, "text": "\n\n".join(buf)})
            buf, n = [], 0
        buf.append(p)
        n += words
        if n >= TARGET_WORDS:
            out.append({"heading": heading, "text": "\n\n".join(buf)})
            buf, n = [], 0
    if buf:
        out.append({"heading": heading, "text": "\n\n".join(buf)})
    return out or [{"heading": heading, "text": text}]


def from_text(text: str, title: str = "Pasted text") -> tuple[str, str, list[dict]]:
    chunks = []
    # A markdown-ish heading starts a new section.
    parts = re.split(r"\n(?=#{1,3}\s)", text)
    for part in parts:
        head = None
        m = re.match(r"#{1,3}\s+(.+)", part)
        if m:
            head = m.group(1).strip()
            part = part[m.end():]
        if part.strip():
            chunks.extend(_split_long(part.strip(), head))
    return "text", title, chunks


def from_source(source: str, title: str | None = None) -> tuple[str, str, list[dict]]:
    """`source` is a URL or a path. Returns (kind, title, chunks)."""
    load = _reader_load()

    if load is not None:
        doc = load(source)
        chunks: list[dict] = []
        for sec in doc.sections:
            for part in _split_long(sec.text, sec.title):
                chunks.append({"heading": part["heading"], "text": part["text"],
                               "page": None})
        return doc.kind, title or doc.title, chunks

    # Fallback: only local text files without the reader installed.
    p = Path(source)
    if p.exists() and p.suffix.lower() in (".txt", ".md", ".markdown"):
        kind, name, chunks = from_text(p.read_text(encoding="utf-8", errors="replace"),
                                       title or p.stem)
        return kind, name, chunks
    raise RuntimeError(f"Cannot read {source!r} as a learning source.")
