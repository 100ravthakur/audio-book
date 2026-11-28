"""Tests that do not touch the network.

Run:  python -m pytest -q
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from audioreader import config as cfg              # noqa: E402
from audioreader.explain import cache_key, _extractive  # noqa: E402
from audioreader.extract import assert_public_url  # noqa: E402
from audioreader.model import Section, clean, strip_for_speech  # noqa: E402
from audioreader.tts import mp3_duration, resolve_voice, split_for_tts  # noqa: E402


# ------------------------------------------------------------------ cleanup

def test_soft_wraps_join_but_paragraphs_survive():
    assert clean("exam-\nple of a\nsoft wrap\n\nnext para") == \
        "example of a soft wrap\n\nnext para"


def test_navigation_cells_dropped_but_prose_in_a_cell_kept():
    nav = "| Part of a series of articles on the |\n|---|\n| Properties |"
    assert clean(nav) == ""
    prose = "| " + " ".join(["word"] * 40) + " |"
    assert "word word" in clean(prose)


def test_short_cell_with_a_full_stop_is_prose():
    assert "Revenue grew." in clean("| Revenue grew. |")


def test_page_numbers_and_dot_leaders_go():
    assert clean("12\nPage 3 of 90\n......\nReal sentence here.") == "Real sentence here."


# --------------------------------------------------------------- for speech

def test_symbols_and_abbreviations_are_spoken():
    out = strip_for_speech("It rose 7% to $500, e.g. last year.")
    assert "7 percent" in out and "500 dollars" in out and "for example" in out


def test_formula_debris_is_dropped():
    keep = "This sentence is perfectly ordinary prose and should survive."
    out = strip_for_speech(f"= monthly rate\n\n{keep}\n\nPMT(rate, nper, pv)")
    assert keep in out
    assert "monthly rate" not in out
    assert "PMT" not in out


def test_citation_markers_removed():
    assert "[1]" not in strip_for_speech("Interest[1] accrues over the whole term.")


# ---------------------------------------------------------------- chunking

def test_chunks_respect_the_limit_and_keep_every_sentence():
    text = " ".join(f"Sentence number {i} is reasonably long here." for i in range(300))
    chunks = split_for_tts(text)
    assert chunks and max(len(c) for c in chunks) <= 2200
    assert "Sentence number 299" in " ".join(chunks)


def test_a_single_run_on_sentence_is_still_split():
    chunks = split_for_tts("word " * 2000)
    assert all(len(c) <= 2200 for c in chunks)


def test_voice_shortcuts_resolve():
    assert resolve_voice("neerja") == "en-IN-NeerjaNeural"
    assert resolve_voice("en-US-AriaNeural") == "en-US-AriaNeural"


# ------------------------------------------------------------ mp3 duration

def _frame(ms_count: int) -> bytes:
    """MPEG2 Layer III, 24 kHz, 48 kbps: 576 samples, 144 bytes per frame."""
    # 0xF3: MPEG2, Layer III.  0x64: bitrate index 6 (48 kbps), rate index 1
    # (24 kHz), no padding -> 144-byte frames.
    header = bytes([0xFF, 0xF3, 0x64, 0xC0])
    return (header + b"\x00" * 140) * ms_count


def test_mp3_duration_counts_frames():
    frames = 100
    expected = frames * 576 / 24000
    assert abs(mp3_duration(_frame(frames)) - expected) < 1e-6


def test_mp3_duration_skips_id3():
    body = b"ID3\x04\x00\x00" + bytes([0, 0, 0, 10]) + b"\x00" * 10 + _frame(10)
    assert mp3_duration(body) > 0


# ------------------------------------------------------------------- safety

@pytest.mark.parametrize("url", [
    "http://localhost:8099/", "http://127.0.0.1/",
    "http://169.254.169.254/latest/meta-data/", "http://192.168.1.1/",
    "file:///etc/passwd", "ftp://example.com/x",
])
def test_private_and_odd_urls_refused(url):
    with pytest.raises(ValueError):
        assert_public_url(url)


def test_secrets_are_redacted():
    for secret in ("sk-ant-abc123def456ghi", "gsk_abcdefghijklmnop",
                   "AIzaSyABCDEFGHIJKLMNOP", "Bearer abcdefghijklmnop"):
        assert secret not in cfg.redact(f"failed with {secret} in it")


def test_dotenv_does_not_override_the_real_environment(tmp_path):
    os.environ["AR_TEST_KEY"] = "from-env"
    f = tmp_path / ".env"
    f.write_text("AR_TEST_KEY=from-file\nAR_TEST_NEW='hello'\n# comment\n",
                 encoding="utf-8")
    cfg.load_dotenv(f)
    assert os.environ["AR_TEST_KEY"] == "from-env"
    assert os.environ["AR_TEST_NEW"] == "hello"


# -------------------------------------------------------------------- cache

def test_cache_key_changes_with_model_and_target():
    a = cache_key("same text", "groq:llama", 320)
    assert a == cache_key("same text", "groq:llama", 320)
    assert a != cache_key("same text", "groq:llama", 400)
    assert a != cache_key("same text", "openai:gpt", 320)
    assert a != cache_key("other text", "groq:llama", 320)


# ------------------------------------------------------------- offline mode

def test_offline_outline_picks_sentences_without_repeating():
    body = ("Compound interest is the engine of long term wealth. " * 3 +
            "Fees quietly erode returns every single year. "
            "The market rewards patience over cleverness in the long run.")
    out = _extractive(Section("Chapter One", body), 40)
    assert out.startswith("Chapter One.")
    assert out.count("engine of long term wealth") == 1
