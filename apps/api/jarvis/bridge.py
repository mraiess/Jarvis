"""Owner-selected tasks only. A lost receipt never gives delivery back to the PC."""

import hashlib
import importlib.util
import json
import os
import secrets
import time
from contextlib import asynccontextmanager
from typing import Literal
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from jarvis.core import cancel_task, insert_task
from jarvis.db import connect, event, is_paused, migrate
from jarvis.privacy import check_private

router = APIRouter()


def box():
    return Fernet(os.environ["JARVIS_BRIDGE_KEY"].encode("ascii"))


def host():
    try:
        if not importlib.util.find_spec("httpx2"):
            return None
        url = urlsplit(os.environ["JARVIS_COORDINATOR"])
        box()
        if (
            url.hostname
            and not url.username
            and not url.password
            and url.path in ("", "/")
            and not url.fragment
            and not url.query
            and (url.scheme == "https" or (url.scheme == "http" and url.hostname == "127.0.0.1"))
        ):
            return url.netloc
    except (KeyError, ValueError):
        pass
    return None


class Assignment(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    title: str = Field(min_length=1, max_length=300)
    due: float = Field(gt=0, lt=253402300799)
    timezone: str = Field(max_length=80)
    interval_seconds: int | None = Field(default=None, ge=60, le=31536000)


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")
    operation: Literal["assign", "inspect", "cancel"]
    origin: str = Field(pattern=r"^[a-f0-9-]{36}$")
    nonce: str = Field(pattern=r"^[a-f0-9]{32}$")
    assignment: Assignment | None = None


class Packet(BaseModel):
    payload: str = Field(max_length=5000)


def receive(db, r: Request):
    db.execute("BEGIN IMMEDIATE")
    row = db.execute("SELECT task FROM received WHERE origin=?", (r.origin,)).fetchone()
    if not row:
        if r.operation != "assign" or not r.assignment or is_paused(db):
            raise HTTPException(409)
        item = r.assignment
        check_private(item.title)
        ZoneInfo(item.timezone)
        key = insert_task(db, item.title, item.due, item.timezone, item.interval_seconds)
        db.execute("INSERT INTO received VALUES(?,?)", (r.origin, key))
    else:
        key = row["task"]
    if r.operation == "cancel":
        cancel_task(db, key)
    task = db.execute("SELECT status FROM tasks WHERE id=?", (key,)).fetchone()
    status = db.execute(
        """SELECT a.state,a.available,b.status AS phone FROM occurrences o JOIN alerts a ON o.id=a.occurrence
        LEFT JOIN bot_notifications b ON b.occurrence_id=o.id WHERE o.task_id=? ORDER BY o.due DESC LIMIT 1""",
        (key,),
    ).fetchone()
    seen = db.execute("SELECT last_seen FROM worker_status").fetchone()
    state = task["status"]
    if status:
        state += " · last alert " + status["state"]
        if status["phone"]:
            state += " · Telegram " + status["phone"]
    if is_paused(db):
        state += " · paused"
    elif not seen or not 0 <= time.time() - seen[0] < 15:
        state += " · worker unconfirmed"
    return {
        "nonce": r.nonce,
        "remote_id": key,
        "state": state,
        "available": status["available"] if status and status["state"] == "open" else None,
    }


@asynccontextmanager
async def startup(app):
    if os.getenv("JARVIS_ROLE") != "coordinator" or not os.getenv("JARVIS_DB"):
        raise RuntimeError("Use a dedicated coordinator database.")
    box()
    migrate()
    with connect() as db:
        if db.execute(
            "SELECT 1 FROM memories UNION ALL SELECT 1 FROM delegated UNION ALL SELECT 1 FROM messages LIMIT 1"
        ).fetchone():
            raise RuntimeError("Refusing PC database.")
    yield


coordinator = FastAPI(lifespan=startup, docs_url=None, redoc_url=None, openapi_url=None)


@coordinator.post("/schedule")
def schedule(packet: Packet):
    try:
        req = Request.model_validate_json(box().decrypt(packet.payload.encode(), ttl=90))
        with connect() as db:
            result = receive(db, req)
            return {"payload": box().encrypt(json.dumps(result).encode()).decode()}
    except (InvalidToken, ZoneInfoNotFoundError, ValueError, ValidationError):
        raise HTTPException(403) from None


def transport(url, packet):
    import httpx2

    try:
        with httpx2.Client(trust_env=False, follow_redirects=False, timeout=6) as client:
            response = client.post(url + "/schedule", json=packet.model_dump())
            response.raise_for_status()
            return response.json()["payload"]
    except httpx2.HTTPError:
        raise ValueError() from None


class Transfer(BaseModel):
    operation: Literal["assign", "inspect", "cancel"]
    assignment: Assignment | None = None
    destination: str


@router.post("/scheduler/{key}")
def transfer(key: str, body: Transfer):
    destination = host()
    if not destination or destination != body.destination:
        raise HTTPException(409, "Check scheduler settings.")
    url = os.environ["JARVIS_COORDINATOR"].rstrip("/")
    authority = hashlib.sha256((url + os.environ["JARVIS_BRIDGE_KEY"]).encode()).hexdigest()
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM tasks WHERE id=?", (key,)).fetchone()
        if not row:
            raise HTTPException(404)
        previous = db.execute("SELECT * FROM delegated WHERE task=?", (key,)).fetchone()
        if previous and previous["authority"] != authority:
            raise HTTPException(409, "Scheduler identity changed.")
        if body.operation == "assign":
            if (
                is_paused(db)
                or not body.assignment
                or any(row[k] != v for k, v in body.assignment.model_dump().items())
            ):
                raise HTTPException(409, "Review this reminder again.")
            if not previous:
                if (
                    row["status"] != "pending"
                    or not db.execute(
                        """UPDATE occurrences SET status='delegated' WHERE task_id=? AND status='pending'
                    AND attempts=0 AND NOT EXISTS(SELECT 1 FROM bot_notifications WHERE occurrence_id=occurrences.id AND status IN ('pending','review'))""",
                        (key,),
                    ).rowcount
                ):
                    raise HTTPException(
                        409, "Only pending, unclaimed reminders without phone consent can move."
                    )
                db.execute("UPDATE tasks SET status='delegated' WHERE id=?", (key,))
                db.execute(
                    "INSERT INTO delegated(task,host,authority,state) VALUES(?,?,?,'handoff unconfirmed')",
                    (key, destination, authority),
                )
                event(db, "task.delegated", key)
        elif not previous or body.assignment:
            raise HTTPException(409)
    req = Request(
        operation=body.operation,
        assignment=body.assignment,
        origin=key,
        nonce=secrets.token_hex(16),
    )
    try:
        packet = Packet(payload=box().encrypt(req.model_dump_json().encode()).decode())
        reply = json.loads(box().decrypt(transport(url, packet).encode(), ttl=90))
        if reply["nonce"] != req.nonce:
            raise ValueError()
        with connect() as db:
            db.execute(
                "UPDATE delegated SET synced=?,state=?,available=?,remote_id=? WHERE task=?",
                (time.time(), reply["state"], reply["available"], reply["remote_id"], key),
            )
            event(db, "task.synchronized", key)
        return {"ok": True}
    except (ImportError, InvalidToken, ValueError, TypeError, KeyError, AttributeError):
        raise HTTPException(
            503,
            "Server action unconfirmed. Local delivery remains held. Check sync before retrying.",
        ) from None
