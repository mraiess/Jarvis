"""One-use Telegram decisions for an exact reminder in the owner's private chat."""

import hashlib
import json
import re
import secrets
import sqlite3
import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from jarvis.core import insert_task, timestamp
from jarvis.db import event, is_paused

if TYPE_CHECKING:
    from jarvis.telegram import Config


@dataclass(frozen=True)
class Preview:
    text: str = field(repr=False)
    occurrence: str
    allow: str = field(repr=False)
    deny: str = field(repr=False)

    def keyboard(self) -> dict:
        return {
            "inline_keyboard": [
                [
                    {"text": "Send once", "callback_data": self.allow},
                    {"text": "Keep local", "callback_data": self.deny},
                ]
            ]
        }


@dataclass(frozen=True)
class Reminder(Preview):
    def keyboard(self):
        return {
            "inline_keyboard": [
                [
                    {"text": "Done", "callback_data": self.allow},
                    {"text": "Snooze 20m on desktop", "callback_data": self.deny},
                ]
            ]
        }


@dataclass(frozen=True)
class Answer:
    query_id: str = field(repr=False)
    text: str


def digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def consent(config: "Config", key: str, due: float, title: str) -> str:
    values = [config.scope, key, due, title, config.timezone, config.quiet_start, config.quiet_end]
    return digest(json.dumps(values))


def schedule(db: sqlite3.Connection, config: "Config", text: str) -> str | Preview:
    if not config.reminders:
        return "Telegram reminders are disabled. No reminder was created."
    try:
        _, date, title = text.split(maxsplit=2)
        if (
            not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}", date)
            or len(title) > 300
            or not title.isprintable()
        ):
            raise ValueError()
        due = timestamp(date, config.timezone)
        now = time.time()
        if due <= now:
            raise ValueError()
    except ValueError:
        return "Use /notify YYYY-MM-DDTHH:MM Title with a future, unambiguous local time."
    key = insert_task(db, title, due, config.timezone)
    return offer(db, config, key, title, due, date)


def offer(db, config, key, title, due, date):
    now = time.time()
    occurrence = db.execute(
        "SELECT id FROM occurrences WHERE task_id=? AND due=?", (key, due)
    ).fetchone()[0]
    if db.execute(
        "SELECT 1 FROM bot_notifications WHERE occurrence_id=?", (occurrence,)
    ).fetchone():
        return "Already reviewed or requested."
    preview = Preview(
        f"Local reminder scheduled for {date} ({config.timezone}).\n"
        f"Also send this once to this private chat?\nReminder · {title}\n"
        f"Quiet hours {config.quiet_start:02}:00–{config.quiet_end:02}:00. "
        "Delivery expires 24 hours after the due time. Decide within 5 minutes and before it is due.\n"
        f"Cancel both with /cancel {key}",
        occurrence,
        secrets.token_urlsafe(24),
        secrets.token_urlsafe(24),
    )
    db.execute(
        "INSERT INTO bot_notifications VALUES(?,?,?,'review',?,NULL)",
        (occurrence, config.scope, consent(config, occurrence, due, title), min(now + 300, due)),
    )
    db.execute(
        "INSERT INTO bot_reviews VALUES(?,?,?,?,NULL)",
        (occurrence, digest(preview.text), digest(preview.allow), digest(preview.deny)),
    )
    event(db, "telegram.review", occurrence)
    return preview


def decide(db: sqlite3.Connection, query: object, config: "Config") -> Answer | None:
    if not config.reminders or not isinstance(query, dict) or "inline_message_id" in query:
        return None
    sender, message = query.get("from"), query.get("message")
    if not isinstance(sender, dict) or not isinstance(message, dict):
        return None
    room, bot = message.get("chat"), message.get("from")
    if not isinstance(room, dict) or not isinstance(bot, dict):
        return None
    if (
        sender.get("is_bot") is not False
        or room.get("type") != "private"
        or not all(type(i) is int and i == config.owner for i in (sender.get("id"), room.get("id")))
        or bot.get("is_bot") is not True
        or type(bot.get("id")) is not int
        or str(bot.get("id")) != config.token.split(":")[0]
    ):
        return None
    mid, text = message.get("message_id"), message.get("text")
    data, key = query.get("data"), query.get("id")
    if (
        type(mid) is not int
        or not 0 < mid < 2**63
        or not isinstance(text, str)
        or not isinstance(data, str)
        or not re.fullmatch(r"[a-zA-Z0-9_-]{32}", data)
        or not isinstance(key, str)
        or not 0 < len(key) <= 128
    ):
        return None
    from jarvis.daily import acknowledge

    action = db.execute(
        """SELECT p.*,t.title FROM phone_actions p JOIN bot_notifications b ON b.occurrence_id=p.occurrence
        JOIN occurrences o ON p.occurrence=o.id JOIN tasks t ON t.id=o.task_id
        WHERE b.scope=? AND b.message_id=? AND b.status='confirmed' AND p.expires>?
        AND (p.done_hash=? OR p.snooze_hash=?)""",
        (config.scope, mid, time.time(), digest(data), digest(data)),
    ).fetchone()
    if action and text == "Reminder · " + action["title"]:
        done = digest(data) == action["done_hash"]
        if acknowledge(db, action["occurrence"], "done" if done else "snooze", action["revision"]):
            return Answer(key, "Done." if done else "Snoozed on desktop for 20 minutes.")
    row = db.execute(
        """SELECT r.*,b.consent,o.due,t.title FROM bot_reviews r
        JOIN bot_notifications b USING(occurrence_id)
        JOIN occurrences o ON o.id=b.occurrence_id JOIN tasks t ON t.id=o.task_id
        WHERE b.scope=? AND r.preview_id=? AND b.status='review' AND b.expires>?
        AND t.status='pending' AND t.due=o.due AND t.timezone=? AND r.preview_hash=?""",
        (config.scope, mid, time.time(), config.timezone, digest(text)),
    ).fetchone()
    unavailable = Answer(key, "No change. This request is invalid or no longer available.")
    if not row or is_paused(db):
        return unavailable
    occurrence = row["occurrence_id"]
    token = digest(data)
    if token == row["deny_hash"]:
        db.execute(
            "UPDATE bot_notifications SET status='revoked' WHERE occurrence_id=?", (occurrence,)
        )
        event(db, "telegram.revoked", occurrence)
        return Answer(key, "Kept local. No Telegram reminder will be sent.")
    if token != row["allow_hash"] or row["consent"] != consent(
        config, occurrence, row["due"], row["title"]
    ):
        return unavailable
    db.execute(
        "UPDATE bot_notifications SET status='pending',expires=? WHERE occurrence_id=?",
        (row["due"] + 86400, occurrence),
    )
    event(db, "telegram.scheduled", occurrence)
    return Answer(key, "One private Telegram reminder scheduled.")
