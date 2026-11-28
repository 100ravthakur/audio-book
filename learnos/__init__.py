"""LearnOS — a tutor that teaches and remembers.

The .env file is read here, before any other module reads os.environ, so
dropping a key into server/.env is all that is needed to switch the tutor
from the offline fallback to a real model.
"""
from __future__ import annotations

import os
from pathlib import Path

__version__ = "0.1.0"

ROOT = Path(__file__).resolve().parent.parent


def load_dotenv(path: Path | None = None) -> int:
    """KEY=value lines into the environment, without overwriting it.

    No interpolation, no library. Anything already set in the real
    environment wins, so a container's own config beats a stale file.
    """
    path = path or (ROOT / ".env")
    if not path.exists():
        return 0
    loaded = 0
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip().removeprefix("export ").strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value
            loaded += 1
    return loaded


load_dotenv()
