"""Local command grammar and deterministic adapter. No network or shell access."""

import json
import re
import sqlite3
import time
from datetime import datetime, timedelta
from typing import Protocol
from zoneinfo import ZoneInfo

from jarvis.core import insert_task, timestamp, uid
from jarvis.db import connect, event
from jarvis.policy import Command, Help, Intent, ListTasks, Reminder, authorize
from jarvis.privacy import check_private

HELP = (
    "I’m running locally in mock mode. Try “What’s on today?”, “List tasks” or "
    "“Remind me tomorrow at 09:00 to check applications”."
)
INVALID = "I couldn’t verify a reminder. Try “Remind me in 5 minutes to stretch” or use Tasks for an exact time."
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
    provider = provider or MockProvider()
    try:
        intent = Intent.model_validate_json(provider.respond(content, now)).root
        if intent != parse_owner(content, now):
            raise ValueError("Command does not match owner input")
        result = execute(db, intent, zone, now)
    except (ValueError, TypeError, OverflowError, RecursionError):
        event(db, "action.denied", conversation)
        result = INVALID
    for role, text in [("user", content), ("assistant", result)]:
        db.execute(
            "INSERT INTO messages VALUES(?,?,?,?,?)",
            (uid(), conversation, role, text, time.time()),
        )
    event(db, "response.complete", conversation)
    return {"id": conversation, "content": result, "provider": "mock"}
