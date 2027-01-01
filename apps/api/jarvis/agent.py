"""Durable project missions within the existing claim, audit, pause and lease engine."""

import json
import secrets
import sqlite3
import time
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import Field

from jarvis import agent_files as fs
from jarvis import agent_planner as planner
from jarvis import agent_provider, reference
from jarvis import agent_tools as tools
from jarvis import agent_verifier as verifier
from jarvis import missions as jobs
from jarvis.agent_files import Blocked, Contract
from jarvis.core import uid
from jarvis.db import connect, event, is_paused
from jarvis.events import trace
from jarvis.privacy import check_private

router = APIRouter(prefix="/agent")
REVIEW = 300
LIFETIME = 900


class Objective(Contract):
    provider: Literal["local", "gemini"] = "local"
    goal: str = Field(min_length=1, max_length=240)
    project: str = Field(default="", max_length=1024)
    source: str = Field(default="", max_length=60)
    output: str = Field(max_length=1024)
    memories: dict[str, float] = Field(default_factory=dict, max_length=6)
    tasks: dict[str, float] = Field(default_factory=dict, max_length=12)


@router.get("/folders")
def folders():
    return {kind: fs.configured(kind) for kind in ("projects", "outputs")}


@router.get("/capabilities")
def capabilities():
    return {
        "tools": {
            name: {
                "scope": t.permission,
                "criterion": t.criterion,
                "timeout": t.timeout,
                "version": t.version,
            }
            for name, t in tools.TOOLS.items()
        },
        "sources": reference.choices(),
        "languages": ["English", "Français", "Darija"],
        "max_reads": 5,
    }


def get(db, key):
    row = db.execute("SELECT * FROM agent_grants WHERE mission=?", (key,)).fetchone()
    if not row:
        raise Blocked("missing_grant")
    return row, tools.Scope.model_validate_json(row["scope"])


def add(db, m, num, name, weight, deps, criterion=None):
    db.execute(
        """INSERT INTO steps(mission,version,num,tool,weight,deps,criteria,state)
        VALUES(?,?,?,?,?,?,?,'queued')""",
        (
            m["id"],
            m["version"],
            num,
            name,
            weight,
            json.dumps(deps),
            criterion or tools.TOOLS[name].criterion,
        ),
    )


def expand(db, m, blueprint):
    order = {}
    for i, step in enumerate(blueprint.steps, 2):
        deps = [order[k] for k in step.after] or [1]
        add(db, m, i, step.tool, step.effort, deps)
        order[step.tool] = i
    i = len(order) + 2
    add(
        db,
        m,
        i,
        "summarize",
        2,
        list(order.values()),
        None if "inspect" in order else "Highlight and cite only selected evidence.",
    )
    add(db, m, i + 1, "validate", 2, [i], "Recheck the goal, sources, order and citations.")
    add(db, m, i + 2, "publish", 1, [i + 1])


def check_records(db, scope):
    # Drafts and approvals check metadata only. The authorized tool reads the text.
    for task, selected in ((False, scope.memories), (True, scope.tasks)):
        for key, updated in selected.items():
            valid = db.execute(
                """SELECT 1 FROM nodes n LEFT JOIN memories m ON m.id=n.id
                WHERE n.id=? AND n.updated=? AND n.archived=0 AND (n.kind='task')=?
                AND (m.expires IS NULL OR m.expires>?)""",
                (key, updated, task, time.time()),
            ).fetchone()
            if not valid:
                raise Blocked("selected_record_changed")


@router.post("")
def draft(body: Objective):
    check_private(body.goal)
    key = uid()
    try:
        src = fs.grant("projects", body.project) if body.project else None
        ref = reference.choices().get(body.source) if body.source else None
        if body.source and (not ref or src):
            raise Blocked("invalid_scope")
        dst = fs.grant("outputs", body.output)
        if src and (
            Path(src.path).is_relative_to(dst.path) or Path(dst.path).is_relative_to(src.path)
        ):
            raise Blocked("separate_folders_required")
        scope = tools.Scope(
            project=src,
            source=ref,
            output=dst,
            goal=body.goal,
            tasks=body.tasks,
            memories=body.memories,
        )
        planner.required(scope)
        with connect() as db:
            check_records(db, scope)
    except Blocked as exc:
        raise HTTPException(422, str(exc)) from None
    except OSError:
        raise HTTPException(422, "Folder unavailable.") from None
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        if is_paused(db):
            raise HTTPException(409, "Jobs stopped.")
        if body.provider == "gemini":
            try:
                scope = agent_provider.bind(db, scope)
            except Blocked as exc:
                raise HTTPException(409, str(exc)) from None
        now = time.time()
        db.execute(
            "INSERT INTO missions VALUES(?,seal(?),'agent',1,'review',?,NULL,NULL)",
            (key, body.goal, now),
        )
        db.execute(
            "INSERT INTO agent_grants(mission,scope,approval,expires) VALUES(?,seal(?),?,?)",
            (key, scope.model_dump_json(), secrets.token_hex(24), now + REVIEW),
        )
        m = jobs.mission(db, key)
        add(db, m, 1, "plan", 1, [], "Build a versioned plan within the approved permissions.")
        jobs.audit(db, m, None, "planned")
        return jobs.overview(db, m)


def artifact(db, m, name):
    row = db.execute(
        "SELECT artifact FROM agent_results WHERE mission=? AND version=? AND tool=?",
        (m["id"], m["version"], name),
    ).fetchone()
    if not row:
        raise Blocked("missing_checkpoint")
    return json.loads(row[0])


def presentation(db, m, steps):
    row, scope = get(db, m["id"])
    done = m["state"] == "complete"
    details = {
        "project": scope.project.path if scope.project else "",
        "source": scope.source,
        "output": scope.output.path,
        "file": fs.report_name(m["id"]),
        "revisions": {**scope.memories, **scope.tasks},
        "memories": list(scope.memories),
        "tasks": list(scope.tasks),
        "model": scope.model,
        "dispatched": row["dispatched"],
        "prompt": agent_provider.request(scope)[0] if scope.model else None,
        "expires": row["expires"],
        "approval": row["approval"] if m["state"] == "review" else None,
        "reason": row["reason"],
        "tools": planner.required(scope),
        "delivered": row["delivered"],
    }
    if done:
        details["receipt"] = artifact(db, m, "publish")
        details["report"] = artifact(db, m, "summarize")
    if len(steps) == 1:
        return {"agent": details, "percent": None, "total": 0}
    return {"agent": details}


def permit(db, m, body):
    row, scope = get(db, m["id"])
    now = time.time()
    if row["expires"] <= now:
        raise HTTPException(409, "Approval expired. Review a new mission.")
    if m["goal"] != scope.goal:
        raise HTTPException(409, "Objective changed.")
    try:
        check_records(db, scope)
    except Blocked:
        raise HTTPException(409, "Selected evidence changed. Review a new mission.") from None
    if scope.model and not row["dispatched"]:
        try:
            agent_provider.credentials(db, scope)
        except Blocked as exc:
            raise HTTPException(409, str(exc)) from None
    if body.action == "approve":
        if (
            not row["approval"]
            or not body.approval
            or not secrets.compare_digest(body.approval, row["approval"])
        ):
            raise HTTPException(409, "Review the exact mission scope first.")
        db.execute(
            "UPDATE agent_grants SET approval=NULL,approved=?,expires=? WHERE mission=?",
            (now, now + LIFETIME, m["id"]),
        )
    elif not row["approved"]:
        raise HTTPException(409, "Approval required.")


def active(db, token):
    step = db.execute(
        "SELECT * FROM steps WHERE token=? AND state='running' AND lease>?", (token, time.time())
    ).fetchone()
    if not step or is_paused(db):
        return None
    m = jobs.mission(db, step["mission"])
    if m["state"] != "running" or m["version"] != step["version"]:
        return None
    return step, m


def authorized(db, m):
    grant, scope = get(db, m["id"])
    if not grant["approved"] or grant["expires"] <= time.time() or m["goal"] != scope.goal:
        raise Blocked("approval_expired")
    if scope.source:
        reference.require(scope.source)
    if scope.model:
        agent_provider.credentials(db, scope)
    check_records(db, scope)
    return grant, scope


def checkpoint(db, m, step, result):
    payload = result.model_dump() if isinstance(result, Contract) else result
    db.execute(
        "INSERT INTO agent_results VALUES(?,?,?,seal(?))",
        (m["id"], m["version"], step["tool"], json.dumps(payload)),
    )
    db.execute(
        "UPDATE steps SET state='verified',proof=seal(?),ended=?,token=NULL,lease=NULL WHERE token=?",
        (jobs.proof(payload), time.time(), step["token"]),
    )
    db.execute("UPDATE agent_grants SET reason=NULL WHERE mission=?", (m["id"],))
    event(db, "mission.tool." + step["tool"] + ".verified", m["id"])
    if isinstance(result, tools.Evidence):
        db.execute(
            "INSERT INTO mission_log VALUES(?,?,?,?,?)",
            (m["id"], m["version"], step["num"], "verified", time.time()),
        )
        trace(db, "mission.verified", m["id"], result.ids, result.edges)
    else:
        jobs.audit(db, m, step["num"], "verified")


def inputs(db, m, name):
    plan = planner.Blueprint.model_validate(artifact(db, m, "plan"))
    sources = {a.tool: tools.Evidence.model_validate(artifact(db, m, a.tool)) for a in plan.steps}
    report = (
        None if name == "summarize" else tools.Report.model_validate(artifact(db, m, "summarize"))
    )
    return plan, sources, report


def execute(token):
    try:
        work(token)
    except Blocked as exc:
        problem = str(exc)
    except (OSError, sqlite3.OperationalError):
        problem = "transient"
    except Exception:  # noqa: BLE001 - keep private SDK and filesystem exceptions out of logs
        problem = "tool_error"
    else:
        return
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        current = active(db, token)
        if not current:
            return
        step, m = current
        grant, scope = get(db, m["id"])
        if (
            problem == "stale_project"
            and m["version"] == 1
            and not grant["intent"]
            and grant["expires"] > time.time()
        ):
            # No new permission or provider call. Serialize reads on the second pass.
            old = planner.Blueprint.model_validate(artifact(db, m, "plan"))
            plan = planner.validate(
                scope,
                planner.Blueprint(
                    version=1,
                    steps=[
                        action.model_copy(update={"after": [old.steps[i - 1].tool] if i else []})
                        for i, action in enumerate(old.steps)
                    ],
                ),
            )
            jobs.halt(db, m, "superseded")
            db.execute(
                "UPDATE missions SET version=2,state='running',ended=NULL WHERE id=?", (m["id"],)
            )
            m = jobs.mission(db, m["id"])
            add(
                db,
                m,
                1,
                "plan",
                1,
                [],
                "Refresh changed project evidence serially within the original grant.",
            )
            db.execute(
                "UPDATE steps SET token=?,attempts=1,started=? WHERE mission=? AND version=2",
                (token, time.time(), m["id"]),
            )
            checkpoint(db, m, step={"num": 1, "tool": "plan", "token": token}, result=plan)
            expand(db, m, plan)
            jobs.audit(db, m, None, "replanned")
            return
        db.execute("UPDATE agent_grants SET reason=? WHERE mission=?", (problem, m["id"]))
        jobs.failed(db, m, step, problem, problem == "transient")


def work(token):
    with connect() as db:
        db.execute("BEGIN")
        current = active(db, token)
        if not current:
            return
        step, m = current
        name = step["tool"]
        grant, scope = authorized(db, m)
        if name in ("summarize", "validate", "publish"):
            plan, sources, report = inputs(db, m, name)
        if name == "publish":
            expected = artifact(db, m, "validate")
    if name == "plan":
        result = agent_provider.plan(token, scope) if scope.model else planner.local(scope)
    elif name == "summarize":
        result = tools.invoke(name, {"scope": scope, "sources": sources})
    elif name in ("validate", "publish"):
        result = verifier.verify(scope, plan, sources, report)
        if name == "publish":
            if result != expected:
                raise Blocked("invalid_report")
            # Durable intent precedes the effect. Never blindly replay an uncertain write.
            with connect() as db:
                db.execute("BEGIN IMMEDIATE")
                if not active(db, token):
                    return
                grant, _ = authorized(db, m)
                recover = bool(grant["intent"])
                if recover and grant["intent"] != result:
                    raise Blocked("output_mismatch")
                db.execute("UPDATE agent_grants SET intent=? WHERE mission=?", (result, m["id"]))
    else:
        if name not in planner.allowed(scope):
            raise Blocked("invalid_scope")
        if name == "reference" and scope.source and not scope.source.folder:
            with connect() as db:
                db.execute("BEGIN IMMEDIATE")
                if not active(db, token):
                    return
                authorized(db, m)
                if db.execute(
                    "SELECT 1 FROM mission_log WHERE mission=? AND action='source_requested'",
                    (m["id"],),
                ).fetchone():
                    raise Blocked("source_already_requested")
                jobs.audit(db, m, step["num"], "source_requested")
        result = tools.invoke(name, verifier.arguments(name, scope))
    with connect() as db:
        # Serialize the final create and read-back with pause, cancel and Stop Jobs.
        db.execute("BEGIN IMMEDIATE")
        if not active(db, token):
            return
        authorized(db, m)
        if name == "plan":
            expand(db, m, result)
        if name == "publish":
            receipt = tools.invoke(
                name,
                {"folder": scope.output, "mission": m["id"], "report": report, "recover": recover},
            )
            if receipt.digest != expected:
                raise Blocked("output_mismatch")
            result = receipt
        checkpoint(db, m, step, result)
        if name == "publish":
            now = time.time()
            db.execute("UPDATE agent_grants SET delivered=? WHERE mission=?", (now, m["id"]))
            db.execute("UPDATE missions SET state='complete',ended=? WHERE id=?", (now, m["id"]))
            jobs.audit(db, m, None, "complete")
