"""Conservative local limits. No credentials, prompts or user content in the ledger."""

import os
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from jarvis.db import connect, event, is_paused

PACIFIC = ZoneInfo("America/Los_Angeles")
PROBE_RESERVATION = 256


class LimitReached(Exception):
    """A safe local reason, suitable for the CLI."""


def day_start(now: float) -> float:
    return (
        datetime.fromtimestamp(now, PACIFIC)
        .replace(hour=0, minute=0, second=0, microsecond=0)
        .timestamp()
    )


def setting(name: str, default: int, maximum: int) -> int:
    try:
        value = int(os.getenv(name, str(default)))
        if not 1 <= value <= maximum:
            raise ValueError()
        return value
    except ValueError:
        raise LimitReached("invalid_local_budget") from None


def reserve(
    model: str,
    now: float | None = None,
    *,
    budget: int = PROBE_RESERVATION,
    limits: tuple[int, int, int] | None = None,
) -> int:
    """Reserve before any network request. A crash still consumes the attempt."""
    per_minute = setting("GEMINI_PROBE_RPM", 1, 5)
    per_day = setting("GEMINI_PROBE_RPD", 5, 25)
    tokens = setting("GEMINI_PROBE_TPM", 512, 2048)
    if limits:
        per_minute, per_day, tokens = limits
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        if is_paused(db):
            raise LimitReached("system_paused")
        now = time.time() if now is None else now
        cutoff = now - 60
        day = day_start(now)
        active = db.execute(
            """SELECT max(cooldown_until),count(*) FILTER (WHERE started>=?),
                count(*) FILTER (WHERE started>?),
                coalesce(sum(max(reserved_tokens,coalesce(reported_tokens,0))) FILTER (WHERE started>?),0)
            FROM model_attempts WHERE model=? AND started>=?""",
            (day, cutoff, cutoff, model, min(day, now - 3600)),
        ).fetchone()
        if active[0] and active[0] > now:
            raise LimitReached("provider_cooldown")
        if active[1] >= per_day:
            raise LimitReached("local_daily_limit")
        if active[2] >= per_minute or active[3] + budget > tokens:
            raise LimitReached("local_minute_limit")
        key = db.execute(
            """INSERT INTO model_attempts(model,started,reserved_tokens) VALUES(?,?,?) RETURNING id""",
            (model, now, budget),
        ).fetchone()[0]
        event(db, "probe.started", str(key))
        return key


def record(
    key: int, status: str, latency: int, reported: int | None = None, now: float | None = None
) -> None:
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        now = time.time() if now is None else now
        cooldown = None
        if status == "quota_exhausted":
            recent = db.execute(
                """SELECT result FROM model_attempts WHERE id<? AND
                model=(SELECT model FROM model_attempts WHERE id=?) AND started>?
                ORDER BY id DESC LIMIT 5""",
                (key, key, now - 3600),
            )
            failures = 0
            for row in recent:
                if row[0] != "quota_exhausted":
                    break
                failures += 1
            cooldown = now + 60 * 2**failures
        db.execute(
            """UPDATE model_attempts SET result=?,latency_ms=?,reported_tokens=?,cooldown_until=?
            WHERE id=?""",
            (status, latency, reported, cooldown, key),
        )
        event(db, "probe." + status, str(key))


def usage() -> dict:
    now = time.time()
    with connect() as db:
        today = db.execute(
            """SELECT count(*) AS attempts,sum(reported_tokens) AS tokens,
                count(reported_tokens) AS reports FROM model_attempts WHERE started>=?""",
            (day_start(now),),
        ).fetchone()
        last = db.execute(
            "SELECT model,result,started,latency_ms FROM model_attempts ORDER BY id DESC LIMIT 1"
        ).fetchone()
        return {**dict(today), "last": dict(last) if last else None}
