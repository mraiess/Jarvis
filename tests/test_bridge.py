import time

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from jarvis import bridge
from jarvis.core import create_task, tick
from jarvis.db import connect


def test_pc_transfer_isolated(owner, monkeypatch, tmp_path):
    monkeypatch.setenv("JARVIS_BRIDGE_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("JARVIS_COORDINATOR", "https://fixture.invalid")
    key = create_task("Synthetic", time.time() + 50, "UTC")
    owner.post("cortex", json={"subject": "Private", "value": "Never share"}).raise_for_status()
    payload = {
        "destination": "fixture.invalid",
        "operation": "assign",
        "assignment": {
            "title": "Other",
            "due": owner.get("tasks").json()[0]["due"],
            "timezone": "UTC",
            "interval_seconds": None,
        },
    }
    path = "scheduler/" + key
    assert owner.post(path, json=payload).status_code == 409
    payload["assignment"]["title"] = "Synthetic"

    def unavailable(*args):
        raise ValueError()

    monkeypatch.setattr(bridge, "transport", unavailable)
    assert owner.post(path, json=payload).status_code == 503
    assert not tick(time.time() + 60)
    assert owner.delete("tasks/" + key).status_code == 409

    def transport(url, packet):
        with monkeypatch.context() as env:
            env.setenv("JARVIS_ROLE", "coordinator")
            env.setenv("JARVIS_DB", str(tmp_path / "server.sqlite"))
            with TestClient(bridge.coordinator) as server:
                assert server.get("/api/v1/cortex").status_code == 404
                assert server.post("/schedule", json={"payload": "invalid"}).status_code == 403
                assert b"Never share" not in bridge.box().decrypt(packet.payload.encode())
                res = server.post("/schedule", json=packet.model_dump())
                res.raise_for_status()
                with connect() as db:
                    assert db.execute("SELECT count(*) FROM tasks").fetchone()[0] == 1
                    assert not db.execute("SELECT * FROM memories").fetchone()
                tick(time.time() + 60)
                return res.json()["payload"]

    monkeypatch.setattr(bridge, "transport", transport)
    for _ in range(2):
        owner.post(path, json=payload).raise_for_status()
    assert not tick(time.time() + 65)
    remote = owner.get("tasks").json()[0]
    assert "completed" in remote["remote_state"] and remote["synced"]
    assert remote["status"] == "delegated"
