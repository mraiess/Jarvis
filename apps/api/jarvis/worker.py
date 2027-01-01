import sqlite3
import time
from concurrent.futures import Future, ThreadPoolExecutor

from jarvis import missions
from jarvis.core import tick
from jarvis.db import connect, event, migrate


def maintenance(now: float) -> None:
    with connect() as db:
        db.execute("INSERT OR REPLACE INTO worker_status VALUES(1,?)", (now,))
        for row in db.execute(
            "SELECT id FROM approvals WHERE expires<=? AND status='pending'", (now,)
        ).fetchall():
            event(db, "approval.expired", row["id"])
        db.execute(
            "UPDATE approvals SET status='expired' WHERE expires<=? AND status='pending'", (now,)
        )
        for row in db.execute(
            "DELETE FROM memories WHERE expires<=? RETURNING id", (now,)
        ).fetchall():
            event(db, "memory.deleted", row["id"])
        db.execute("DELETE FROM previews WHERE expires<=?", (now,))
        db.execute("DELETE FROM phone_actions WHERE expires<=?", (now,))
        db.execute("DELETE FROM sessions WHERE expires<=?", (now,))
        for record in db.execute(
            "DELETE FROM devices WHERE state!='paired' AND expires<=? RETURNING id", (now,)
        ).fetchall():
            event(db, "device.expired", record["id"])
        expired = db.execute(
            """UPDATE bot_notifications SET status='expired'
            WHERE expires<=? AND status IN ('pending','review') RETURNING occurrence_id""",
            (now,),
        ).fetchall()
        for row in expired:
            event(db, "telegram.expired", row["occurrence_id"])


def main() -> None:
    migrate()
    with ThreadPoolExecutor(max_workers=missions.CAP) as pool:
        supervise(pool)


def supervise(pool: ThreadPoolExecutor):
    active: list[Future] = []
    next_check = 0.0
    while True:
        try:
            if time.monotonic() >= next_check:
                maintenance(time.time())
                next_check = time.monotonic() + 5
            active = [f for f in active if not f.done()]
            while len(active) < missions.CAP:
                token = missions.claim()
                if not token:
                    break
                active.append(pool.submit(missions.run, token))
            if not tick():
                time.sleep(1)
        except sqlite3.OperationalError:
            # A failed commit rolls back. Any outstanding claim has a bounded lifetime.
            time.sleep(2)


if __name__ == "__main__":
    from jarvis.desktop import exclusive

    with exclusive("worker"):
        main()
