import time

import pytest
from fastapi.testclient import TestClient
from jarvis import api
from jarvis.core import create_task, tick
from jarvis.db import connect, migrate


@pytest.fixture
def owner(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_DB", str(tmp_path / "demo.sqlite"))
    monkeypatch.setattr(api, "_hash", api.hasher.hash("synthetic"))
    with TestClient(api.app, base_url="http://testserver/api/v1/") as client:
        assert client.get("inbox").status_code == 401
        client.headers["X-Jarvis-Request"] = "1"
        assert client.post("auth/login", json={"password": "synthetic"}).is_success
        yield client


def test_capture_lock(owner):
    for text in [
        "Fekkerni demain à 9h demo",
        "Remind me tomorrow at 09:00 to demo",
        "فكرني غدا مع 9:00 demo",
    ]:
        preview = owner.post("capture/preview", json={"content": text, "timezone": "UTC"}).json()
        assert preview["title"] == "demo"
    assert (
        owner.post(
            "capture/preview", json={"content": "tomorrow at 9", "timezone": "UTC"}
        ).status_code
        == 422
    )
    preview["request_id"] = "a" * 20
    assert owner.post("capture", json=preview).json() == owner.post("capture", json=preview).json()
    assert len(owner.get("tasks").json()) == 1
    assert owner.post("lock").is_success
    assert owner.get("memory").status_code == 423
    assert owner.post("stop").is_success
    assert owner.post("auth/login", json={"password": "synthetic"}).is_success
    assert owner.get("memory").is_success


def test_inbox(owner):
    now = time.time()
    key = create_task("Read", now - 800, "UTC", 60)
    assert tick(now)
    alert = owner.get("inbox").json()[0]
    path = "inbox/" + alert["occurrence"]
    assert owner.post(path, json={"action": "announce", "revision": 0}).is_success
    assert owner.post(path, json={"action": "announce", "revision": 0}).status_code == 409
    assert owner.post(path, json={"action": "snooze", "revision": 0}).is_success
    migrate()
    assert owner.get("inbox").json() == []
    with connect() as db:
        db.execute("UPDATE alerts SET available=1")
    assert owner.post(path, json={"action": "done", "revision": 0}).status_code == 409
    assert owner.post(path, json={"action": "done", "revision": 1}).is_success
    assert owner.get("inbox").json() == []
    assert owner.get("tasks").json()[0]["due"] == pytest.approx(now + 40, abs=0.01, rel=0)
    assert owner.get("trace/" + key).json()["runs"][0]["status"] == "pending"
