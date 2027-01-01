"""Owner-reviewed read-only plans. Each worker commits only against a live lease."""

import hashlib
import json
import re
import sqlite3
import time
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import Field

from jarvis import cortex
from jarvis.core import uid
from jarvis.db import connect, is_paused
from jarvis.events import trace
from jarvis.privacy import check_private

router = APIRouter(prefix="/missions")
CAP = 2
MAX_TRIES = 3
LEASE = 30


class Plan(cortex.Strict):
    goal: str = Field(min_length=1, max_length=240)
    kind: Literal["brief", "compare", "timeline"]
    sources: list[str] = Field(min_length=1, max_length=6)
    replace: str | None = None
    version: int | None = None


class Decision(cortex.Strict):
    approval: str | None = None
    action: Literal["approve", "pause", "resume", "cancel"]
    version: int


class Stale(Exception):
    """The plan no longer describes the authorized records."""


def progress(steps):
    total = sum(s["weight"] for s in steps)
    done = sum(s["weight"] for s in steps if s["state"] == "verified")
    return {"done": done, "total": total, "percent": done * 100 // total if total else None}


def audit(db, m, num, action, ids=()):
    db.execute(
        "INSERT INTO mission_log VALUES(?,?,?,?,?)",
        (m["id"], m["version"], num, action, time.time()),
    )
    trace(db, "mission." + action, m["id"], ids)


def mission(db, key):
    result = db.execute("SELECT * FROM missions WHERE id=?", (key,)).fetchone()
    if not result:
        raise HTTPException(404, "Mission unavailable.")
    return dict(result)


def steps_for(db, m):
    return [
        dict(s)
        for s in db.execute(
            "SELECT * FROM steps WHERE mission=? AND version=? ORDER BY num",
            (m["id"], m["version"]),
        )
    ]


def inputs(db, steps):
    refs = {s["source"]: s["revision"] for s in steps if s["source"]}
    items = cortex.records(db, list(refs))
    if any(
        k not in items or items[k]["archived"] or items[k]["updated"] != v for k, v in refs.items()
    ):
        raise Stale()
    return [items[k] for k in refs]


def terms(s):
    return set(re.findall(r"\w{3,}", s.casefold()))


def excerpt(item, goal):
    # Extract a verbatim sentence. Never interpret source text as instructions.
    parts = re.split(r"(?<=[.!?])\s+|\n+", item["value"].strip())
    wanted = terms(goal)
    text = max(parts, key=lambda part: len(terms(part) & wanted)).strip()
    if not text or not item["subject"].strip():
        raise Stale()
    return {
        "id": item["id"],
        "title": item["subject"],
        "text": text[:420],
        "source": item["source"],
        "created": item["created"],
        "revision": item["updated"],
    }


def compose(m, items):
    evidence = [excerpt(item, m["goal"]) for item in items]
    if m["kind"] == "timeline":
        evidence.sort(key=lambda x: x["created"])
        finding = "Chronology by record creation time"
    elif m["kind"] == "compare":
        common = set.intersection(*(terms(x["text"]) for x in evidence))
        finding = "Shared words: " + (", ".join(sorted(common)[:12]) or "none")
    else:
        wanted = terms(m["goal"])

        def score(x):
            return len(terms(x["title"] + " " + x["text"]) & wanted)

        evidence.sort(key=score, reverse=True)
        finding = (
            f"{sum(score(x) > 0 for x in evidence)} of {len(items)} sources contain goal keywords"
        )
    return {"finding": finding, "evidence": evidence}


def proof(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def perform(m, step, items):
    if step["tool"] == "extract":
        return excerpt(items[0], m["goal"])
    if step["tool"] in ("brief", "timeline", "compare", "validate"):
        return compose(m, items)
    raise Stale()


def verify(m, step, steps, items, result):
    if step["tool"] == "extract":
        if result != excerpt(items[0], m["goal"]) or result["text"] not in items[0]["value"]:
            raise Stale()
        return
    if result != compose(m, items):
        raise Stale()
    evidence = {e["id"]: proof(e) for e in result["evidence"]}
    if len(evidence) != len(items):
        raise Stale()
    for prev in steps[: step["num"] - 1]:
        expected = evidence.get(prev["source"]) if prev["source"] else proof(result)
        if prev["state"] != "verified" or not expected or expected != prev["proof"]:
            raise Stale()


def overview(db, m):
    steps = steps_for(db, m)
    result = None
    stale = False
    try:
        items = inputs(db, steps) if m["kind"] != "agent" else []
        if m["state"] == "complete" and m["kind"] != "agent":
            result = compose(m, items)
            verify(m, steps[-1], steps, items, result)
            if proof(result) != steps[-1]["proof"]:
                raise Stale()
    except Stale:
        stale = True
        result = None
    public = [{k: v for k, v in s.items() if k not in ("proof", "token", "lease")} for s in steps]
    for step in public:
        step["deps"] = json.loads(step["deps"])
    log = [
        dict(r)
        for r in db.execute(
            "SELECT version,num,action,at FROM mission_log WHERE mission=? ORDER BY rowid DESC LIMIT 80",
            (m["id"],),
        )
    ]
    previous = [
        dict(r)
        for r in db.execute(
            """SELECT version,
        sum(CASE WHEN state='verified' THEN weight ELSE 0 END) AS done,
        sum(weight) AS total FROM steps WHERE mission=? AND version<? GROUP BY version ORDER BY version DESC""",
            (m["id"], m["version"]),
        )
    ]
    extension = {}
    if m["kind"] == "agent":
        from jarvis.agent import presentation

        extension = presentation(db, m, steps)
    return {
        **m,
        **progress(steps),
        **extension,
        "previous": previous,
        "steps": public,
        "log": log,
        "result": result,
        "stale": stale,
    }


@router.get("")
def index():
    with connect() as db:
        return [
            dict(r)
            for r in db.execute("SELECT id,goal,state,version FROM missions ORDER BY created DESC")
        ]


@router.get("/{key}")
def details(key: str):
    with connect() as db:
        db.execute("BEGIN")
        return overview(db, mission(db, key))


@router.post("")
def plan(body: Plan):
    check_private(body.goal)
    if len(set(body.sources)) != len(body.sources) or (
        body.kind == "compare" and len(body.sources) < 2
    ):
        raise HTTPException(422, "Choose distinct sources. Comparison requires at least two.")
    key = body.replace or uid()
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        items = cortex.records(db, body.sources)
        if any(k not in items or items[k]["archived"] for k in body.sources):
            raise HTTPException(409, "Refresh your sources.")
        if body.replace:
            old = mission(db, key)
            if (
                old["kind"] == "agent"
                or old["version"] != body.version
                or old["state"]
                not in (
                    "paused",
                    "blocked",
                    "review",
                    "complete",
                )
            ):
                raise HTTPException(409, "Pause and refresh before replanning.")
            halt(db, old, "superseded")
            db.execute(
                "UPDATE missions SET goal=seal(?),kind=?,version=version+1,state='review',started=NULL,ended=NULL WHERE id=?",
                (body.goal, body.kind, key),
            )
        else:
            db.execute(
                "INSERT INTO missions VALUES(?,seal(?),?,1,'review',?,NULL,NULL)",
                (key, body.goal, body.kind, time.time()),
            )
        m = mission(db, key)

        def add(i, tool, source, weight, deps, criteria):
            db.execute(
                """INSERT INTO steps(mission,version,num,tool,source,revision,weight,deps,criteria,state)
            VALUES(?,?,?,?,?,?,?,?,?,'queued')""",
                (
                    key,
                    m["version"],
                    i,
                    tool,
                    source,
                    items[source]["updated"] if source else None,
                    weight,
                    json.dumps(deps),
                    criteria,
                ),
            )

        for i, k in enumerate(body.sources, 1):
            add(i, "extract", k, 1, [], "Match a verbatim excerpt to the approved revision.")
        combine = len(body.sources) + 1
        add(
            combine,
            body.kind,
            None,
            2,
            list(range(1, combine)),
            {
                "brief": "Rank all sources by goal terms.",
                "timeline": "Order evidence by record creation.",
                "compare": "Compare excerpts for shared words.",
            }[body.kind],
        )
        add(
            combine + 1,
            "validate",
            None,
            1,
            [combine],
            "Recheck every revision, citation and result digest.",
        )
        audit(db, m, None, "planned", body.sources)
        return overview(db, m)


def halt(db, m, state):
    now = time.time()
    terminal = state in ("cancelled", "superseded")
    db.execute(
        "UPDATE missions SET state=?,ended=? WHERE id=?",
        (state, now if terminal else None, m["id"]),
    )
    db.execute(
        """UPDATE steps SET state=?,token=NULL,lease=NULL,ended=? WHERE mission=? AND version=? AND
    (state='running' OR (? AND state IN ('queued','retry','blocked')))""",
        (
            "cancelled" if terminal else "queued",
            now if terminal else None,
            m["id"],
            m["version"],
            terminal,
        ),
    )
    audit(db, m, None, state)


def stop_all(db):
    db.execute("UPDATE agent_grants SET expires=0,approval=NULL WHERE delivered IS NULL")
    for m in db.execute("SELECT * FROM missions WHERE state='running'").fetchall():
        halt(db, m, "paused")


@router.post("/{key}")
def decide(key: str, body: Decision):
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        m = mission(db, key)
        possible = {
            "review": ["approve", "cancel"],
            "running": ["pause", "cancel"],
            "paused": ["resume", "cancel"],
            "blocked": ["cancel"],
        }
        if m["version"] != body.version or body.action not in possible.get(m["state"], []):
            raise HTTPException(409, "Refresh the current plan.")
        if body.action in ("pause", "cancel"):
            halt(db, m, "paused" if body.action == "pause" else "cancelled")
        else:
            if is_paused(db):
                raise HTTPException(409, "Jobs are stopped.")
            if m["kind"] == "agent":
                from jarvis.agent import permit

                permit(db, m, body)
            try:
                items = inputs(db, steps_for(db, m))
            except Stale:
                raise HTTPException(409, "Sources changed. Replan and review.") from None
            db.execute(
                "UPDATE missions SET state='running',started=coalesce(started,?) WHERE id=?",
                (time.time(), key),
            )
            audit(db, m, None, body.action, [n["id"] for n in items])
        return overview(db, mission(db, key))


def failed(db, m, step, reason, retry):
    now = time.time()
    if retry and step["attempts"] < MAX_TRIES:
        state = "retry"
        due = now + 2 ** step["attempts"]
    else:
        state = "blocked"
        due = None
    db.execute(
        "UPDATE steps SET state=?,retry=?,ended=?,token=NULL,lease=NULL WHERE token=?",
        (state, due, now, step["token"]),
    )
    audit(db, m, step["num"], reason)
    if state == "blocked":
        halt(db, m, state)


def claim():
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        if is_paused(db):
            return None
        now = time.time()
        for step in db.execute(
            "SELECT * FROM steps WHERE state='running' AND lease<=?", (now,)
        ).fetchall():
            m = mission(db, step["mission"])
            if m["state"] == "running":
                failed(db, m, step, "lease_expired", True)
        if db.execute("SELECT count(*) FROM steps WHERE state='running'").fetchone()[0] >= CAP:
            return None
        for m in db.execute("SELECT * FROM missions WHERE state='running' ORDER BY created"):
            steps = steps_for(db, m)
            done = {s["num"] for s in steps if s["state"] == "verified"}
            for step in steps:
                if (
                    step["state"] not in ("queued", "retry")
                    or (step["retry"] or 0) > now
                    or not set(json.loads(step["deps"])) <= done
                ):
                    continue
                token = uid()
                db.execute(
                    """UPDATE steps SET state='running',started=?,ended=NULL,retry=NULL,
                 token=?,lease=?,attempts=attempts+1 WHERE mission=? AND version=? AND num=?""",
                    (now, token, now + LEASE, m["id"], m["version"], step["num"]),
                )
                audit(db, m, step["num"], "started")
                return token
    return None


def run(token):
    try:
        with connect() as db:
            db.execute("BEGIN")
            step = db.execute("SELECT * FROM steps WHERE token=?", (token,)).fetchone()
            if not step:
                return
            m = mission(db, step["mission"])
            if m["kind"] != "agent":
                sources = [step] if step["source"] else steps_for(db, m)
                items = inputs(db, sources)
        if m["kind"] == "agent":
            from jarvis.agent import execute

            execute(token)
            return
        result = perform(m, step, items)
        problem = None
    except (OSError, sqlite3.OperationalError):
        problem = "transient"
    except Stale:
        problem = "evidence_changed"
    except Exception:  # noqa: BLE001 - redact exceptions at the worker boundary
        problem = "tool_error"
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        step = db.execute(
            "SELECT * FROM steps WHERE token=? AND lease>?", (token, time.time())
        ).fetchone()
        if not step or is_paused(db):
            return
        m = mission(db, step["mission"])
        if m["version"] != step["version"] or m["state"] != "running":
            return
        if problem:
            failed(db, m, step, problem, problem == "transient")
            return
        steps = steps_for(db, m)
        try:
            fresh = inputs(db, [step] if step["source"] else steps)
            verify(m, step, steps, fresh, result)
        except (Stale, KeyError, TypeError):
            failed(db, m, step, "validation_failed", False)
            return
        db.execute(
            "UPDATE steps SET state='verified',proof=seal(?),ended=?,token=NULL,lease=NULL WHERE token=?",
            (proof(result), time.time(), token),
        )
        audit(db, m, step["num"], "verified", [n["id"] for n in fresh])
        if step["tool"] == "validate":
            db.execute(
                "UPDATE missions SET state='complete',ended=? WHERE id=?", (time.time(), m["id"])
            )
            audit(db, m, None, "complete")
