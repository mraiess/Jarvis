"""Local capture and durable, occurrence-level acknowledgements."""

import re
import time
from datetime import datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from jarvis.brain import parse_owner
from jarvis.core import insert_task, timestamp, uid
from jarvis.db import connect, event, is_paused
from jarvis.policy import Reminder
from jarvis.privacy import check_private

router = APIRouter()
DATE = re.compile(
    r"(?:fekk?er[ -]?ni|rappelle[- ]moi|remind me|فكرني) (?:ghda|demain|tomorrow|غدا) (?:m3a|à|at|مع) (\d{1,2})(?:h|:|٫)(\d{2})?\s+(?:to |de )?(.+)",
    re.IGNORECASE,
)


class Preview(BaseModel):
    content: str = Field(max_length=400)
    timezone: str = Field(max_length=80)


@router.post("/capture/preview")
def preview(body: Preview):
    check_private(body.content)
    try:
        now = datetime.now(ZoneInfo(body.timezone))
        if match := DATE.fullmatch(body.content.strip()):
            h, m, title = match.groups()
            due = f"{now.date() + timedelta(days=1)}T{int(h):02d}:{m or '00'}"
        else:
            intent = parse_owner(body.content, now)
            if not isinstance(intent, Reminder):
                raise ValueError()
            due, title = intent.due, intent.title
        return {"title": title, "due": timestamp(due, body.timezone), "timezone": body.timezone}
    except (ValueError, TypeError, OverflowError, ZoneInfoNotFoundError):
        raise HTTPException(
            422,
            "Choose an exact day and time. Try “Fekkerni demain à 9h review notes” or use Tasks.",
        ) from None


class Capture(BaseModel):
    request_id: str = Field(pattern=r"^[a-zA-Z0-9-]{16,64}$")
    title: str = Field(min_length=1, max_length=300)
    due: float | None = Field(default=None, gt=0, le=253402300799)
    timezone: str = "UTC"


@router.post("/capture")
def capture(body: Capture):
    check_private(body.title)
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        if saved := db.execute(
            "SELECT object_id FROM captures WHERE request_id=?", (body.request_id,)
        ).fetchone():
            return {"id": saved[0]}
        if body.due:
            try:
                timestamp("2020-01-01T00:00Z", body.timezone)
            except ValueError:
                raise HTTPException(422, "Invalid timezone") from None
            key = insert_task(db, body.title, body.due, body.timezone)
        else:
            key = uid()
            now = time.time()
            db.execute(
                "INSERT INTO memories VALUES(?,?,?,'quick capture',?,?,NULL)",
                (key, body.title[:80], body.title, now, now),
            )
            db.execute("UPDATE nodes SET kind='note' WHERE id=?", (key,))
            event(db, "memory.created", key)
        db.execute("INSERT INTO captures VALUES(?,?)", (body.request_id, key))
        return {"id": key}


@router.get("/inbox")
def inbox():
    with connect() as db:
        return [
            dict(r)
            for r in db.execute(
                """SELECT a.*,o.task_id,o.due,t.title FROM alerts a
            JOIN occurrences o ON o.id=a.occurrence JOIN tasks t ON t.id=o.task_id
            WHERE a.state='open' AND a.available<=? ORDER BY a.available DESC LIMIT 200""",
                (time.time(),),
            )
        ]


def acknowledge(db, key, action, revision, until=None):
    now = time.time()
    if is_paused(db):
        return False
    if action == "snooze":
        until = until or now + 1200
        if until <= now:
            return False
    changed = db.execute(
        """UPDATE alerts SET state=?,revision=revision+1,available=?,announced=0
        WHERE occurrence=? AND state='open' AND revision=? AND available<=?""",
        ("open" if action == "snooze" else action, until or now, key, revision, now),
    ).rowcount
    if changed:
        db.execute("DELETE FROM phone_actions WHERE occurrence=?", (key,))
        event(db, "alert." + action, key)
    return bool(changed)


class Decision(BaseModel):
    revision: int = Field(ge=0)
    action: Literal["snooze", "done", "dismiss", "announce"]
    until: float | None = Field(default=None, gt=0, le=253402300799)


@router.post("/inbox/{key}")
def decide(key: str, body: Decision):
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        if body.action == "announce":
            changed = (
                not is_paused(db)
                and db.execute(
                    """UPDATE alerts SET announced=1 WHERE occurrence=? AND revision=?
               AND announced=0 AND state='open' AND available<=?""",
                    (key, body.revision, time.time()),
                ).rowcount
            )
        else:
            changed = acknowledge(db, key, body.action, body.revision, body.until)
        if not changed:
            raise HTTPException(409, "Reminder changed, unavailable or jobs paused.")
        return {"ok": True}


@router.get("/trace/{key}")
def trace(key: str):
    with connect() as db:
        task = db.execute("SELECT timezone FROM tasks WHERE id=?", (key,)).fetchone()
        if not task:
            raise HTTPException(404)
        worker = db.execute("SELECT last_seen FROM worker_status").fetchone()
        return {
            "zone": task["timezone"],
            "last_seen": worker[0] if worker else None,
            "paused": is_paused(db),
            "history": [
                dict(r)
                for r in db.execute(
                    """SELECT type,created FROM events WHERE object_id=?
          OR object_id IN(SELECT id FROM occurrences WHERE task_id=?) OR type IN('system.paused','system.resumed')
          ORDER BY id DESC LIMIT 50""",
                    (key, key),
                )
            ],
            "runs": [
                dict(r)
                for r in db.execute(
                    """SELECT o.status,o.attempts,o.due,d.created AS delivery,a.state,a.available,b.status AS phone
          FROM occurrences o LEFT JOIN deliveries d ON d.occurrence_id=o.id LEFT JOIN alerts a ON a.occurrence=o.id
          LEFT JOIN bot_notifications b ON b.occurrence_id=o.id WHERE o.task_id=? ORDER BY o.due DESC LIMIT 20""",
                    (key,),
                )
            ],
        }
