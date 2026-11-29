"""A deployed tutor must not be an open wallet.

With APP_TOKEN set, every API call needs it. Health stays open so the
platform can probe the service, and OPTIONS so CORS preflight works.
"""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
pytest.importorskip("fastapi.testclient")


def _client(monkeypatch, token: str, tmp_path):
    monkeypatch.setenv("APP_TOKEN", token)
    monkeypatch.setenv("LEARNOS_DB", str(tmp_path / "t.db"))
    monkeypatch.delenv("MONGODB_URI", raising=False)
    from fastapi.testclient import TestClient
    from learnos import api, store
    importlib.reload(store)
    importlib.reload(api)
    store.init()
    return TestClient(api.app)


def test_health_stays_open_so_the_platform_can_probe(monkeypatch, tmp_path):
    c = _client(monkeypatch, "s3cret", tmp_path)
    assert c.get("/api/health").status_code == 200


@pytest.mark.parametrize("headers", [{}, {"X-App-Token": "wrong"}])
def test_everything_else_is_refused_without_the_token(monkeypatch, tmp_path, headers):
    c = _client(monkeypatch, "s3cret", tmp_path)
    assert c.get("/api/sources", headers=headers).status_code == 401
    assert c.post("/api/learn/start", json={"source_id": "x"},
                  headers=headers).status_code == 401


def test_the_right_token_is_let_through(monkeypatch, tmp_path):
    c = _client(monkeypatch, "s3cret", tmp_path)
    assert c.get("/api/sources", headers={"X-App-Token": "s3cret"}).status_code == 200


def test_an_instance_with_no_token_set_stays_open(monkeypatch, tmp_path):
    c = _client(monkeypatch, "", tmp_path)
    assert c.get("/api/sources").status_code == 200
