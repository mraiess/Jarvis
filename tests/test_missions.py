from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from jarvis import missions as jobs
from jarvis.db import connect, migrate


@pytest.fixture
def draft(owner):
    ids = [
        owner.post(
            "cortex",
            json={"subject": "Chapter " + str(i), "value": f"Part {i}. Budget option {i}."},
        ).json()["id"]
        for i in range(3)
    ]
    return {"goal": "Review budget options", "kind": "brief", "sources": ids}


def command(owner, m, action):
    response = owner.post("missions/" + m["id"], json={"action": action, "version": m["version"]})
    response.raise_for_status()
    return response.json()


def read(owner, m):
    return owner.get("missions/" + m["id"]).json()


def finish(owner, m):
    last = read(owner, m)["percent"]
    for _ in range(10):
        token = jobs.claim()
        if not token:
            break
        jobs.run(token)
        status = read(owner, m)
        assert last <= status["percent"] <= 100
        assert (status["percent"] == 100) == (status["state"] == "complete")
        last = status["percent"]
    return read(owner, m)


@pytest.mark.parametrize("kind", ["brief", "compare", "timeline"])
def test_parallel(owner, draft, kind, monkeypatch):
    m = owner.post("missions", json={**draft, "kind": kind}).json()
    assert jobs.progress([])["percent"] is None and not jobs.claim()
    assert m["percent"] == 0 and m["total"] == 6 and m["steps"][-2]["deps"] == [1, 2, 3]
    command(owner, m, "approve")
    a, b = jobs.claim(), jobs.claim()
    assert a and b and not jobs.claim() and read(owner, m)["percent"] == 0
    barrier = Barrier(2, timeout=4)
    original = jobs.perform

    def parallel(*args):
        barrier.wait()
        return original(*args)

    monkeypatch.setattr(jobs, "perform", parallel)
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(jobs.run, [a, b]))
    monkeypatch.setattr(jobs, "perform", original)
    assert read(owner, m)["percent"] == 33
    migrate()
    result = finish(owner, m)
    assert result["percent"] == 100 and result["ended"]
    assert len(result["result"]["evidence"]) == 3
    assert all(s["ended"] >= s["started"] for s in result["steps"])
    assert all("Budget" in e["text"] for e in result["result"]["evidence"])
    with connect() as db:
        assert db.execute("SELECT typeof(goal) FROM missions").fetchone()[0] == "blob"
        assert (
            db.execute(
                "SELECT count(*) FROM atlas_activity WHERE src=?", (draft["sources"][0],)
            ).fetchone()[0]
            >= 3
        )
        db.execute("DELETE FROM memories WHERE id=?", (draft["sources"][0],))
    assert read(owner, m)["stale"] and not read(owner, m)["result"]


def test_pause_cancel(owner, draft):
    m = owner.post("missions", json=draft).json()
    command(owner, m, "approve")
    old = jobs.claim()
    command(owner, m, "pause")
    jobs.run(old)
    assert read(owner, m)["done"] == 0 and not jobs.claim()
    command(owner, m, "resume")
    jobs.run(jobs.claim())
    old = jobs.claim()
    command(owner, m, "cancel")
    jobs.run(old)
    assert read(owner, m)["done"] == 1 and not jobs.claim()
    assert read(owner, m)["state"] == "cancelled"


def test_stop(owner, draft):
    m = owner.post("missions", json=draft).json()
    command(owner, m, "approve")
    token = jobs.claim()
    owner.post("stop").raise_for_status()
    jobs.run(token)
    assert read(owner, m)["state"] == "paused" and not jobs.claim()


def test_replan(owner, draft):
    m = owner.post("missions", json=draft).json()
    command(owner, m, "approve")
    jobs.run(jobs.claim())
    owner.patch("cortex/" + draft["sources"][1], json={"archived": True}).raise_for_status()
    jobs.run(jobs.claim())
    assert read(owner, m)["state"] == "blocked" and read(owner, m)["done"] == 1
    new = owner.post(
        "missions",
        json={**draft, "replace": m["id"], "version": 1, "sources": draft["sources"][:1]},
    ).json()
    assert new["previous"] == [{"version": 1, "done": 1, "total": 6}]
    assert new["version"] == 2 and new["done"] == 0 and new["total"] == 4
    assert any(log["action"] == "superseded" for log in new["log"])
    assert (
        owner.post("missions/" + m["id"], json={"action": "approve", "version": 1}).status_code
        == 409
    )
    command(owner, new, "approve")
    assert finish(owner, new)["percent"] == 100


def test_recovery(owner, draft, monkeypatch):
    m = owner.post("missions", json={**draft, "sources": draft["sources"][:1]}).json()
    command(owner, m, "approve")
    lost = jobs.claim()
    migrate()
    with connect() as db:
        db.execute("UPDATE steps SET lease=0")
    assert not jobs.claim()
    jobs.run(lost)
    assert read(owner, m)["steps"][0]["state"] == "retry"

    def offline(*args):
        raise OSError()

    monkeypatch.setattr(jobs, "perform", offline)
    for _ in range(2):
        with connect() as db:
            db.execute("UPDATE steps SET retry=0")
        jobs.run(jobs.claim())
    status = read(owner, m)
    assert (
        status["steps"][0]["attempts"] == 3
        and status["state"] == "blocked"
        and status["percent"] == 0
    )


def test_policy(owner, draft, monkeypatch):
    assert owner.post("missions", json={**draft, "kind": "shell"}).status_code == 422
    assert owner.post("missions", json={**draft, "sources": []}).status_code == 422
    m = owner.post("missions", json=draft).json()
    command(owner, m, "approve")
    monkeypatch.setattr(jobs, "perform", lambda *args: {"text": "unsupported"})
    jobs.run(jobs.claim())
    assert read(owner, m)["state"] == "blocked" and read(owner, m)["done"] == 0
    owner.post("auth/logout")
    assert (
        owner.get("missions").status_code == 401
        and owner.post("missions", json=draft).status_code == 401
    )


def test_scoped_preview(owner, draft):
    m = owner.post("missions", json={**draft, "sources": draft["sources"][:2]}).json()
    body = {"text": m["goal"], "mission": m["id"], "version": 1, "records": draft["sources"][:1]}
    assert owner.post("cloud/preview", json=body).status_code == 409
    command(owner, m, "approve")
    finish(owner, m)
    preview = owner.post("cloud/preview", json=body).json()
    assert "Chapter 0" in preview["prompt"] and "Chapter 1" not in preview["prompt"]
    assert not preview["nonce"]
    for extra in [{"version": 2}, {"records": draft["sources"]}, {"attachments": ["other"]}]:
        assert owner.post("cloud/preview", json={**body, **extra}).status_code == 409
