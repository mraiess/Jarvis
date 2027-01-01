import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient
from jarvis import api, device_client, devices
from jarvis.core import create_task, tick
from jarvis.db import connect, migrate
from jarvis.device_protocol import Claim, Health, enrollment, fingerprint, sample
from jarvis.worker import maintenance


@pytest.fixture
def owner(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_DB", str(tmp_path / "test.sqlite"))
    monkeypatch.setattr(api, "_hash", api.hasher.hash("fixture"))
    with TestClient(api.app, base_url="http://testserver/api/v1/") as client:
        assert client.post("auth/login", json={"password": "fixture"}).is_success
        client.headers["X-Jarvis-Request"] = "1"
        yield client


def propose(owner):
    reply = owner.post("devices/pair", json={"label": "Test laptop"})
    assert reply.headers["cache-control"] == "no-store"
    invite = reply.json()
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes_raw().hex()
    code = invite["code"]
    claim = {
        "code": code,
        "public_key": public,
        "signature": private.sign(enrollment(code, public)).hex(),
    }
    return invite, private, claim


def heartbeat(key, private, offset=0):
    state = Health(
        device_id=key,
        sent_ms=int(time.time() * 1000) + offset,
        platform="Linux",
        cpu_count=2,
        load_one=0.75,
    )
    return {**state.model_dump(), "signature": private.sign(sample(state)).hex()}


def test_pair_confirm_replay_disconnect_reconnect_and_revoke(owner, monkeypatch):
    invite, private, claim = propose(owner)
    key = invite["id"]
    assert invite["code"] not in owner.get("devices").text
    with connect() as db:
        assert invite["code"] not in str(list(db.iterdump()))
    assert owner.post("device/claim", json={**claim, "signature": "0" * 128}).status_code == 403
    assert owner.post("device/claim", json=claim).json() == {"device_id": key}
    assert owner.post("device/claim", json=claim).status_code == 403
    assert owner.post("device/heartbeat", json=heartbeat(key, private)).status_code == 403
    confirm = f"devices/{key}/confirm"
    assert owner.post(confirm, json={"fingerprint": "a" * 64}).status_code == 409
    mark = fingerprint(claim["public_key"])
    data = owner.get("devices").json()[0]
    assert data["state"] == "review" and data["fingerprint"] == mark
    assert owner.post(confirm, json={"fingerprint": mark}).is_success
    assert owner.post(confirm, json={"fingerprint": mark}).status_code == 409
    state = heartbeat(key, private)
    assert owner.post("device/heartbeat", json={**state, "cpu_count": 8}).status_code == 403
    assert owner.post("device/heartbeat", json={**state, "action": "open"}).status_code == 422
    assert owner.post("device/heartbeat", json=heartbeat(key, private, -60000)).status_code == 409
    assert owner.post("device/heartbeat", json=heartbeat(key, private, 60000)).status_code == 409
    assert owner.post("device/heartbeat", json=heartbeat("0" * 32, private)).status_code == 403
    assert owner.post("device/heartbeat", json=state).is_success
    migrate()
    assert owner.post("device/heartbeat", json=state).status_code == 409
    data = owner.get("devices").json()[0]
    assert data["online"] and data["cpu_count"] == 2 and data["load_one"] == 0.75
    now = time.time()
    monkeypatch.setattr(time, "time", lambda: now + 40)
    offline = owner.get("devices").json()[0]
    assert not offline["online"] and offline["last_seen"] == data["last_seen"]
    assert offline["load_one"] is None and offline["cpu_count"] is None
    create_task("Offline check", now, "UTC")
    assert tick()
    assert owner.post("device/heartbeat", json=heartbeat(key, private)).is_success
    assert owner.delete("devices/" + key).is_success
    assert owner.post("device/heartbeat", json=heartbeat(key, private, 20)).status_code == 403
    assert owner.get("devices").json() == []
    events = owner.get("events").json()
    assert [e["type"] for e in events if e["type"].startswith("device.")] == [
        "device.invited",
        "device.claimed",
        "device.paired",
        "device.online",
        "device.online",
        "device.revoked",
    ]
    assert invite["code"] not in str(events) and claim["public_key"] not in str(events)


def test_owner_session_and_csrf_required(owner):
    invite, _, claim = propose(owner)
    owner.headers.pop("X-Jarvis-Request")
    assert owner.delete("devices/" + invite["id"]).status_code == 403
    owner.cookies.clear()
    assert owner.get("devices").status_code == 401
    assert owner.post("devices/pair", json={"label": "X"}).status_code == 401
    assert owner.post("device/claim", json=claim).is_success
    assert (
        owner.post(
            "devices/" + invite["id"] + "/confirm",
            json={"fingerprint": fingerprint(claim["public_key"])},
        ).status_code
        == 401
    )
    assert owner.delete("devices/" + invite["id"]).status_code == 401


def test_invites_expire_and_stop_revokes_unconfirmed(owner, monkeypatch):
    assert owner.post("devices/pair", json={"label": "password=secret"}).status_code == 422
    invite, _, claim = propose(owner)
    _, _, waiting = propose(owner)
    assert owner.post("device/claim", json=claim).is_success
    now = time.time()
    monkeypatch.setattr(time, "time", lambda: now + 301)
    assert owner.post("device/claim", json=waiting).status_code == 403
    assert (
        owner.post(
            "devices/" + invite["id"] + "/confirm",
            json={"fingerprint": fingerprint(claim["public_key"])},
        ).status_code
        == 409
    )
    assert owner.get("devices").json() == []
    maintenance(now + 301)
    with connect() as db:
        assert not db.execute("SELECT 1 FROM devices").fetchone()
    invite, _, claim = propose(owner)
    assert owner.post("stop").is_success
    assert owner.post("devices/pair", json={"label": "PC"}).status_code == 409
    assert owner.post("resume").is_success
    assert owner.post("device/claim", json=claim).status_code == 403


def test_simultaneous_claims(owner):
    _, _, data = propose(owner)

    def claim(_):
        from fastapi import HTTPException

        try:
            devices.claim(Claim(**data))
            return True
        except HTTPException as exc:
            assert exc.status_code == 403
            return False

    with ThreadPoolExecutor(5) as pool:
        assert sum(pool.map(claim, range(5))) == 1


def test_cli_identity_and_minimum_disclosure(owner, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    requests = []

    def send(port, route, data):
        requests.append(route)
        return owner.post(
            "device/" + route, content=data, headers={"Content-Type": "application/json"}
        ).json()

    monkeypatch.setattr(device_client, "request", send)
    invite, _, _ = propose(owner)
    mark = device_client.pair(18743, invite["code"])
    assert device_client.IDENTITY.stat().st_mode & 0o777 == 0o600
    with pytest.raises(FileExistsError):
        device_client.pair(18743, invite["code"])
    assert owner.post("devices/" + invite["id"] + "/confirm", json={"fingerprint": mark}).is_success
    device_client.report(18743)
    assert requests == ["claim", "heartbeat"]
    device_client.IDENTITY.chmod(0o644)
    with pytest.raises(ValueError):
        device_client.identity()
