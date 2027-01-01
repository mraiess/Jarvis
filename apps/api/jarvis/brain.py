"""Deterministic local provider. No network or shell access."""

import json
import time
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field

from jarvis.core import create_task, uid
from jarvis.db import connect, event
from jarvis.policy import authorize


class ReminderIntent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    skill: str
    title: str = Field(min_length=1, max_length=300)
    due: str


class Provider(Protocol):
    def respond(self, content: str) -> str: ...


class MockProvider:
    def respond(self, content: str) -> str:
        if content.startswith("/remind "):
            return json.dumps({"skill": "task.create", **json.loads(content[8:])})
        return 'Mock mode. Use /remind {"title":"Check applications","due":"2030-01-01T09:00:00Z"} to create a reminder.'


def execute(raw: str) -> str:
    intent = ReminderIntent.model_validate_json(raw)
    if intent.skill != "task.create":
        raise ValueError("Unknown skill")
    from jarvis.core import timestamp

    authorize(intent.skill, {"title": intent.title, "due": intent.due})
    due = timestamp(intent.due, "UTC")
    key = create_task(intent.title, due, "UTC")
    with connect() as db:
        event(db, "action.succeeded", key)
    return f"Reminder created ({key})."


def converse(content: str) -> dict:
    conversation = uid()
    provider: Provider = MockProvider()
    try:
        result = provider.respond(content)
        if content.startswith("/remind "):
            result = execute(result)
    except (ValueError, TypeError):
        result = "Invalid reminder. Supply a title and ISO date with timezone."
    with connect() as db:
        for role, text in [("user", content), ("assistant", result)]:
            db.execute(
                "INSERT INTO messages VALUES(?,?,?,?,?)",
                (uid(), conversation, role, text, time.time()),
            )
        event(db, "response.complete", conversation)
    return {"id": conversation, "content": result, "provider": "mock"}
