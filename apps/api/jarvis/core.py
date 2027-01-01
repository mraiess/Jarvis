import sqlite3
import time
import uuid
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from jarvis.db import connect, event, is_paused


def uid() -> str:
    return str(uuid.uuid4())


def timestamp(value: str, zone: str) -> float:
    try:
        tz = ZoneInfo(zone)
        dt = datetime.fromisoformat(value)
        if dt.tzinfo is not None:
            return dt.timestamp()
        a, b = dt.replace(tzinfo=tz, fold=0), dt.replace(tzinfo=tz, fold=1)
        if (
            a.utcoffset() != b.utcoffset()
            or datetime.fromtimestamp(a.timestamp(), tz).replace(tzinfo=None) != dt
        ):
            raise ValueError("Ambiguous or nonexistent local time; supply an explicit UTC offset")
        return a.timestamp()
    except (ZoneInfoNotFoundError, ValueError, OverflowError, OSError) as exc:
        raise ValueError("Invalid or ambiguous time or timezone") from exc


def create_task(title: str, due: float, zone: str, interval: int | None = None) -> str:
    with connect() as db:
        return insert_task(db, title, due, zone, interval)


def insert_task(
    db: sqlite3.Connection, title: str, due: float, zone: str, interval: int | None = None
) -> str:
    key, occurrence = uid(), uid()
    db.execute(
        "INSERT INTO tasks VALUES(?,?,?,?,?,?)", (key, title, due, zone, "pending", interval)
    )
    db.execute(
        "INSERT INTO occurrences(id,task_id,due,status) VALUES(?,?,?,?)",
        (occurrence, key, due, "pending"),
    )
    event(db, "task.created", key)
    return key


LEASE_SECONDS = 30
MAX_ATTEMPTS = 4


@dataclass(frozen=True)
class Claim:
    occurrence: str
    token: str


def fail(db: sqlite3.Connection, occurrence: str, task: str) -> None:
    db.execute(
        "UPDATE occurrences SET status='failed',lease=NULL,claim_token=NULL,retry_at=NULL WHERE id=?",
        (occurrence,),
    )
    db.execute("UPDATE tasks SET status='failed' WHERE id=?", (task,))
    event(db, "job.failed", occurrence)


def claim(now: float) -> Claim | None:
    """Commit a short lease so an interrupted worker can be replaced safely."""
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        if is_paused(db):
            return None
        row = db.execute(
            """
            SELECT o.* FROM occurrences o JOIN tasks t ON t.id=o.task_id
            WHERE t.status='pending' AND o.due<=? AND
            ((o.status='pending' AND (o.retry_at IS NULL OR o.retry_at<=?))
             OR (o.status='claimed' AND o.lease<=?))
            ORDER BY o.due LIMIT 1""",
            (now, now, now),
        ).fetchone()
        if not row:
            return None
        if row["attempts"] >= MAX_ATTEMPTS:
            fail(db, row["id"], row["task_id"])
            return None
        token = uid()
        db.execute(
            """UPDATE occurrences SET status='claimed',lease=?,claim_token=?,
                   attempts=attempts+1,retry_at=NULL WHERE id=?""",
            (now + LEASE_SECONDS, token, row["id"]),
        )
        event(db, "job.claimed", row["id"])
        return Claim(row["id"], token)


def record_delivery(db: sqlite3.Connection, occurrence: str, now: float) -> None:
    """The only sink is a row in this transaction. Never perform network I/O here."""
    db.execute(
        "INSERT INTO deliveries VALUES(?,?) ON CONFLICT(occurrence_id) DO NOTHING",
        (occurrence, now),
    )


def finish(ticket: Claim, now: float) -> bool:
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            """SELECT o.*,t.interval_seconds FROM occurrences o JOIN tasks t ON t.id=o.task_id
            WHERE o.id=? AND o.status='claimed' AND o.claim_token=? AND o.lease>? AND t.status='pending'""",
            (ticket.occurrence, ticket.token, now),
        ).fetchone()
        if not row or is_paused(db):
            return False
        db.execute("SAVEPOINT mock_sink")
        try:
            record_delivery(db, ticket.occurrence, now)
        except (TimeoutError, sqlite3.OperationalError):
            db.execute("ROLLBACK TO mock_sink")
            if row["attempts"] >= MAX_ATTEMPTS:
                fail(db, ticket.occurrence, row["task_id"])
            else:
                db.execute(
                    """UPDATE occurrences SET status='pending',lease=NULL,claim_token=NULL,
                    retry_at=? WHERE id=?""",
                    (now + 2 ** row["attempts"], ticket.occurrence),
                )
                event(db, "job.retry", ticket.occurrence)
            return False
        db.execute(
            "UPDATE occurrences SET status='delivered',lease=NULL,claim_token=NULL WHERE id=?",
            (ticket.occurrence,),
        )
        event(db, "job.delivered", ticket.occurrence)
        interval = row["interval_seconds"]
        if interval:
            # Collapse missed repeats to one notification and retain the original cadence.
            due = row["due"] + (1 + (now - row["due"]) // interval) * interval
            db.execute(
                "INSERT INTO occurrences(id,task_id,due,status) VALUES(?,?,?,'pending')",
                (uid(), row["task_id"], due),
            )
            db.execute("UPDATE tasks SET due=? WHERE id=?", (due, row["task_id"]))
        else:
            db.execute("UPDATE tasks SET status='completed' WHERE id=?", (row["task_id"],))
        return True


def tick(now: float | None = None) -> bool:
    ticket = claim(time.time() if now is None else now)
    return bool(ticket and finish(ticket, time.time() if now is None else now))


def set_paused(db: sqlite3.Connection, value: bool) -> None:
    event(db, "system.paused" if value else "system.resumed", "system")
    if value:
        from jarvis.missions import stop_all

        stop_all(db)
        db.execute("""UPDATE occurrences SET status='pending',lease=NULL,claim_token=NULL,
            attempts=MAX(0,attempts-1) WHERE status='claimed'""")
        db.execute("UPDATE approvals SET status='cancelled' WHERE status='pending'")
        revoke_notifications(db)
        db.execute("DELETE FROM phone_actions")
        db.execute("DELETE FROM previews")
        db.execute("DELETE FROM briefs WHERE state='pending'")
        for row in db.execute("DELETE FROM devices WHERE state!='paired' RETURNING id").fetchall():
            event(db, "device.revoked", row["id"])


def cancel_task(db: sqlite3.Connection, key: str) -> bool:
    if not db.execute(
        "UPDATE tasks SET status='cancelled' WHERE id=? AND status='pending'", (key,)
    ).rowcount:
        return False
    db.execute(
        """UPDATE occurrences SET status='cancelled',lease=NULL,claim_token=NULL,retry_at=NULL
        WHERE task_id=? AND status IN ('pending','claimed')""",
        (key,),
    )
    revoke_notifications(db, key)
    event(db, "task.cancelled", key)
    return True


def revoke_notifications(
    db: sqlite3.Connection, key: str | None = None, *, scope: str | None = None
) -> int:
    changes = db.execute(
        """UPDATE bot_notifications SET status='revoked'
        WHERE status IN ('pending','review') AND (? IS NULL OR scope=?) AND occurrence_id IN
        (SELECT id FROM occurrences WHERE ? IS NULL OR task_id=?) RETURNING occurrence_id""",
        (scope, scope, key, key),
    ).fetchall()
    for change in changes:
        event(db, "telegram.revoked", change["occurrence_id"])
    return len(changes)
