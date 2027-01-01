import sqlite3
import time

from jarvis.core import tick
from jarvis.db import connect, migrate


def maintenance(now: float) -> None:
    with connect() as db:
        db.execute("INSERT OR REPLACE INTO worker_status VALUES(1,?)", (now,))
        db.execute("DELETE FROM memories WHERE expires<=?", (now,))
        db.execute("DELETE FROM sessions WHERE expires<=?", (now,))


def main() -> None:
    migrate()
    next_check = 0.0
    while True:
        try:
            if time.monotonic() >= next_check:
                maintenance(time.time())
                next_check = time.monotonic() + 5
            if not tick():
                time.sleep(1)
        except sqlite3.OperationalError:
            # A failed commit rolls back. Any outstanding claim has a bounded lifetime.
            time.sleep(2)


if __name__ == "__main__":
    main()
