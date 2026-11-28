"""Settings in one place, read from the environment and an optional .env.

Nothing here imports the rest of the package, so it is safe to use anywhere.
Secrets live only in memory; `redact` keeps them out of logs.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


# --------------------------------------------------------------- .env loading

def load_dotenv(path: Path | None = None) -> int:
    """Read KEY=value lines into the environment without overwriting it.

    A real .env file, not a library: no interpolation, no export keyword,
    quotes stripped, # comments ignored. Anything already set wins, so a
    container's real environment always beats a file left in the image.
    """
    path = path or (ROOT / ".env")
    if not path.exists():
        return 0
    n = 0
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip().removeprefix("export ").strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value
            n += 1
    return n


load_dotenv()


# ------------------------------------------------------------------- helpers

def env_str(name: str, default: str = "") -> str:
    return (os.environ.get(name) or default).strip()


def env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


def env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


_SECRET_RE = re.compile(
    r"(sk-ant-[A-Za-z0-9_\-]+|sk-[A-Za-z0-9_\-]{12,}|gsk_[A-Za-z0-9_\-]+"
    r"|AIza[A-Za-z0-9_\-]{10,}|Bearer\s+[A-Za-z0-9._\-]{12,})"
)


def redact(text: str) -> str:
    """Blank out anything that looks like a credential before it is logged."""
    return _SECRET_RE.sub("«redacted»", str(text))


# ------------------------------------------------------------------ settings

# Where generated audio lives. Hosted filesystems are often read-only
# outside the temp directory.
WORK_DIR = env_str("WORK_DIR") or str(ROOT / "out" / "_web")
CACHE_DIR = env_str("CACHE_DIR") or str(ROOT / "out" / "_cache")

ALLOWED_ORIGINS = [o.strip() for o in env_str("ALLOWED_ORIGINS", "*").split(",") if o.strip()]
APP_TOKEN = env_str("APP_TOKEN")
MAX_UPLOAD_MB = env_int("MAX_UPLOAD_MB", 120)
MAX_SECTIONS = env_int("MAX_SECTIONS", 0)          # 0 = no cap
JOB_TTL_MIN = env_int("JOB_TTL_MIN", 60)
LOG_LEVEL = env_str("LOG_LEVEL", "INFO").upper()

# Explanation providers, tried in order until one answers. Free tiers run out,
# so a chain beats a single provider; the offline outline is always last.
EXPLAIN_CHAIN = [p.strip() for p in
                 env_str("EXPLAIN_CHAIN", "anthropic,openai,local").split(",") if p.strip()]
EXPLAIN_CACHE = env_bool("EXPLAIN_CACHE", True)
EXPLAIN_TIMEOUT = env_int("EXPLAIN_TIMEOUT", 120)
EXPLAIN_RETRIES = env_int("EXPLAIN_RETRIES", 4)
EXPLAIN_GAP_MS = env_int("EXPLAIN_GAP_MS", 0)      # pacing between calls

ANTHROPIC_KEY = env_str("ANTHROPIC_API_KEY")
ANTHROPIC_MODEL = env_str("ANTHROPIC_MODEL", "claude-opus-5-5")

OPENAI_KEY = env_str("OPENAI_API_KEY")
OPENAI_BASE = env_str("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
OPENAI_MODEL = env_str("OPENAI_MODEL", "gpt-4o-mini")


def summary() -> dict:
    """Safe to log and to return from /api/health - no secrets."""
    return {
        "work_dir": WORK_DIR,
        "cache": EXPLAIN_CACHE,
        "chain": EXPLAIN_CHAIN,
        "max_upload_mb": MAX_UPLOAD_MB,
        "max_sections": MAX_SECTIONS or None,
        "job_ttl_min": JOB_TTL_MIN,
        "origins": ALLOWED_ORIGINS,
        "auth": bool(APP_TOKEN),
        "anthropic": bool(ANTHROPIC_KEY),
        "openai": bool(OPENAI_KEY),
        "anthropic_model": ANTHROPIC_MODEL,
        "openai_model": OPENAI_MODEL,
        "openai_base": OPENAI_BASE,
    }
