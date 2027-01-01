import time
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from jarvis.db import connect, event, paused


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
    except (ZoneInfoNotFoundError, ValueError, OverflowError) as exc:
        raise ValueError("Invalid or ambiguous time or timezone") from exc


def create_task(title: str, due: float, zone: str, interval: int | None = None) -> str:
    key, occurrence = uid(), uid()
    with connect() as db:
        db.execute(
            "INSERT INTO tasks VALUES(?,?,?,?,?,?)", (key, title, due, zone, "pending", interval)
        )
        db.execute(
            "INSERT INTO occurrences(id,task_id,due,status) VALUES(?,?,?,?)",
            (occurrence, key, due, "pending"),
        )
        event(db, "task.created", key)
    return key


def tick(now: float | None = None) -> bool:
    """Atomically claim and deliver to the local mock sink. No external effects."""
    if paused():
        return False
    now = time.time() if now is None else now
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            """SELECT o.* FROM occurrences o JOIN tasks t ON t.id=o.task_id
          WHERE t.status='pending' AND o.due<=? AND
          (o.status='pending' OR (o.status='claimed' AND o.lease<=?))
          ORDER BY o.due LIMIT 1""",
            (now, now),
        ).fetchone()
        if not row:
            return False
        db.execute(
            "UPDATE occurrences SET status='claimed',lease=?,attempts=attempts+1 WHERE id=?",
            (now + 30, row["id"]),
        )
        event(db, "job.claimed", row["id"])
        db.execute("INSERT OR IGNORE INTO deliveries VALUES(?,?)", (row["id"], now))
        db.execute("UPDATE occurrences SET status='delivered',lease=NULL WHERE id=?", (row["id"],))
        event(db, "job.delivered", row["id"])
        task = db.execute("SELECT * FROM tasks WHERE id=?", (row["task_id"],)).fetchone()
        if task["interval_seconds"]:
            due = row["due"] + task["interval_seconds"]
            db.execute(
                "INSERT OR IGNORE INTO occurrences(id,task_id,due,status) VALUES(?,?,?,'pending')",
                (uid(), task["id"], due),
            )
            db.execute("UPDATE tasks SET due=? WHERE id=?", (due, task["id"]))
        else:
            db.execute("UPDATE tasks SET status='completed' WHERE id=?", (task["id"],))
        return True
