"""Private owner command channel. No polling unless invoked with explicit opt-in."""

import argparse
import hashlib
import logging
import os
import re
import sqlite3
import time
from dataclasses import dataclass, field
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx2
from dotenv import load_dotenv
from fastapi import HTTPException

from jarvis.brain import respond
from jarvis.core import cancel_task, set_paused
from jarvis.db import connect, event, is_paused, migrate
from jarvis.privacy import check_private

HELP = (
    "Local mock mode. Use /tasks, /status, /pause, /resume, /cancel TASK_ID or "
    "“Remind me in 5 minutes to stretch”. Due reminders appear in the dashboard only."
)


@dataclass(frozen=True)
class Config:
    owner: int = field(repr=False)
    token: str = field(repr=False)
    timezone: str = "Africa/Casablanca"

    def __post_init__(self):
        if (
            type(self.owner) is not int
            or not 0 < self.owner < 2**52
            or not re.fullmatch(r"[1-9][0-9]{4,15}:[A-Za-z0-9_-]{25,100}", self.token)
        ):
            raise ValueError("Invalid bot configuration")
        ZoneInfo(self.timezone)

    @property
    def scope(self) -> str:
        # Token rotation must not replay owner updates.
        public_id = self.token.split(":", 1)[0]
        return hashlib.sha256(f"{public_id}/{self.owner}".encode()).hexdigest()


def extract(update: dict, owner: int, now: float) -> str | None:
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
    text = message.get("text")
    if not isinstance(text, str) or not 0 < len(text.strip()) <= 4000:
        return None
    return text.strip()


def command(db: sqlite3.Connection, text: str, config: Config) -> str:
    if text in ("/help", "/start"):
        return HELP
    if text == "/status":
        return "Jobs paused." if is_paused(db) else "Local mock mode. Jobs enabled."
    if text in {"/pause", "/resume"}:
        set_paused(db, text == "/pause")
        return "Jobs paused. Pending approvals cancelled." if text == "/pause" else "Jobs resumed."
    if is_paused(db):
        return "Jobs paused. Use /resume before requesting actions."
    if text.startswith("/cancel "):
        key = text.removeprefix("/cancel ").strip()
        return "Cancelled." if cancel_task(db, key) else "No matching pending reminder."
    if text == "/tasks":
        result = db.execute(
            "SELECT id,title FROM tasks WHERE status='pending' ORDER BY due LIMIT 8"
        )
        return "\n".join(f"{t['title']}\n{t['id']}" for t in result) or "No pending reminders."
    return respond(db, text, config.timezone)["content"]


def accept(update: dict, config: Config) -> str | None:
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
        if text is None:
            return None
        try:
            check_private(text)
            reply = command(db, text, config)
            check_private(reply)
        except HTTPException:
            reply = "Sensitive or invalid input. Review the local dashboard."
        # Crash after commit has an uncertain send outcome. Never replay automatically.
        db.execute(
            "UPDATE bot_updates SET status='unknown' WHERE scope=? AND update_id=?",
            (config.scope, key),
        )
        event(db, "telegram.accepted", str(key))
        return reply[:4000]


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
    params: dict = {"timeout": 20, "limit": 20, "allowed_updates": ["message"]}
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
        result = call(
            client,
            config,
            "sendMessage",
            {
                "chat_id": config.owner,
                "text": reply,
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
            or room.get("id") != config.owner
            or room.get("type") != "private"
        ):
            raise BotUnavailable()
        with connect() as db:
            db.execute(
                "UPDATE bot_updates SET status='confirmed' WHERE scope=? AND update_id=?",
                (config.scope, key),
            )
            event(db, "telegram.reply_confirmed", str(key))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--poll-and-reply",
        action="store_true",
        help="Authorize polling and sending replies to my private owner chat until stopped.",
    )
    args = parser.parse_args()
    logging.disable(logging.CRITICAL)
    load_dotenv(".env.telegram", interpolate=False)
    try:
        config = Config(
            int(os.getenv("TELEGRAM_OWNER_ID", "")),
            os.getenv("TELEGRAM_BOT_TOKEN", ""),
            os.getenv("TELEGRAM_TIMEZONE", "Africa/Casablanca"),
        )
    except (ValueError, ZoneInfoNotFoundError, OSError):
        raise SystemExit(
            "Owner ID, bot token or timezone missing or invalid. No connection made."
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
