"""One-use proposals for deleting an exact revision of a local memory."""

import hashlib
import json
import sqlite3
import time

from fastapi import HTTPException

from jarvis.core import uid
from jarvis.db import connect, event, is_paused

LIFETIME = 300


def fingerprint(key: str, memory: sqlite3.Row, expires: float) -> str:
    payload = ["owner", "memory.delete", key, expires, dict(memory)]
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def propose_forget(target: str) -> dict:
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        if is_paused(db):
            raise HTTPException(409, "Resume jobs to request an approval.")
        now = time.time()
        memory = db.execute(
            "SELECT * FROM memories WHERE id=? AND (expires IS NULL OR expires>?)", (target, now)
        ).fetchone()
        if not memory:
            raise HTTPException(404, "Memory not found")
        key = uid()
        expires = min(now + LIFETIME, memory["expires"] or now + LIFETIME)
        digest = fingerprint(key, memory, expires)
        db.execute(
            "UPDATE approvals SET status='replaced' WHERE target=? AND status='pending'", (target,)
        )
        db.execute(
            "INSERT INTO approvals VALUES(?,?,?,?,'pending')", (key, target, digest, expires)
        )
        event(db, "approval.requested", key)
        return {"id": key, "status": "pending", "expires": expires}


def pending() -> list[dict]:
    now = time.time()
    with connect() as db:
        records = db.execute(
            """SELECT a.id,a.digest,a.expires,a.target,m.subject,m.value
            FROM approvals a JOIN memories m ON a.target=m.id
            WHERE a.status='pending' AND a.expires>? AND (m.expires IS NULL OR m.expires>?)
            ORDER BY a.expires LIMIT 100""",
            (now, now),
        )
        return [dict(record, action="memory.delete") for record in records]


def decide(key: str, decision: str, digest: str | None) -> dict:
    if decision not in {"approve", "deny"}:
        raise HTTPException(422, "Invalid decision")
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT * FROM approvals WHERE id=? AND status='pending' AND expires>?",
            (key, time.time()),
        ).fetchone()
        if not row or is_paused(db):
            raise HTTPException(409, "Approval is no longer available.")
        if decision == "approve":
            memory = db.execute("SELECT * FROM memories WHERE id=?", (row["target"],)).fetchone()
            if (
                not memory
                or digest != row["digest"]
                or digest != fingerprint(key, memory, row["expires"])
            ):
                raise HTTPException(409, "The request changed. Review the current memory first.")
            db.execute("DELETE FROM memories WHERE id=?", (row["target"],))
            event(db, "memory.deleted", row["target"])
        db.execute("UPDATE approvals SET status=? WHERE id=?", (decision, key))
        event(db, "approval." + decision, key)
    return {"status": decision}
