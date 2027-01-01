"""Exercise simultaneous API, scheduler and optional adapter startup."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from jarvis import db


def test_concurrent_first_start(tmp_path, monkeypatch):
    def start(_):
        barrier.wait(timeout=5)
        db.migrate()

    with ThreadPoolExecutor(6) as pool:
        for index in range(8):
            monkeypatch.setenv("JARVIS_DB", str(tmp_path / f"fresh-{index}.sqlite"))
            barrier = Barrier(6)
            list(pool.map(start, range(6)))
            with db.connect() as conn:
                assert conn.execute("PRAGMA user_version").fetchone()[0] == len(db.MIGRATIONS)
                assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
                assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


@pytest.mark.parametrize("error", [sqlite3.SQLITE_BUSY, sqlite3.SQLITE_READONLY])
def test_journal_retry_only_on_busy_and_bounded(monkeypatch, error):
    class Fault:
        attempts = 0

        def execute(self, _):
            self.attempts += 1
            exc = sqlite3.OperationalError("synthetic")
            exc.sqlite_errorcode = error
            raise exc

    clock = [0]
    monkeypatch.setattr(db.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(db.time, "sleep", lambda delay: clock.__setitem__(0, clock[0] + delay))
    fault = Fault()
    with pytest.raises(sqlite3.OperationalError):
        db.enable_wal(fault)
    if error == sqlite3.SQLITE_BUSY:
        assert 1 < fault.attempts < 60 and 10 <= clock[0] <= 10.25
    else:
        assert fault.attempts == 1


def test_incomplete_schema_upgrade_rolls_back(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_DB", str(tmp_path / "db.sqlite"))
    db.migrate()
    original = len(db.MIGRATIONS)
    monkeypatch.setattr(
        db, "MIGRATIONS", [*db.MIGRATIONS, "CREATE TABLE partial(id INTEGER);\nINVALID"]
    )
    with pytest.raises(RuntimeError, match="Incomplete"):
        db.migrate()
    with db.connect() as conn:
        assert not conn.execute("SELECT * FROM sqlite_master WHERE name='partial'").fetchone()
        assert conn.execute("PRAGMA user_version").fetchone()[0] == original
