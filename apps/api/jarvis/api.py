import asyncio
import hashlib
import importlib.util
import os
import secrets
import time
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from threading import Lock
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, FastAPI, HTTPException, Request, Response, WebSocket
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from jarvis import (
    agent,
    bridge,
    cloud,
    cortex,
    daily,
    desktop,
    devices,
    integrations,
    missions,
    stream_voice,
)
from jarvis import approvals as review
from jarvis.core import cancel_task, create_task, revoke_notifications, set_paused, timestamp, uid
from jarvis.db import connect, event, migrate, paused
from jarvis.events import fetch_events, stream
from jarvis.privacy import check_private
from jarvis.quota import usage

hasher = PasswordHasher()
_hash = os.getenv("JARVIS_PASSWORD_HASH") or (
    hasher.hash(os.environ["JARVIS_PASSWORD"]) if os.getenv("JARVIS_PASSWORD") else None
)
_login_lock = Lock()
_session_key = secrets.token_bytes(32)
attempts: dict[str, list[float]] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    if os.getenv("JARVIS_ROLE", "pc") != "pc":
        raise RuntimeError("Use the scheduler-only entry point.")
    if os.getenv("JARVIS_CLOUD_CHAT") == "1" and os.name == "posix":
        from jarvis.configure import load_private

        load_private("gemini")
    migrate()
    with connect() as db:
        db.execute("DELETE FROM sessions")
    yield


app = FastAPI(title="Jarvis", lifespan=lifespan)


@app.exception_handler(RequestValidationError)
async def safe_validation(request: Request, exc: RequestValidationError):
    # Pydantic errors can contain submitted passwords and private messages.
    return JSONResponse({"detail": "Invalid request fields."}, status_code=422)


@app.middleware("http")
async def protect_data(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    return response


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Login(Strict):
    password: str = Field(min_length=1, max_length=256)


class Task(Strict):
    title: str = Field(min_length=1, max_length=300)
    due: str
    timezone: str = "UTC"
    interval_seconds: int | None = Field(default=None, ge=60, le=31536000)


class Reschedule(Strict):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    interval_seconds: int | None = Field(default=None, ge=60, le=31536000)
    due: str
    timezone: str = "UTC"


class Memory(Strict):
    thread: str | None = None
    subject: str = Field(min_length=1, max_length=100)
    value: str = Field(min_length=1, max_length=2000)
    source: str = Field(default="owner", max_length=100)
    expires: float | None = Field(default=None, allow_inf_nan=False, gt=0, le=253402300799)


class Approval(Strict):
    digest: str = Field(min_length=64, max_length=64)


class Message(Strict):
    thread: str | None = None
    timezone: str = Field(default="UTC", min_length=1, max_length=80)
    content: str = Field(min_length=1, max_length=4000)


def digest(token: str) -> str:
    return hashlib.blake2b(token.encode(), key=_session_key).hexdigest()


def owner(request: Request) -> None:
    token = request.cookies.get("jarvis_session", "")
    with connect() as db:
        valid = db.execute(
            "SELECT 1 FROM sessions WHERE token=? AND expires>?", (digest(token), time.time())
        ).fetchone()
        if (
            valid
            and request.url.path not in ("/api/v1/stop", "/api/v1/auth/logout")
            and db.execute("SELECT 1 FROM locked WHERE token=?", (digest(token),)).fetchone()
        ):
            raise HTTPException(423, "Workspace locked")
    if not valid or not _hash:
        raise HTTPException(401, "Login required")
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        origin = request.headers.get("origin")
        if origin and origin.rstrip("/") != str(request.base_url).rstrip("/"):
            raise HTTPException(403, "Invalid origin")
        if request.headers.get("x-jarvis-request") != "1":
            raise HTTPException(403, "Request header required")


Auth = Annotated[None, Depends(owner)]
prefix = "/api/v1"


def startup_enabled():
    if not hasattr(app.state, "local_server") or Path.cwd() != desktop.ROOT:
        return None
    try:
        return desktop.shortcut("status").exists()
    except (OSError, SystemExit, UnicodeError):
        return None


@app.post(prefix + "/desktop/{action}")
def desktop_action(action: str, request: Request, _: Auth):
    server = getattr(app.state, "local_server", None)
    if not server or not request.client or request.client.host != "127.0.0.1":
        raise HTTPException(403, "Only the supervised local API supports this action.")
    if action == "shutdown":
        server.should_exit = True
    elif action in ("enable", "disable") and startup_enabled() is not None:
        try:
            desktop.shortcut(action)
        except (OSError, SystemExit, UnicodeError):
            raise HTTPException(409, "Could not change the login shortcut.") from None
    else:
        raise HTTPException(409, "This checkout cannot manage that shortcut.")
    return {"ok": True}


@app.get("/health/instance")
def instance(nonce: str):
    from jarvis.desktop import proof

    secret = os.getenv("JARVIS_INSTANCE")
    if not secret or len(nonce) != 48:
        raise HTTPException(404)
    return {"proof": proof(secret.encode(), nonce)}


@app.get("/health/live")
def live():
    return {"status": "ok"}


@app.get("/health/ready")
def ready():
    if not _hash:
        raise HTTPException(503, "Owner configuration required")
    with connect() as db:
        db.execute("SELECT 1 FROM tasks LIMIT 1")
    return {"status": "ready"}


@app.post(prefix + "/auth/login")
def login(body: Login, request: Request, response: Response):
    if not _hash:
        raise HTTPException(503, "Owner password is not configured")
    origin = request.headers.get("origin")
    if origin and origin.rstrip("/") != str(request.base_url).rstrip("/"):
        raise HTTPException(403, "Invalid origin")
    with _login_lock:
        return issue_session(body, request, response)


def issue_session(body: Login, request: Request, response: Response):
    assert _hash
    ip = request.client.host if request.client else "local"
    now = time.time()
    recent = [t for t in attempts.get(ip, []) if t > now - 60]
    if len(recent) >= 5:
        raise HTTPException(429, "Try again later")
    try:
        hasher.verify(_hash, body.password)
    except InvalidHashError:
        raise HTTPException(503, "Invalid owner configuration") from None
    except VerificationError:
        attempts[ip] = recent + [now]
        raise HTTPException(401, "Invalid credentials") from None
    attempts.pop(ip, None)
    token = secrets.token_urlsafe(32)
    old = request.cookies.get("jarvis_session", "")
    with connect() as db:
        db.execute("DELETE FROM sessions WHERE expires<=? OR token=?", (now, digest(old)))
        db.execute("INSERT INTO sessions VALUES(?,?)", (digest(token), now + 86400))
    response.set_cookie(
        "jarvis_session",
        token,
        httponly=True,
        samesite="strict",
        secure=os.getenv("JARVIS_SECURE_COOKIE", "false").lower() == "true",
        max_age=86400,
    )
    return {"owner": "Owner", "timezone": "UTC"}


@app.post(prefix + "/auth/logout")
def logout(request: Request, response: Response, _: Auth):
    with connect() as db:
        db.execute(
            "DELETE FROM sessions WHERE token=?",
            (digest(request.cookies.get("jarvis_session", "")),),
        )
    response.delete_cookie("jarvis_session")
    return {"ok": True}


@app.get(prefix + "/me")
def me(_: Auth):
    return {"owner": "Owner", "provider": "mock"}


def parse_due(due: str, zone: str) -> float:
    try:
        return timestamp(due, zone)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post(prefix + "/tasks")
def add_task(body: Task, _: Auth):
    check_private(body.title)
    key = create_task(
        body.title, parse_due(body.due, body.timezone), body.timezone, body.interval_seconds
    )
    return {"id": key}


def rows(sql: str, args: tuple = ()):
    with connect() as db:
        return [dict(r) for r in db.execute(sql, args).fetchall()]


@app.get(prefix + "/tasks")
def tasks(_: Auth):
    return rows(
        "SELECT t.*,o.status AS occurrence_status,o.attempts,o.retry_at,b.status AS notification,d.host,d.synced,d.state AS remote_state,d.available,d.remote_id FROM tasks t LEFT JOIN delegated d ON d.task=t.id LEFT JOIN occurrences o ON o.task_id=t.id AND o.due=t.due LEFT JOIN bot_notifications b ON b.occurrence_id=o.id ORDER BY t.status='pending' DESC, CASE WHEN t.status='pending' THEN t.due ELSE -t.due END LIMIT 500"
    )


@app.patch(prefix + "/tasks/{key}")
def reschedule(key: str, body: Reschedule, _: Auth):
    due = parse_due(body.due, body.timezone)
    with connect() as db:
        changed = db.execute(
            "UPDATE tasks SET due=?,timezone=? WHERE id=? AND status='pending'",
            (due, body.timezone, key),
        ).rowcount
        if not changed:
            raise HTTPException(409, "Task is not pending")
        if db.execute(
            "SELECT 1 FROM occurrences WHERE task_id=? AND due>=? AND status='delivered'",
            (key, due),
        ).fetchone():
            raise HTTPException(409, "Choose a time later than the last delivery.")
        if body.title is not None:
            check_private(body.title)
            db.execute("UPDATE tasks SET title=? WHERE id=?", (body.title, key))
        if "interval_seconds" in body.model_fields_set:
            db.execute(
                "UPDATE tasks SET interval_seconds=? WHERE id=?", (body.interval_seconds, key)
            )
        db.execute(
            "UPDATE occurrences SET due=?,status='pending',lease=NULL,claim_token=NULL,retry_at=NULL,attempts=0 WHERE task_id=? AND status IN ('pending','claimed')",
            (due, key),
        )
        revoke_notifications(db, key)
        event(db, "task.rescheduled", key)
    return {"ok": True}


@app.delete(prefix + "/tasks/{key}")
def cancel(key: str, _: Auth):
    with connect() as db:
        if not cancel_task(db, key):
            raise HTTPException(409, "Task is not pending")
    return {"ok": True}


@app.delete(prefix + "/tasks/{key}/notification")
def revoke_notification(key: str, _: Auth):
    with connect() as db:
        if not revoke_notifications(db, key):
            raise HTTPException(409, "No pending notification to revoke.")
    return {"ok": True}


@app.get(prefix + "/events")
def events(_: Auth, after: int | None = None):
    if after is not None and not 0 <= after < 2**63:
        raise HTTPException(422, "Invalid cursor")
    return fetch_events(after)


@app.get(prefix + "/events/stream")
async def updates(request: Request, _: Auth, after: int = 0):
    try:
        cursor = int(request.headers.get("last-event-id", str(after)))
        if not 0 <= cursor < 2**63:
            raise ValueError()
    except ValueError:
        raise HTTPException(422, "Invalid cursor") from None
    return StreamingResponse(
        stream(request, cursor, digest(request.cookies["jarvis_session"])),
        media_type="text/event-stream",
        headers={"X-Accel-Buffering": "no"},
    )


@app.get(prefix + "/approvals")
def approvals(_: Auth):
    return review.pending()


@app.get(prefix + "/devices")
def list_devices(_: Auth):
    return devices.list_devices()


@app.post(prefix + "/devices/pair")
def pair(body: devices.Invite, _: Auth):
    return devices.invite(body)


@app.post(prefix + "/devices/{key}/confirm")
def confirm_device(key: str, body: devices.Confirmation, _: Auth):
    return devices.confirm(key, body)


@app.delete(prefix + "/devices/{key}")
def remove_device(key: str, _: Auth):
    return devices.revoke(key)


@app.post(prefix + "/device/claim")
def claim_device(body: devices.Claim):
    return devices.claim(body)


@app.post(prefix + "/device/heartbeat")
def heartbeat(body: devices.Heartbeat):
    return devices.heartbeat(body)


@app.get(prefix + "/memory")
def memories(_: Auth):
    return rows(
        "SELECT m.*,n.kind,n.project,n.pinned,n.archived FROM memories m JOIN nodes n ON m.id=n.id WHERE m.expires IS NULL OR m.expires>? ORDER BY m.updated DESC LIMIT 500",
        (time.time(),),
    )


def validate_memory(body: Memory) -> None:
    check_private(body.subject, body.value, body.source)
    if body.expires is not None and body.expires <= time.time():
        raise HTTPException(422, "Choose a future expiry time.")


@app.post(prefix + "/memory")
def add_memory(body: Memory, _: Auth):
    validate_memory(body)
    key, now = uid(), time.time()
    with connect() as db:
        db.execute(
            "INSERT INTO memories(id,subject,value,source,created,updated,expires) VALUES(?,?,?,?,?,?,?)",
            (key, body.subject, body.value, body.source, now, now, body.expires),
        )
        if body.thread:
            row = db.execute("SELECT project FROM threads WHERE id=?", (body.thread,)).fetchone()
            if not row:
                raise HTTPException(409, "Unknown thread")
            db.execute("UPDATE nodes SET project=? WHERE id=?", (row[0], key))
        event(db, "memory.created", key)
    return {"id": key}


@app.patch(prefix + "/memory/{key}")
def edit_memory(key: str, body: Memory, _: Auth):
    validate_memory(body)
    with connect() as db:
        if not db.execute(
            """UPDATE memories SET subject=?,value=?,updated=?,expires=CASE WHEN ? THEN ? ELSE expires END
               WHERE id=? AND (expires IS NULL OR expires>?)""",
            (
                body.subject,
                body.value,
                time.time(),
                "expires" in body.model_fields_set,
                body.expires,
                key,
                time.time(),
            ),
        ).rowcount:
            raise HTTPException(404, "Memory not found")
        db.execute(
            "UPDATE approvals SET status='changed' WHERE target=? AND status='pending'", (key,)
        )
        event(db, "memory.updated", key)
    return {"ok": True}


@app.delete(prefix + "/memory/{key}")
def request_forget(key: str, _: Auth):
    """Propose deletion. The memory remains until an exact approval is submitted."""
    return review.propose_forget(key)


@app.post(prefix + "/conversations")
def chat(body: Message, _: Auth):
    from jarvis.brain import respond

    check_private(body.content)
    parse_due("2000-01-01T00:00Z", body.timezone)
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        result = respond(db, body.content, body.timezone)
        cortex.attach(db, body.thread, result["id"])
    if result.get("invalid_memory"):
        raise HTTPException(
            422,
            "Use Remember Subject: Fact or Recall Subject. Keep the subject under 101 characters and the fact under 2001.",
        )
    return result


@app.get(prefix + "/conversations")
def conversations(_: Auth, thread: str | None = None):
    return rows(
        """SELECT m.*,(SELECT count(*) FROM edges WHERE src=m.id AND relation='provided') AS sources
            FROM messages m LEFT JOIN thread_messages tm ON tm.message=m.id
        WHERE tm.thread IS ? ORDER BY m.created DESC,m.rowid DESC LIMIT 200""",
        (thread,),
    )


@app.get(prefix + "/jobs")
def jobs(_: Auth):
    return rows("""SELECT o.id,o.task_id,o.due,o.status,o.attempts,o.retry_at,d.created AS delivered_at
        FROM occurrences o LEFT JOIN deliveries d ON d.occurrence_id=o.id ORDER BY o.due DESC LIMIT 500""")


@app.get(prefix + "/memory/export")
def export_memory(response: Response, _: Auth):
    response.headers["Content-Disposition"] = 'attachment; filename="jarvis-memory.json"'
    return rows(
        "SELECT m.*,n.kind,n.project,n.pinned,n.archived FROM memories m JOIN nodes n ON m.id=n.id WHERE m.expires IS NULL OR m.expires>? ORDER BY m.updated DESC",
        (time.time(),),
    )


@app.get(prefix + "/system")
def system(_: Auth, timezone: str = "UTC"):
    # WebKit and the OS can ship different timezone rule sets.
    try:
        offset = datetime.now(ZoneInfo(timezone)).utcoffset()
    except (ZoneInfoNotFoundError, ValueError, OSError, UnicodeError):
        offset = None
    status = rows("SELECT last_seen FROM worker_status")
    seen = status[0]["last_seen"] if status else None
    bot = rows("SELECT * FROM bot_status")
    recent = bool(bot and 0 <= time.time() - bot[0]["last_poll"] < 45)
    unknown = rows("SELECT count(*) AS count FROM bot_updates WHERE status='unknown'")[0]["count"]
    return {
        "paused": paused(),
        "probe": usage(),
        "integration": integrations.status(),
        "scheduler": bridge.host(),
        "startup": startup_enabled(),
        "supervised": hasattr(app.state, "local_server"),
        "utc_offset_minutes": offset.total_seconds() / 60 if offset is not None else None,
        "bot_last_poll": bot[0]["last_poll"] if bot else None,
        "bot_recent": recent,
        "local_voice": voice_enabled(),
        "bot_voice_queries": recent and bool(bot[0]["voice_queries"]),
        "bot_reminders": recent and bool(bot[0]["reminders"]),
        "unconfirmed_replies": unknown,
        "provider": "mock",
        "last_seen": seen,
        "worker_online": bool(seen and 0 <= time.time() - seen < 15),
    }


_voice_lock = Lock()


def voice_enabled() -> bool:
    return (
        os.getenv("JARVIS_LOCAL_VOICE") == "1"
        and importlib.util.find_spec("pocketsphinx") is not None
        and importlib.util.find_spec("httpx2") is not None
    )


def voice_reply(samples: bytes):
    from jarvis import voice

    if not _voice_lock.acquire(blocking=False):
        raise HTTPException(429, "Voice is busy.")
    try:
        if paused():
            raise HTTPException(409, "Voice is paused.")
        result = voice.reply(voice.recognize(samples))
        if result == voice.UNAVAILABLE:
            raise HTTPException(422, "Try saying “system status”, “list tasks” or “help me”.")
        return {"content": result}
    except (ImportError, RuntimeError, OSError, ValueError):
        raise HTTPException(503, "Local recognition is unavailable.") from None
    finally:
        _voice_lock.release()


@app.get(prefix + "/voice/options")
def options(_: Auth):
    return stream_voice.capabilities()


@app.post(prefix + "/voice/ticket")
def voice_ticket(body: stream_voice.Consent, request: Request, _: Auth):
    if (
        not voice_enabled()
        or not request.client
        or request.client.host not in stream_voice.local_hosts
        or os.getenv("JARVIS_ROLE", "pc") != "pc"
    ):
        raise HTTPException(403, "Voice requires the local PC.")
    return stream_voice.issue(body, digest(request.cookies["jarvis_session"]))


@app.websocket(prefix + "/voice/stream")
async def voice_stream(ws: WebSocket):
    if not voice_enabled() or not _hash:
        await ws.close(code=1008)
        return
    await stream_voice.serve(ws, digest(ws.cookies.get("jarvis_session", "")), _voice_lock)


@app.post(prefix + "/voice/query")
async def voice_query(request: Request, _: Auth):
    # Raw 16 kHz mono PCM16, bounded in memory. Do not persist audio or transcripts.
    if not voice_enabled():
        raise HTTPException(503, "Local voice is disabled.")
    if request.headers.get("content-type") != "application/octet-stream":
        raise HTTPException(415, "Expected PCM audio.")
    buf = bytearray()
    async for chunk in request.stream():
        if len(buf) + len(chunk) > 320000:
            raise HTTPException(413, "Voice queries are limited to ten seconds.")
        buf.extend(chunk)
    if len(buf) < 6400 or len(buf) % 2:
        raise HTTPException(422, "Use a short spoken phrase.")
    return await asyncio.to_thread(voice_reply, bytes(buf))


@app.post(prefix + "/stop")
def stop(_: Auth):
    with connect() as db:
        set_paused(db, True)
    return {"paused": True}


@app.post(prefix + "/resume")
def resume(_: Auth):
    with connect() as db:
        set_paused(db, False)
    return {"paused": False}


@app.post(prefix + "/approvals/{key}/{decision}")
def resolve_approval(key: str, decision: str, _: Auth, body: Approval | None = None):
    return review.decide(key, decision, body.digest if body else None)


@app.post(prefix + "/lock")
def lock(request: Request, _: Auth):
    with connect() as db:
        db.execute(
            "INSERT OR IGNORE INTO locked VALUES(?)", (digest(request.cookies["jarvis_session"]),)
        )
    return {"locked": True}


app.include_router(bridge.router, prefix=prefix, dependencies=[Depends(owner)])
app.include_router(agent.router, prefix=prefix, dependencies=[Depends(owner)])
app.include_router(missions.router, prefix=prefix, dependencies=[Depends(owner)])
app.include_router(integrations.router, prefix=prefix, dependencies=[Depends(owner)])
app.include_router(cloud.router, prefix=prefix, dependencies=[Depends(owner)])
app.include_router(cortex.router, prefix=prefix, dependencies=[Depends(owner)])
app.include_router(daily.router, prefix=prefix, dependencies=[Depends(owner)])

# Serve the compiled dashboard when available. API routes take precedence.
web_dist = Path(__file__).resolve().parents[2] / "web" / "dist"
if web_dist.is_dir():
    app.mount("/", StaticFiles(directory=web_dist, html=True), name="dashboard")
