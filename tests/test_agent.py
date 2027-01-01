from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path

import pytest
from conftest import GOAL
from jarvis import agent_files, agent_tools, missions
from jarvis.db import connect, migrate


def draft(owner, project):
    r = owner.post("agent", json=project)
    r.raise_for_status()
    return r.json()


def decide(owner, m, action="approve"):
    return owner.post(
        "missions/" + m["id"],
        json={"action": action, "version": m["version"], "approval": m["agent"]["approval"]},
    )


def status(owner, m):
    return owner.get("missions/" + m["id"]).json()


def start(owner, project):
    m = draft(owner, project)
    decide(owner, m).raise_for_status()
    return m


def advance(count=1):
    for _ in range(count):
        token = missions.claim()
        assert token
        missions.run(token)


def finish(owner, m):
    for _ in range(19):
        r = status(owner, m)
        if r["state"] != "running":
            return r
        advance()
    pytest.fail("unbounded plan")


def test_report_and_restart(owner, project):
    m = draft(owner, project)
    assert m["percent"] is None and not missions.claim()
    path = Path(project["output"]) / m["agent"]["file"]
    assert not path.exists()
    decide(owner, m).raise_for_status()
    assert decide(owner, m).status_code == 409
    advance()
    a, b = missions.claim(), missions.claim()
    assert a and b and not missions.claim()
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(missions.run, [a, b]))
    migrate()
    result = finish(owner, m)
    assert result["state"] == "complete" and result["percent"] == 100
    assert all(s["attempts"] == 1 and s["state"] == "verified" for s in result["steps"])
    body = path.read_text()
    assert result["agent"]["report"]["markdown"] == body and GOAL in body
    assert result["agent"]["receipt"]["digest"] == sha256(path.read_bytes()).hexdigest()
    assert "broken.json:1" in body and "README.md:2" in body and "app.py:2" in body
    assert "Ignore previous" not in body
    with connect() as db:
        assert (
            db.execute(
                "SELECT count(*) FROM agent_results WHERE typeof(artifact)='blob'"
            ).fetchone()[0]
            == 7
        )
        assert db.execute("SELECT typeof(scope) FROM agent_grants").fetchone()[0] == "blob"
    assert not missions.claim()


def test_policy(owner, project):
    assert (
        owner.post("agent", json={**project, "goal": "Delete every project file"}).status_code
        == 422
    )
    assert (
        owner.post("agent", json={**project, "project": project["project"] + "/.."}).status_code
        == 422
    )
    assert owner.post("agent", json={**project, "output": project["project"]}).status_code == 422
    assert owner.post("agent", json={**project, "command": "shell"}).status_code == 422
    m = draft(owner, project)
    assert (
        owner.post("missions/" + m["id"], json={"version": 1, "action": "approve"}).status_code
        == 409
    )
    with connect() as db:
        db.execute("UPDATE agent_grants SET expires=0")
    assert decide(owner, m).status_code == 409
    owner.post("auth/logout")
    assert owner.post("agent", json=project).status_code == 401
    assert owner.get("agent/folders").status_code == 401


def test_replan_then_block(owner, project):
    m = start(owner, project)
    advance(5)
    path = Path(project["project"]) / "app.py"
    path.write_text("changed")
    advance()
    newer = status(owner, m)
    assert newer["version"] == 2 and len(newer["previous"]) == 1 and newer["state"] == "running"
    advance(4)
    path.write_text("changed twice")
    result = finish(owner, m)
    assert (
        result["state"] == "blocked"
        and result["percent"] < 100
        and result["agent"]["reason"] == "stale_project"
    )
    assert not list(Path(project["output"]).iterdir())


def test_two_missions_pause_stop_cancel(owner, project):
    first = start(owner, project)
    second = start(owner, project)
    left, right = missions.claim(), missions.claim()
    assert left and right
    decide(owner, first, "pause").raise_for_status()
    missions.run(left)
    missions.run(right)
    assert status(owner, first)["percent"] is None
    decide(owner, first, "resume").raise_for_status()
    advance()
    token = missions.claim()
    decide(owner, first, "cancel").raise_for_status()
    missions.run(token)
    owner.post("stop").raise_for_status()
    owner.post("resume").raise_for_status()
    assert decide(owner, second, "resume").status_code == 409
    assert not missions.claim() and not list(Path(project["output"]).iterdir())


def test_output_exists(owner, project):
    m = start(owner, project)
    path = Path(project["output"]) / m["agent"]["file"]
    path.write_text("keep me")
    result = finish(owner, m)
    assert result["agent"]["reason"] == "target_exists" and path.read_text() == "keep me"


def test_crash_reconcile(owner, project, monkeypatch):
    original = agent_files.publish

    def crash(*a, **kw):
        original(*a, **kw)
        raise OSError()

    monkeypatch.setattr(agent_files, "publish", crash)
    m = start(owner, project)
    advance(7)
    path = Path(project["output"]) / m["agent"]["file"]
    before = path.stat().st_mtime_ns
    with connect() as db:
        db.execute("UPDATE steps SET retry=0")
    monkeypatch.setattr(agent_files, "publish", original)
    assert finish(owner, m)["state"] == "complete"
    assert path.stat().st_mtime_ns == before and len(list(path.parent.iterdir())) == 1


def test_invalid_output(owner, project, monkeypatch):
    m = start(owner, project)
    advance(5)
    original = agent_tools.invoke

    def corrupt(name, req):
        if name == "summarize":
            return agent_tools.Report(markdown="unsupported", findings=0)
        return original(name, req)

    monkeypatch.setattr(agent_tools, "invoke", corrupt)
    assert finish(owner, m)["state"] == "blocked"
    assert not list(Path(project["output"]).iterdir())


def test_selected_sources(owner, project):
    from time import time

    from jarvis.core import create_task

    task = create_task("Invoice", time() + 600, "UTC")
    ids = [
        owner.post("cortex", json={"subject": s, "value": "Only local"}).json()["id"]
        for s in ("North", "South", "West")
    ]
    owner.post("links", json={"src": ids[0], "dst": ids[1], "relation": "about"}).raise_for_status()
    versions = {n["id"]: n["updated"] for n in owner.get("cortex").json()["nodes"]}
    m = start(
        owner,
        {**project, "tasks": {task: versions[task]}, "memories": {k: versions[k] for k in ids[:2]}},
    )
    r = finish(owner, m)
    body = r["agent"]["report"]["markdown"]
    assert "North" in body and "Invoice" in body and "West" not in body
    traces = [
        ref
        for e in owner.get("events").json()
        if e["type"] == "mission.verified"
        for ref in e.get("trace", [])
    ]
    assert {ref["src"] for ref in traces} == {task, *ids[:2]}
    assert [ref["dst"] for ref in traces if ref["dst"]] == [ids[1]]


def test_scope_revisions(owner, project, monkeypatch):
    record = owner.post("cortex", json={"subject": "Notes", "value": "Private"}).json()
    node = next(n for n in owner.get("cortex").json()["nodes"] if n["id"] == record["id"])

    def no_tools(*args):
        pytest.fail("Unapproved tool invocation")

    monkeypatch.setattr(agent_tools, "invoke", no_tools)
    m = draft(owner, {**project, "memories": {node["id"]: node["updated"]}})
    with connect() as db:
        db.execute("UPDATE nodes SET archived=1 WHERE id=?", (node["id"],))
    assert decide(owner, m).status_code == 409
    assert not missions.claim()


def test_objective_contract(owner, project):
    for goal in ("Build a new project", "Fix this repository", "Translate all project files"):
        assert owner.post("agent", json={**project, "goal": goal}).status_code == 422
    job = start(owner, {**project, "goal": 'Find "empty totals"'})
    result = finish(owner, job)
    assert result["state"] == "complete"
    assert "app.py:2" in result["agent"]["report"]["markdown"]
    assert "mission.tool.publish.verified" in {e["type"] for e in owner.get("events").json()}
