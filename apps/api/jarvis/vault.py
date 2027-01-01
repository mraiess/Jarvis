"""Authenticated encryption for private SQLite fields. No key material in SQLite."""

import os
import re
import secrets
import sqlite3
import stat
import subprocess
from pathlib import Path

from cryptography.fernet import Fernet

MARK = b"JV1:"
FIELDS = {
    "tasks": ["title"],
    "messages": ["content"],
    "memories": ["subject", "value", "source"],
    "nodes": ["project"],
    "threads": ["name", "project"],
    "devices": ["label"],
}


def secret(ref: str, new: bytes | None = None) -> bytes:
    if not re.fullmatch("[0-9a-f]{32}", ref):
        raise ValueError("Invalid key reference")
    if os.name == "nt":
        import win32crypt
    if os.name == "posix" and os.getenv("JARVIS_KEY_STORE") == "secret-service":
        command = (
            ["secret-tool", "store", "--label=JARVIS Cortex"] if new else ["secret-tool", "lookup"]
        )
        result = subprocess.run(
            [*command, "jarvis-cortex", ref],
            input=new or b"",
            capture_output=True,
            timeout=15,
            check=True,
        )
        return new or result.stdout.strip()
    root = Path(os.getenv("JARVIS_KEY_DIR") or Path.home() / ".local/share/jarvis/vault")
    if new:
        root.mkdir(parents=True, exist_ok=True, mode=0o700)
    if root.is_symlink() or (
        os.name == "posix" and (root.stat().st_uid != os.getuid() or root.stat().st_mode & 0o077)
    ):
        raise PermissionError("A private key directory is required")
    path = root / (ref + ".key")
    if new:
        data = (
            win32crypt.CryptProtectData(new, "JARVIS", None, None, None, 1)
            if os.name == "nt"
            else new
        )
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        return new
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or (
        os.name == "posix" and (info.st_mode & 0o077 or info.st_uid != os.getuid())
    ):
        raise PermissionError("Invalid vault key permissions")
    data = path.read_bytes()
    if os.name == "nt":
        return win32crypt.CryptUnprotectData(data, None, None, None, 1)[1]
    return data


def bind(db: sqlite3.Connection, create: bool = False):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='vault'").fetchone():
        return
    row = db.execute("SELECT ref FROM vault").fetchone()
    if not row:
        if not create:
            raise RuntimeError("Missing vault identity")
        ref = secrets.token_hex(16)
        key = secret(ref, Fernet.generate_key())
        db.execute("INSERT INTO vault VALUES(?)", (ref,))
    else:
        key = secret(row[0])
    box = Fernet(key)

    def seal(text):
        if text is None or isinstance(text, bytes):
            return text
        return MARK + box.encrypt(text.encode())

    def decoded(cur, row):
        return sqlite3.Row(
            cur,
            tuple(
                box.decrypt(v[len(MARK) :]).decode()
                if isinstance(v, bytes) and v.startswith(MARK)
                else v
                for v in row
            ),
        )

    db.create_function("seal", 1, seal)
    db.row_factory = decoded
    if create:
        for table, fields in FIELDS.items():
            db.execute(f"UPDATE {table} SET " + ",".join(f"{k}=seal({k})" for k in fields))


def triggers():
    for table, fields in FIELDS.items():
        for op in ("INSERT", "UPDATE"):
            condition = " OR ".join(f"typeof(new.{f})='text'" for f in fields)
            assignments = ",".join(f"{f}=seal(new.{f})" for f in fields)
            yield f"""CREATE TRIGGER seal_{table}_{op} AFTER {op} ON {table} WHEN {condition}
              BEGIN UPDATE {table} SET {assignments} WHERE rowid=new.rowid; END;"""


def remove_credential(ref: str) -> None:
    """Remove a provider slot after validating its reference and ownership."""
    secret(ref)
    if os.name == "posix" and os.getenv("JARVIS_KEY_STORE") == "secret-service":
        subprocess.run(
            ["secret-tool", "clear", "jarvis-cortex", ref],
            capture_output=True,
            timeout=15,
            check=True,
        )
    else:
        root = Path(os.getenv("JARVIS_KEY_DIR") or Path.home() / ".local/share/jarvis/vault")
        (root / (ref + ".key")).unlink()
