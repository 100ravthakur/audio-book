"""Check a MongoDB connection and say plainly what is wrong.

    python -m learnos.check
    python -m learnos.check "mongodb+srv://user:pass@cluster0.xxxxx.mongodb.net/"

Atlas failures are famously unhelpful — a wrong password and an IP that is
not allow-listed both surface as a timeout or a wall of SSL text. This does a
real round trip (write, read, delete) and translates whatever comes back.
"""
from __future__ import annotations

import os
import re
import sys
import time

def mask(uri: str) -> str:
    """Never print the password back out."""
    # plain ASCII: Windows consoles mangle fancier quote marks
    return re.sub(r"://([^:/@]+):([^@]+)@", r"://\1:***@", uri)


def explain(exc: Exception, uri: str) -> list[str]:
    """Turn a driver exception into something actionable."""
    text = str(exc)
    low = text.lower()
    out: list[str] = []

    if "bad auth" in low or "authentication failed" in low or "auth error" in low:
        out += [
            "The username or password is wrong.",
            "",
            "  Atlas > Database Access > your user > Edit > Edit Password >",
            "  Autogenerate Secure Password > Copy > Update User.",
            "",
            "  If the password contains @ : / ? # [ ] or %, it must be",
            "  percent-encoded in the URI — @ becomes %40, for example.",
        ]
    elif "timed out" in low or "serverselectiontimeout" in low or "no replica set" in low:
        out += [
            "Reached nothing within the timeout. Almost always one of:",
            "",
            "  1. Your IP is not allow-listed.",
            "     Atlas > Network Access > Add IP Address.",
            "     For Render, add 0.0.0.0/0 — it has no fixed IP.",
            "  2. The cluster is paused. Atlas pauses idle free clusters;",
            "     open it and press Resume.",
            "  3. The host in the URI is mistyped.",
        ]
    elif "nodename nor servname" in low or "name or service not known" in low \
            or "getaddrinfo" in low or "dns" in low:
        out += ["That hostname does not resolve. Check the cluster address,",
                "and that the URI starts with mongodb+srv:// for Atlas."]
    elif "invalid uri" in low or "scheme" in low:
        out += ["The URI is malformed. An Atlas string looks like:",
                "  mongodb+srv://user:password@cluster0.xxxxx.mongodb.net/"]
    else:
        out += [f"Unrecognised failure: {text[:300]}"]

    if "<db_password>" in uri or "<password>" in uri:
        out = ["The URI still has the placeholder <db_password> in it.",
               "Replace it with the real password."] + [""] + out
    return out


def check(uri: str = "", db_name: str = "") -> int:
    uri = uri or os.environ.get("MONGODB_URI", "")
    db_name = db_name or os.environ.get("MONGODB_DB", "learnos")
    if not uri:
        print("No MONGODB_URI. Put it in .env or pass it as an argument.")
        print("Without one the tutor uses SQLite, which a hosted free tier wipes.")
        return 2

    print(f"Connecting to {mask(uri)}")
    try:
        from pymongo import MongoClient
    except ImportError:
        print("pymongo is not installed:  python -m pip install pymongo")
        return 2

    started = time.time()
    try:
        client = MongoClient(uri, serverSelectionTimeoutMS=8000)
        client.admin.command("ping")
        db = client[db_name]
        probe = db["_connection_check"]
        probe.insert_one({"_id": "probe", "at": time.time()})
        assert probe.find_one({"_id": "probe"}) is not None
        probe.delete_one({"_id": "probe"})
    except Exception as exc:
        print(f"\nFAILED after {time.time() - started:.1f}s\n")
        for line in explain(exc, uri):
            print(line)
        return 1

    print(f"OK in {time.time() - started:.1f}s — wrote, read and deleted a document.")
    print(f"Database: {db_name}")
    print("Learning memory will survive restarts and deploys.")
    return 0


if __name__ == "__main__":
    raise SystemExit(check(sys.argv[1] if len(sys.argv) > 1 else ""))
