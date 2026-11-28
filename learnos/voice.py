"""Reading lessons aloud.

The reader project already solved this: free neural voices, sentence-safe
chunking, and word-level timings so the text can follow the voice. We borrow
it by path rather than re-implementing, same as the parsers.

Audio is cached by a hash of the text and voice, so replaying a lesson — or
revisiting one tomorrow — costs nothing and is instant.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
from pathlib import Path

log = logging.getLogger("learnos.voice")

AUDIO_DIR = Path(os.environ.get("AUDIO_DIR") or
                 Path(__file__).resolve().parent.parent / "data" / "audio")
DEFAULT_VOICE = os.environ.get("TTS_VOICE", "en-IN-NeerjaNeural")

# Voices worth offering a learner; the full list is in the reader.
VOICES = [
    ("en-IN-NeerjaNeural", "Neerja — Indian English, warm"),
    ("en-IN-PrabhatNeural", "Prabhat — Indian English"),
    ("en-US-AriaNeural", "Aria — US English"),
    ("en-GB-SoniaNeural", "Sonia — British English"),
    ("hi-IN-SwaraNeural", "Swara — Hindi"),
    ("hi-IN-MadhurNeural", "Madhur — Hindi"),
]


def _tts():
    """The reader's speech module. Same project now, so a plain import."""
    try:
        from audioreader import tts
        return tts
    except ImportError:
        return None


def available() -> bool:
    return _tts() is not None


def key_for(text: str, voice: str, rate: str) -> str:
    h = hashlib.sha256(f"{voice}\x00{rate}\x00".encode())
    h.update(text.encode("utf-8", "replace"))
    return h.hexdigest()[:32]


def paths(key: str) -> tuple[Path, Path]:
    return AUDIO_DIR / f"{key}.mp3", AUDIO_DIR / f"{key}.json"


async def speak(text: str, voice: str = "", rate: str = "+0%") -> dict:
    """Narrate `text`, returning where the audio and word timings live.

    Returns {key, cached, words} — the caller turns the key into URLs.
    """
    tts = _tts()
    if tts is None:
        raise RuntimeError("The reader package is not importable.")

    text = (text or "").strip()
    if not text:
        raise ValueError("Nothing to read.")
    voice = voice or DEFAULT_VOICE
    key = key_for(text, voice, rate)
    mp3, cues = paths(key)

    if mp3.exists() and cues.exists():
        data = json.loads(cues.read_text(encoding="utf-8"))
        return {"key": key, "cached": True, "words": len(data.get("cues", []))}

    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    await tts.speak_async(text, mp3, voice=voice, rate=rate, cue_path=cues)
    data = json.loads(cues.read_text(encoding="utf-8"))
    log.info("narrated %d chars as %s (%d words)", len(text), voice,
             len(data.get("cues", [])))
    return {"key": key, "cached": False, "words": len(data.get("cues", []))}


def speak_sync(text: str, voice: str = "", rate: str = "+0%") -> dict:
    return asyncio.run(speak(text, voice, rate))
