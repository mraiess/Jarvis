"""Create an encrypted local snapshot or restore it to a new, paused database."""

import argparse
import base64
import os
import secrets
import sqlite3
import stat
import tempfile
import time
from contextlib import closing
from datetime import UTC, datetime
from getpass import GetPassWarning
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id

from jarvis import vault
from jarvis.configure import hidden
from jarvis.core import set_paused
from jarvis.db import MIGRATIONS, event, is_paused, migrate

HEADER = b"JARVIS-BACKUP-2\n"
LIMIT = 32 * 1024 * 1024


def cipher(password: str, salt: bytes) -> Fernet:
    if not 16 <= len(password) <= 256 or not password.strip():
        raise ValueError()
    kdf = Argon2id(salt=salt, length=32, iterations=3, lanes=4, memory_cost=65536)
    return Fernet(base64.urlsafe_b64encode(kdf.derive(password.encode())))


def validate(db: sqlite3.Connection) -> None:
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA trusted_schema=OFF")
    if db.execute("PRAGMA user_version").fetchone()[0] != len(MIGRATIONS):
        raise ValueError()
    if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        raise ValueError()
    if db.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError()


def snapshot(path: Path) -> bytes:
    """Copy committed pages, including WAL, before removing active authority on the copy."""
    if not path.is_file() or path.is_symlink():
        raise ValueError()
    deadline = time.monotonic() + 30
    with (
        closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as src,
        closing(sqlite3.connect(":memory:")) as dst,
    ):
        size = src.execute("PRAGMA page_size").fetchone()[0]

        def check(status, remaining, total):
            if size * total > LIMIT or time.monotonic() > deadline:
                raise ValueError()

        src.backup(dst, pages=128, progress=check, sleep=0.05)
        dst.execute("PRAGMA temp_store=MEMORY")
        validate(dst)
        with dst:
            dst.execute("PRAGMA foreign_keys=ON")
            set_paused(dst, True)
            dst.execute("DELETE FROM devices")
            dst.execute("DELETE FROM sessions")
            dst.execute("DELETE FROM worker_status")
            dst.execute("DELETE FROM bot_status")
            dst.execute("DELETE FROM bot_reviews")
            dst.execute("DELETE FROM phone_actions")
            dst.execute("DELETE FROM previews")
            dst.execute("DELETE FROM free_probe")
            dst.execute("UPDATE agent_grants SET expires=0,approval=NULL")
            dst.execute(
                "UPDATE missions SET state='cancelled' WHERE kind='agent' AND state!='complete'"
            )
            dst.execute("DELETE FROM integration")
            dst.execute("INSERT INTO integration(id,state) VALUES(1,'offline')")
            dst.execute("DELETE FROM memories WHERE expires<=?", (time.time(),))
            event(dst, "recovery.snapshot", "system")
        # Remove free pages and prior versions of records from this archive.
        dst.execute("VACUUM")
        data = dst.serialize()
        if len(data) > LIMIT:
            raise ValueError()
        ref = dst.execute("SELECT ref FROM vault").fetchone()[0]
        return vault.secret(ref) + data


def private_write(path: Path, data: bytes) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_EXCL | os.O_CREAT, 0o600)
    with os.fdopen(fd, "wb") as out:
        out.write(data)
        out.flush()
        os.fsync(out.fileno())


def backup(source: Path, destination: Path, password: str) -> None:
    if destination.suffix != ".jbackup":
        raise ValueError()
    salt = secrets.token_bytes(16)
    key = cipher(password, salt)
    archive = HEADER + salt + key.encrypt(snapshot(source))
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        file = Path(temp) / "archive"
        private_write(file, archive)
        os.link(file, destination)


def restore(archive: Path, destination: Path, password: str) -> None:
    if (
        archive.suffix != ".jbackup"
        or destination.suffix != ".sqlite"
        or any(
            os.path.lexists(str(destination) + suffix)
            for suffix in ("", "-wal", "-shm", "-journal")
        )
    ):
        raise ValueError()
    fd = os.open(archive, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(fd)
        header = stream.read(len(HEADER))
        legacy = header == b"JARVIS-BACKUP-1\n"
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_size > 2 * LIMIT
            or (not legacy and header != HEADER)
        ):
            raise ValueError()
        salt = stream.read(16)
        data = cipher(password, salt).decrypt(stream.read(2 * LIMIT))
    if not legacy:
        raw, data = data[:44], data[44:]
        Fernet(raw)
    if len(data) > LIMIT:
        raise ValueError()
    # Only authenticated content reaches SQLite. Publish after checks, never overwrite.
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        file = Path(temp) / "restored.sqlite"
        private_write(file, data)
        if legacy:
            with closing(sqlite3.connect(file)) as old:
                if old.execute("PRAGMA user_version").fetchone()[0] != 9:
                    raise ValueError()
            migrate(str(file))
        # Upgrade authenticated v2 snapshots from the desktop branch in the
        # temporary destination, with a fresh key reference on this machine.
        if not legacy:
            with closing(sqlite3.connect(file)) as old:
                old.row_factory = sqlite3.Row
                version = old.execute("PRAGMA user_version").fetchone()[0]
                if not 13 <= version <= len(MIGRATIONS) or not is_paused(old):
                    raise ValueError()
                old.execute("PRAGMA trusted_schema=OFF")
                ref = secrets.token_hex(16)
                vault.secret(ref, raw)
                old.execute("UPDATE vault SET ref=?", (ref,))
                old.commit()
            if version < len(MIGRATIONS):
                migrate(str(file))
        with closing(sqlite3.connect(file)) as db:
            validate(db)
            db.execute("PRAGMA journal_mode=DELETE")
            db.execute("PRAGMA foreign_keys=ON")
            if not is_paused(db):
                raise ValueError()
            with db:
                db.execute("DELETE FROM memories WHERE expires<=?", (time.time(),))
                event(db, "recovery.restored", "system")
            validate(db)
        os.link(file, destination)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["backup", "restore"])
    args = parser.parse_args()
    os.umask(0o077)
    tag = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + secrets.token_hex(4)
    try:
        if args.operation == "backup":
            folder = Path("backups")
            folder.mkdir(mode=0o700, exist_ok=True)
            if (
                folder.is_symlink()
                or folder.stat().st_uid != os.getuid()
                or folder.stat().st_mode & 0o077
            ):
                raise SystemExit("Use a private backups directory owned by you (0700).")
            dest = folder / (tag + ".jbackup")
            password = hidden("New backup passphrase (16–256 characters): ")
            if password != hidden("Confirm backup passphrase: "):
                raise SystemExit("Passphrases do not match.")
            backup(Path(os.getenv("JARVIS_DB") or "./jarvis.sqlite"), dest, password)
            print(f"Encrypted snapshot saved to {dest}. Keep the passphrase separately.")
        else:
            source = Path(input("Private .jbackup archive path: ").strip())
            dest = Path(f"restored-{tag}.sqlite")
            restore(source, dest, hidden("Archive passphrase: "))
            print(f"Restored a private, paused copy at {dest}. Original database unchanged.")
            print(
                f"To inspect it after stopping the current app, use JARVIS_DB=./{dest} make start"
            )
    except (
        OSError,
        ValueError,
        sqlite3.Error,
        InvalidToken,
        EOFError,
        GetPassWarning,
        KeyboardInterrupt,
    ):
        raise SystemExit(
            "Recovery failed. Check permissions, schema, size, archive and passphrase."
        ) from None


if __name__ == "__main__":
    main()
