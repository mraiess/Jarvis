import sqlite3
import time
from contextlib import closing

import pytest
from cryptography.fernet import InvalidToken
from jarvis import recovery
from jarvis.core import claim, create_task, set_paused, tick
from jarvis.db import connect, is_paused, migrate

PASS = "synthetic backup passphrase"


@pytest.fixture
def files(tmp_path, monkeypatch):
    original = tmp_path / "original.sqlite"
    monkeypatch.setenv("JARVIS_DB", str(original))
    migrate()
    return original, tmp_path / "snapshot.jbackup", tmp_path / "new.sqlite"


def test_wal_restore_is_private_paused_and_does_not_restore_authority(files, monkeypatch):
    original, archive, new = files
    now = time.time()
    create_task("Delivered", now - 2, "UTC")
    assert tick()
    key = create_task("Synthetic reminder", now - 1, "UTC")
    ticket = claim(now)
    assert ticket
    with connect() as db:
        db.execute("INSERT INTO sessions VALUES('session',?)", (now + 3600,))
        db.execute("INSERT INTO approvals VALUES('a','target','digest',?,'pending')", (now + 300,))
        db.execute("INSERT INTO worker_status VALUES(1,?)", (now,))
        db.execute("INSERT INTO bot_status VALUES(1,?,1,1)", (now,))
        db.execute("INSERT INTO devices(id,label,state,expires) VALUES('d','Laptop','paired',0)")
        db.execute(
            "INSERT INTO bot_notifications VALUES(?,?,?,'pending',?,NULL)",
            (ticket.occurrence, "s", "c", now + 86400),
        )
        db.execute(
            "INSERT INTO memories VALUES('m','Course','Physics','owner',?,?,?)",
            (now, now, now + 3600),
        )
        db.execute(
            "INSERT INTO memories VALUES('e','Old','Expired fixture','owner',?,?,?)",
            (now, now, now - 1),
        )
        db.commit()
        db.execute("INSERT INTO events(type,object_id,created) VALUES('uncommitted','test',1)")
        recovery.backup(original, archive, PASS)
        assert not is_paused(db)
        assert db.execute("SELECT status FROM bot_notifications").fetchone()[0] == "pending"
        assert db.execute("SELECT count(*) FROM devices").fetchone()[0] == 1
        db.rollback()
    assert archive.stat().st_mode & 0o777 == 0o600
    assert b"Synthetic reminder" not in archive.read_bytes()
    recovery.restore(archive, new, PASS)
    assert new.stat().st_mode & 0o777 == 0o600
    monkeypatch.setenv("JARVIS_DB", str(new))
    migrate()
    assert not tick()
    with connect() as db:
        assert is_paused(db)
        for table in ("sessions", "devices", "worker_status", "bot_status", "bot_reviews"):
            assert db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 0
        assert db.execute("SELECT status FROM bot_notifications").fetchone()[0] == "revoked"
        assert db.execute("SELECT status FROM approvals").fetchone()[0] == "cancelled"
        assert (
            db.execute("SELECT status FROM occurrences WHERE task_id=?", (key,)).fetchone()[0]
            == "pending"
        )
        assert not db.execute("SELECT 1 FROM events WHERE type='uncommitted'").fetchone()
        assert [r["value"] for r in db.execute("SELECT value FROM memories")] == ["Physics"]
        set_paused(db, False)
    assert tick() and not tick()
    with connect() as db:
        assert db.execute("SELECT count(*) FROM deliveries").fetchone()[0] == 2


def test_bad_passphrase_tamper_overwrite_and_sidecars(files):
    original, archive, new = files
    recovery.backup(original, archive, PASS)
    saved = archive.read_bytes()
    with pytest.raises(FileExistsError):
        recovery.backup(original, archive, PASS)
    assert archive.read_bytes() == saved
    with pytest.raises(InvalidToken):
        recovery.restore(archive, new, PASS + "incorrect")
    assert not new.exists()
    archive.write_bytes(saved[:80] + b"XXXX" + saved[84:])
    with pytest.raises(InvalidToken):
        recovery.restore(archive, new, PASS)
    assert not new.exists()
    archive.write_bytes(saved)
    with pytest.raises(ValueError):
        recovery.restore(archive, original, PASS)
    new.with_name(new.name + "-wal").write_bytes(b"fixture")
    with pytest.raises(ValueError):
        recovery.restore(archive, new, PASS)
    assert not new.exists()


def test_incompatible_or_missing_source(files, monkeypatch):
    original, archive, new = files
    with pytest.raises(ValueError):
        recovery.backup(new, archive, PASS)
    assert not new.exists()
    with pytest.raises(ValueError):
        recovery.backup(original, archive, "short")
    monkeypatch.setattr(recovery, "LIMIT", 4096)
    with pytest.raises(ValueError):
        recovery.snapshot(original)
    monkeypatch.setattr(recovery, "LIMIT", 32 * 1024 * 1024)
    with closing(sqlite3.connect(original)) as db:
        db.execute("PRAGMA user_version=999")
    with pytest.raises(ValueError):
        recovery.backup(original, archive, PASS)
    assert not archive.exists()


def test_private_text_encrypted_and_portable(files, monkeypatch, tmp_path):
    original, archive, new = files
    marker = "synthetic private vault phrase"
    create_task(marker, 1234, "UTC")
    with connect() as db:
        db.execute("INSERT INTO memories VALUES('a',?,?,?,1,1,NULL)", (marker, marker, marker))
        db.execute("INSERT INTO messages VALUES('b','c','user',?,1)", (marker,))
        db.execute("UPDATE nodes SET pinned=1,project=? WHERE id='a'", (marker,))
        db.execute("INSERT INTO edges VALUES('a','b','about','owner',1,1)")
        db.commit()
        for file in tmp_path.glob("original.sqlite*"):
            assert marker.encode() not in file.read_bytes()
    recovery.backup(original, archive, PASS)
    monkeypatch.setenv("JARVIS_KEY_DIR", str(tmp_path / "fresh-machine"))
    with pytest.raises(FileNotFoundError), connect():
        pass
    recovery.restore(archive, new, PASS)
    with connect(str(new)) as db:
        for column, table in [("content", "messages"), ("title", "tasks"), ("value", "memories")]:
            assert db.execute(f"SELECT {column} FROM {table}").fetchone()[0] == marker
        assert tuple(db.execute("SELECT project,pinned FROM nodes WHERE id='a'").fetchone()) == (
            marker,
            1,
        )
        assert tuple(db.execute("SELECT src,dst,relation FROM edges").fetchone()) == (
            "a",
            "b",
            "about",
        )
    assert marker.encode() not in new.read_bytes()


def test_upgrade_original_archive(tmp_path):
    with closing(sqlite3.connect(":memory:")) as db:
        for migration in recovery.MIGRATIONS[:9]:
            db.executescript(migration)
        db.execute("PRAGMA user_version=9")
        recovery.event(db, "system.paused", "system")
        db.execute("INSERT INTO memories VALUES('x','title','old-private-text','owner',1,1,NULL)")
        salt = b"0" * 16
        data = recovery.cipher(PASS, salt).encrypt(db.serialize())
    path = tmp_path / "old.jbackup"
    path.write_bytes(b"JARVIS-BACKUP-1\n" + salt + data)
    target = tmp_path / "new.sqlite"
    recovery.restore(path, target, PASS)
    assert b"old-private-text" not in target.read_bytes()
    with connect(str(target)) as db:
        assert db.execute("SELECT value FROM memories").fetchone()[0] == "old-private-text"


def test_restore_desktop_branch_vault(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_DB", str(tmp_path / "before.sqlite"))
    monkeypatch.setattr(recovery, "MIGRATIONS", recovery.MIGRATIONS[:13])
    from jarvis import db as database

    current = database.MIGRATIONS
    monkeypatch.setattr(database, "MIGRATIONS", current[:13])
    migrate()
    with connect() as db:
        db.execute("INSERT INTO memories VALUES('m','Old','preserved','owner',1,1,NULL)")
        recovery.event(db, "system.paused", "system")
        db.commit()
        salt = b"1" * 16
        raw = recovery.vault.secret(db.execute("SELECT ref FROM vault").fetchone()[0])
        archive = tmp_path / "v13.jbackup"
        archive.write_bytes(
            recovery.HEADER + salt + recovery.cipher(PASS, salt).encrypt(raw + db.serialize())
        )
    monkeypatch.setattr(database, "MIGRATIONS", current)
    monkeypatch.setattr(recovery, "MIGRATIONS", current)
    dest = tmp_path / "after.sqlite"
    recovery.restore(archive, dest, PASS)
    with connect(str(dest)) as db:
        assert db.execute("SELECT value FROM memories").fetchone()[0] == "preserved"
        assert db.execute("PRAGMA user_version").fetchone()[0] == len(current)
