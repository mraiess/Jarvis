"""Private owner command channel. No polling unless invoked with explicit opt-in."""

import argparse
import hashlib
import logging
import os
import re
import secrets
import shutil
import sqlite3
import time
from dataclasses import dataclass, field
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx2
from fastapi import HTTPException

from jarvis import voice
from jarvis.brain import respond
from jarvis.configure import load_private
from jarvis.core import cancel_task, revoke_notifications, set_paused
from jarvis.db import connect, event, is_paused, migrate, paused
from jarvis.privacy import check_private
from jarvis.telegram_review import (
    Answer,
    Preview,
    Reminder,
    consent,
    decide,
    digest,
    offer,
    schedule,
)

HELP = (
    "Local mock mode. Use /tasks, /status, /pause, /resume, /cancel TASK_ID or "
    "“Remind me in 5 minutes to stretch”. Ordinary reminders appear in the dashboard only."
)


@dataclass(frozen=True)
class Config:
    owner: int = field(repr=False)
    token: str = field(repr=False)
    timezone: str = "Africa/Casablanca"
    reminders: bool = False
    quiet_start: int = 22
    quiet_end: int = 7
    voice_queries: bool = False

    def __post_init__(self):
        if (
            type(self.owner) is not int
            or not 0 < self.owner < 2**52
            or not re.fullmatch(r"[1-9][0-9]{4,15}:[A-Za-z0-9_-]{25,100}", self.token)
        ):
            raise ValueError("Invalid bot configuration")
        if (
            not 0 <= self.quiet_start <= 23
            or not 0 <= self.quiet_end <= 23
            or self.quiet_start == self.quiet_end
        ):
            raise ValueError("Invalid quiet hours")
        ZoneInfo(self.timezone)

    @property
    def scope(self) -> str:
        # Token rotation must not replay owner updates.
        public_id = self.token.split(":", 1)[0]
        return hashlib.sha256(f"{public_id}/{self.owner}".encode()).hexdigest()


def extract(update: dict, owner: int, now: float) -> str | voice.Note | None:
    message = update.get("message")
    if not isinstance(message, dict):
        return None
    if any(
        k in message
        for k in (
            "sender_chat",
            "via_bot",
            "forward_origin",
            "forward_date",
            "business_connection_id",
            "is_automatic_forward",
        )
    ):
        return None
    sender, room = message.get("from"), message.get("chat")
    if not isinstance(sender, dict) or not isinstance(room, dict):
        return None
    if sender.get("is_bot") is not False or room.get("type") != "private":
        return None
    if not all(type(i) is int and i == owner for i in (sender.get("id"), room.get("id"))):
        return None
    date = message.get("date")
    if type(date) is not int or not -30 <= now - date <= 300:
        return None
    if "voice" in message:
        if "text" in message or "caption" in message:
            return None
        return voice.parse(message["voice"])
    text = message.get("text")
    if not isinstance(text, str) or not 0 < len(text.strip()) <= 4000:
        return None
    return text.strip()


def command(db: sqlite3.Connection, text: str, config: Config) -> str | Preview:
    if text in ("/help", "/start"):
        info = (
            "Scheduler commands · /tasks, /status, /pause, /resume, /cancel TASK_ID. PC memory unavailable."
            if os.getenv("JARVIS_ROLE") == "coordinator"
            else HELP
        )
        if config.reminders:
            info += " For one Telegram reminder, use /notify YYYY-MM-DDTHH:MM Title or /deliver TASK_ID. Request a single count with /brief 08-10."
        if config.voice_queries:
            info += " " + voice.GUIDE
        return info
    if text == "/status" and os.getenv("JARVIS_ROLE") == "coordinator":
        return (
            "Jobs paused." if is_paused(db) else "Scheduler jobs enabled."
        ) + " PC memory unavailable on this server."
    if text == "/status":
        return "Jobs paused." if is_paused(db) else "Local mock mode. Jobs enabled."
    if text in {"/pause", "/resume"}:
        set_paused(db, text == "/pause")
        return "Jobs paused. Pending approvals cancelled." if text == "/pause" else "Jobs resumed."
    if is_paused(db):
        return "Jobs paused. Use /resume before requesting actions."
    if text.startswith("/deliver ") and config.reminders:
        item = db.execute(
            """SELECT * FROM tasks WHERE id=? AND status='pending' AND due>? AND timezone=? AND interval_seconds IS NULL""",
            (text[9:].strip(), time.time(), config.timezone),
        ).fetchone()
        if not item:
            return "Select a future one-time task in the bot time zone."
        date = datetime.fromtimestamp(item["due"], ZoneInfo(config.timezone)).isoformat()
        return offer(db, config, item["id"], item["title"], item["due"], date)
    if text.startswith("/brief ") and config.reminders:
        if text == "/brief cancel":
            db.execute("DELETE FROM briefs WHERE scope=? AND state='pending'", (config.scope,))
            return "Pending brief cancelled."
        if not re.fullmatch(r"/brief [0-9]{2}-[0-9]{2}", text):
            return "Use /brief 08-10."
        start, end = map(int, text[7:].split("-"))
        if not 0 <= start < end <= 24:
            return "Choose a daytime window."
        db.execute(
            "INSERT OR REPLACE INTO briefs VALUES(?,?,?,?,?,'pending')",
            (config.scope, config.timezone, start, end, time.time() + 86400),
        )
        return f"One task count summary requested between {start} and {end} ({config.timezone}) within 24h. Quiet hours apply. /brief cancel"
    if text.startswith("/notify "):
        return schedule(db, config, text)
    if text.startswith("/cancel "):
        key = text.removeprefix("/cancel ").strip()
        if cancel_task(db, key):
            return "Cancelled."
        if revoke_notifications(db, key, scope=config.scope):
            return "Pending Telegram send revoked. Local delivery history is unchanged."
        return "No matching pending reminder."
    if text == "/tasks":
        result = db.execute(
            """SELECT t.id,t.title,t.status FROM tasks t
            WHERE t.status='pending' OR EXISTS (
                SELECT 1 FROM occurrences o JOIN bot_notifications b ON b.occurrence_id=o.id
                WHERE o.task_id=t.id AND b.status='pending' AND b.scope=? AND b.expires>?
            ) ORDER BY t.due LIMIT 8""",
            (config.scope, time.time()),
        )
        lines = []
        for task in result:
            label = "Telegram pending · " if task["status"] != "pending" else ""
            lines.append(f"{label}{task['title']}\n{task['id']}")
        return "\n".join(lines) or "No pending reminders."
    if os.getenv("JARVIS_ROLE") == "coordinator":
        return "PC memory is unavailable here. Use /notify, /tasks or /status on this scheduler."
    return respond(db, text, config.timezone)["content"]


def accept(update: dict, config: Config) -> str | Preview | Answer | voice.Note | None:
    """Deduplicate and apply the local command together, before attempting a reply."""
    key = update.get("update_id")
    if type(key) is not int or not 0 <= key < 2**63 - 1:
        raise ValueError("Invalid update identifier")
    now = time.time()
    text = extract(update, config.owner, now)
    with connect() as db:
        if not db.execute(
            "INSERT OR IGNORE INTO bot_updates VALUES(?,?,?,'ignored')", (config.scope, key, now)
        ).rowcount:
            return None
        reply: str | Preview | Answer | voice.Note
        if "callback_query" in update:
            if "message" in update:
                return None
            answer = decide(db, update["callback_query"], config)
            if not answer:
                return None
            reply = answer
        elif isinstance(text, voice.Note):
            if not config.voice_queries or is_paused(db):
                return None
            reply = text
        elif text is not None:
            try:
                check_private(text)
                reply = command(db, text, config)
                if isinstance(reply, str):
                    check_private(reply)
                    reply = reply[:4000]
            except HTTPException:
                reply = "Sensitive or invalid input. Review the local dashboard."
        else:
            return None
        # Crash after commit has an uncertain send outcome. Never replay automatically.
        db.execute(
            "UPDATE bot_updates SET status='unknown' WHERE scope=? AND update_id=?",
            (config.scope, key),
        )
        event(db, "telegram.accepted", str(key))
        return reply


def cursor(config: Config) -> int | None:
    # Telegram can assign a random new identifier after a week of inactivity.
    with connect() as db:
        last = db.execute(
            "SELECT max(update_id) FROM bot_updates WHERE scope=? AND received>?",
            (config.scope, time.time() - 6 * 86400),
        ).fetchone()[0]
    return last + 1 if last is not None else None


class BotUnavailable(Exception):
    """Safe to report. Never include the request URL or Telegram payload."""


def call(client: httpx2.Client, config: Config, method: str, body: dict):
    try:
        response = client.post(
            "https://api.telegram.org/bot" + config.token + "/" + method, json=body
        )
        data = response.json()
    except (httpx2.HTTPError, ValueError):
        raise BotUnavailable() from None
    if response.status_code != 200 or not isinstance(data, dict) or data.get("ok") is not True:
        raise BotUnavailable()
    return data.get("result")


def poll_once(client: httpx2.Client, config: Config) -> None:
    params: dict = {
        "timeout": 5 if config.reminders else 20,
        "limit": 20,
        "allowed_updates": ["message", "callback_query"] if config.reminders else ["message"],
    }
    offset = cursor(config)
    if offset is not None:
        params["offset"] = offset
    batch = call(client, config, "getUpdates", params)
    if not isinstance(batch, list):
        raise BotUnavailable()
    for update in batch:
        if not isinstance(update, dict):
            raise BotUnavailable()
        reply = accept(update, config)
        if not reply:
            continue
        key = update["update_id"]
        if isinstance(reply, voice.Note):
            if paused():
                reply = voice.STOPPED
            else:
                try:
                    info = call(client, config, "getFile", {"file_id": reply.file_id})
                    reply = voice.answer(client, config.token, reply, info)
                except BotUnavailable:
                    reply = voice.UNAVAILABLE
        if isinstance(reply, Answer):
            body = {"callback_query_id": reply.query_id, "text": reply.text}
            if call(client, config, "answerCallbackQuery", body) is not True:
                raise BotUnavailable()
        else:
            mid = send_owner(client, config, reply)
        with connect() as db:
            if isinstance(reply, Preview):
                db.execute(
                    "UPDATE bot_reviews SET preview_id=? WHERE occurrence_id=?",
                    (mid, reply.occurrence),
                )
            db.execute(
                "UPDATE bot_updates SET status='confirmed' WHERE scope=? AND update_id=?",
                (config.scope, key),
            )
            event(db, "telegram.reply_confirmed", str(key))

    with connect() as db:
        db.execute(
            "INSERT OR REPLACE INTO bot_status VALUES(1,?,?,?)",
            (time.time(), config.reminders, config.voice_queries),
        )
    if config.reminders:
        deliver_one(client, config)
        deliver_brief(client, config)


def send_owner(client: httpx2.Client, config: Config, content: str | Preview) -> int:
    result = call(
        client,
        config,
        "sendMessage",
        {
            "chat_id": config.owner,
            "text": content.text if isinstance(content, Preview) else content,
            **({"reply_markup": content.keyboard()} if isinstance(content, Preview) else {}),
            "link_preview_options": {"is_disabled": True},
            "protect_content": True,
        },
    )
    if (
        not isinstance(result, dict)
        or type(result.get("message_id")) is not int
        or result["message_id"] <= 0
    ):
        raise BotUnavailable()
    room = result.get("chat")
    if (
        not isinstance(room, dict)
        or type(room.get("id")) is not int
        or room.get("id") != config.owner
        or room.get("type") != "private"
    ):
        raise BotUnavailable()
    return result["message_id"]


def deliver_one(client: httpx2.Client, config: Config) -> bool:
    if not config.reminders:
        return False
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        now = time.time()
        hour = datetime.fromtimestamp(now, ZoneInfo(config.timezone)).hour
        if (
            is_paused(db)
            or (hour - config.quiet_start) % 24 < (config.quiet_end - config.quiet_start) % 24
        ):
            return False
        row = db.execute(
            """SELECT b.*,o.due,t.title,a.revision FROM bot_notifications b
            JOIN occurrences o ON o.id=b.occurrence_id JOIN tasks t ON t.id=o.task_id
            JOIN deliveries d ON d.occurrence_id=o.id JOIN alerts a ON a.occurrence=o.id
            WHERE b.scope=? AND b.status='pending' AND b.expires>? AND o.due<=?
            AND a.state='open' AND a.revision=0 AND o.status='delivered' AND t.status='completed'
            ORDER BY o.due LIMIT 1""",
            (config.scope, now, now),
        ).fetchone()
        if not row:
            return False
        occurrence = row["occurrence_id"]
        if row["consent"] != consent(config, occurrence, row["due"], row["title"]):
            db.execute(
                "UPDATE bot_notifications SET status='revoked' WHERE occurrence_id=?", (occurrence,)
            )
            event(db, "telegram.revoked", occurrence)
            return False
        db.execute(
            "UPDATE bot_notifications SET status='unknown' WHERE occurrence_id=?", (occurrence,)
        )
        event(db, "telegram.attempted", occurrence)
    # Once dispatch starts, an interrupted attempt must be checked manually.
    try:
        reminder = Reminder(
            "Reminder · " + row["title"],
            occurrence,
            secrets.token_urlsafe(24),
            secrets.token_urlsafe(24),
        )
        message_id = send_owner(client, config, reminder)
    except BotUnavailable:
        with connect() as db:
            event(db, "telegram.unknown", occurrence)
        raise
    with connect() as db:
        db.execute(
            "UPDATE bot_notifications SET status='confirmed',message_id=? WHERE occurrence_id=?",
            (message_id, occurrence),
        )
        if not is_paused(db):
            db.execute(
                "INSERT INTO phone_actions VALUES(?,?,?,?,?)",
                (
                    occurrence,
                    row["revision"],
                    digest(reminder.allow),
                    digest(reminder.deny),
                    time.time() + 86400,
                ),
            )
        event(db, "telegram.confirmed", occurrence)
    return True


def deliver_brief(client, config):
    if not config.reminders:
        return False
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        now = time.time()
        local = datetime.fromtimestamp(now, ZoneInfo(config.timezone))
        hour = local.hour
        if (
            is_paused(db)
            or (hour - config.quiet_start) % 24 < (config.quiet_end - config.quiet_start) % 24
        ):
            return False
        if not db.execute(
            """UPDATE briefs SET state='unknown' WHERE scope=? AND zone=? AND state='pending' AND
            expires>? AND start<=? AND end>?""",
            (config.scope, config.timezone, now, hour, hour),
        ).rowcount:
            return False
        count = db.execute(
            "SELECT count(*) FROM tasks WHERE status='pending' AND due<=?",
            (local.replace(hour=23, minute=59, second=59, microsecond=999999).timestamp(),),
        ).fetchone()[0]
        event(db, "brief.unknown", "system")
    send_owner(
        client,
        config,
        f"Tasks on this scheduler · {count} pending through today ({config.timezone}). PC memory excluded. Calendar and repository disconnected.",
    )
    with connect() as db:
        db.execute(
            "UPDATE briefs SET state='confirmed' WHERE scope=? AND state='unknown'", (config.scope,)
        )
        event(db, "brief.confirmed", "system")
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--poll-and-reply",
        action="store_true",
        help="Authorize polling and sending replies to my private owner chat until stopped.",
    )
    parser.add_argument(
        "--allow-reminders",
        action="store_true",
        help="Enable owner-requested /notify reminders with --poll-and-reply.",
    )
    parser.add_argument(
        "--allow-voice-queries",
        action="store_true",
        help="Allow downloading short owner voice notes for offline English status queries.",
    )
    args = parser.parse_args()
    logging.disable(logging.CRITICAL)
    load_private("telegram")
    try:
        config = Config(
            int(os.getenv("TELEGRAM_OWNER_ID", "")),
            os.getenv("TELEGRAM_BOT_TOKEN", ""),
            os.getenv("TELEGRAM_TIMEZONE", "Africa/Casablanca"),
            args.allow_reminders,
            int(os.getenv("TELEGRAM_QUIET_START", "22")),
            int(os.getenv("TELEGRAM_QUIET_END", "7")),
            args.allow_voice_queries,
        )
    except (ValueError, ZoneInfoNotFoundError, OSError):
        raise SystemExit(
            "Owner ID, bot token or timezone missing or invalid. No connection made."
        ) from None
    if config.voice_queries:
        try:
            if not shutil.which("ffmpeg"):
                raise OSError()
            voice.decoder()
        except (ImportError, ValueError, RuntimeError, OSError):
            raise SystemExit(
                "Voice requires FFmpeg and the voice extra. No connection made."
            ) from None
    if not args.poll_and_reply:
        print("Local configuration check passed. Bot remains disconnected.")
        return
    os.umask(0o077)
    migrate()
    try:
        with httpx2.Client(timeout=30, trust_env=False, follow_redirects=False) as client:
            while True:
                poll_once(client, config)
    except KeyboardInterrupt:
        pass
    except (BotUnavailable, ValueError, sqlite3.Error):
        raise SystemExit(
            "Bot stopped. Check local activity before restarting. Uncertain replies are not retried."
        ) from None


if __name__ == "__main__":
    main()
