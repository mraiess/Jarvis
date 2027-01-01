"""Local command grammar and deterministic adapter. No network or shell access."""

import json
import re
import sqlite3
import time
from datetime import datetime, timedelta
from typing import Protocol
from zoneinfo import ZoneInfo

from jarvis.core import insert_task, timestamp, uid
from jarvis.db import connect, event, is_paused
from jarvis.policy import (
    Command,
    Help,
    Intent,
    ListTasks,
    MemoryDraft,
    Recall,
    Reminder,
    Status,
    authorize,
)
from jarvis.privacy import check_private

HELP = (
    "I’m running locally in mock mode. Try “What’s on today?”, “List tasks” or "
    "“Remind me tomorrow at 09:00 to check applications”."
)
INVALID = "I couldn’t verify a reminder. Try “Remind me in 5 minutes to stretch” or use Tasks for an exact time."
MEMORY = re.compile(
    r"^(remember(?: that)?|retiens|sauvegarde|7fed|حفظ|/remember|recall|retrouve|/recall)(?:\s+|$)",
    re.IGNORECASE,
)


def memory_prefix(content: str):
    text = re.sub(r"^jarvis[, ]+", "", content.strip(), flags=re.IGNORECASE)
    return MEMORY.match(text)


TOMORROW = re.compile(
    r"(?:remind me tomorrow at|rappelle[- ]moi demain [àa]|fekker[ -]?ni ghda m3a) "
    r"(\d{1,2}):(\d\d) (?:to |de |d’|d')?(.+)",
    re.IGNORECASE,
)
DELAY = re.compile(
    r"remind me in ([1-9]\d{0,4}) (seconds?|minutes?|hours?) (?:to )?(.+)", re.IGNORECASE
)


def parse_owner(content: str, now: datetime) -> Command:
    text = re.sub(r"^jarvis[, ]+", "", content.strip(), flags=re.IGNORECASE)
    normalized = text.casefold().rstrip(" ?").replace("’", "'")
    if match := MEMORY.match(text):
        details = text[match.end() :].strip()
        if match[1].casefold() in ("recall", "retrouve", "/recall"):
            return Recall(skill="memory.find", query=details)
        subject, sep, value = details.partition(":")
        return MemoryDraft(
            skill="memory.propose",
            subject=subject.strip() if sep else "Note",
            value=value.strip() if sep else details,
        )
    if normalized in ("system status", "état du système", "vps mazal khdam", "status"):
        return Status(skill="system.status")
    if normalized in (
        "chno 3ndi lyoma",
        "شنو عندي اليوم",
        "what's on today",
        "what do i have today",
        "today",
        "aujourd'hui",
    ):
        return ListTasks(skill="task.list", today=True)
    if normalized in ("list tasks", "/tasks", "mes tâches", "tasks"):
        return ListTasks(skill="task.list")
    if text.startswith("/remind "):
        args = json.loads(text[8:])
        if not isinstance(args, dict):
            raise ValueError("Expected an object")
        return authorize("task.create", args)
    if match := DELAY.fullmatch(text):
        count, unit, title = match.groups()
        seconds = int(count) * {"s": 1, "m": 60, "h": 3600}[unit[0].lower()]
        due = datetime.fromtimestamp(now.timestamp() + seconds, now.tzinfo).isoformat(
            timespec="seconds"
        )
        return Reminder(skill="task.create", title=title, due=due)
    if match := TOMORROW.fullmatch(text):
        hour, minute, title = match.groups()
        due = f"{now.date() + timedelta(days=1)}T{int(hour):02d}:{minute}"
        return Reminder(skill="task.create", title=title, due=due)
    return Help(skill="help")


class Provider(Protocol):
    def respond(self, content: str, now: datetime) -> str: ...


class MockProvider:
    def respond(self, content: str, now: datetime) -> str:
        return parse_owner(content, now).model_dump_json()


def execute(db: sqlite3.Connection, command: Command, zone: str, now: datetime) -> str:
    if isinstance(command, Status):
        from jarvis.devices import list_devices

        seen = db.execute("SELECT last_seen FROM worker_status").fetchone()
        worker = "No worker heartbeat yet."
        if seen:
            latest = datetime.fromtimestamp(seen[0], now.tzinfo)
            state = "online" if 0 <= now.timestamp() - seen[0] < 15 else "unconfirmed"
            worker = f"Worker {state}. Last seen {latest:%d %b %H:%M:%S} ({zone})."
        paired = [d for d in list_devices() if d["state"] == "paired"]
        connected = sum(d["online"] for d in paired)
        jobs = "paused" if is_paused(db) else "enabled"
        return f"Local API online. Jobs {jobs}. {worker} Devices online {connected}/{len(paired)}. Remote VPS status unavailable."
    if isinstance(command, (MemoryDraft, Recall)):
        raise TypeError("Memory requests need a private preview.")
    if isinstance(command, Help):
        return HELP
    if isinstance(command, ListTasks):
        sql = "SELECT title,due FROM tasks WHERE status='pending'"
        params: tuple = ()
        if command.today:
            start = now.replace(hour=0, minute=0, second=0, microsecond=0)
            sql += " AND due>=? AND due<?"
            params = (start.timestamp(), (start + timedelta(days=1)).timestamp())
        tasks = db.execute(sql + " ORDER BY due LIMIT 10", params)
        lines = [
            f"{datetime.fromtimestamp(t['due'], now.tzinfo):%d %b %H:%M} · {t['title']}"
            for t in tasks
        ]
        return f"Local reminders ({zone}, up to 10). Calendar is disconnected.\n" + (
            "\n".join(lines) or "No matching reminders."
        )
    check_private(command.title)
    due = timestamp(command.due, zone)
    local = datetime.fromtimestamp(due, now.tzinfo)
    key = insert_task(db, command.title, due, zone)
    event(db, "action.succeeded", key)
    return f"Reminder created for {local:%d %b %Y at %H:%M:%S} ({zone}) · {command.title}"


def converse(content: str, zone: str = "UTC", provider: Provider | None = None) -> dict:
    with connect() as db:
        return respond(db, content, zone, provider)


def respond(
    db: sqlite3.Connection, content: str, zone: str, provider: Provider | None = None
) -> dict:
    conversation = uid()
    now = datetime.now(ZoneInfo(zone))
    private = memory_prefix(content) is not None
    # Drafts and lookups never leave this process via a provider.
    provider = MockProvider() if private else provider or MockProvider()
    try:
        intent = Intent.model_validate_json(provider.respond(content, now)).root
        if intent != parse_owner(content, now):
            raise ValueError("Command does not match owner input")
        if isinstance(intent, (MemoryDraft, Recall)):
            if isinstance(intent, MemoryDraft):
                check_private(intent.subject, intent.value)
            else:
                check_private(intent.query)
            event(db, intent.skill, conversation)
            return {
                "id": conversation,
                "provider": "mock",
                "memory": intent.model_dump(),
                "content": "Use Memory on the local dashboard. No changes were saved.",
            }
        result = execute(db, intent, zone, now)
    except (ValueError, TypeError, OverflowError, RecursionError):
        event(db, "action.denied", conversation)
        if private:
            return {
                "id": conversation,
                "provider": "mock",
                "content": "Invalid memory request. Nothing was saved.",
                "invalid_memory": True,
            }
        result = INVALID
    for role, text in [("user", content), ("assistant", result)]:
        db.execute(
            "INSERT INTO messages VALUES(?,?,?,?,?)",
            (uid(), conversation, role, text, time.time()),
        )
    event(db, "response.complete", conversation)
    return {"id": conversation, "content": result, "provider": "mock"}
