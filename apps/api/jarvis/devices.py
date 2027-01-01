"""Single-use pairing, owner fingerprint review and authenticated status reports."""

import hashlib
import secrets
import time

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from fastapi import HTTPException
from pydantic import Field

from jarvis.db import connect, event, is_paused
from jarvis.device_protocol import Claim, Heartbeat, HexKey, Strict, enrollment, fingerprint, sample
from jarvis.privacy import check_private

LIFETIME = 300
STALE_SECONDS = 35


class Invite(Strict):
    label: str = Field(min_length=1, max_length=60)


class Confirmation(Strict):
    fingerprint: HexKey


def hash_code(code: str) -> str:
    return hashlib.sha256(code.encode()).hexdigest()


def verify(public_key: str, data: bytes, signature: str) -> None:
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_key)).verify(
            bytes.fromhex(signature), data
        )
    except (InvalidSignature, ValueError):
        raise HTTPException(403, "Invalid device signature.") from None


def list_devices() -> list[dict]:
    with connect() as db:
        now = time.time()
        records = db.execute(
            """SELECT id,label,state,expires,public_key,last_seen,cpu_count,load_one FROM devices
            WHERE state='paired' OR expires>? ORDER BY rowid DESC""",
            (now,),
        )
        result = []
        for row in records:
            seen = row["last_seen"]
            online = seen is not None and 0 <= now - seen < STALE_SECONDS
            result.append(
                {
                    "id": row["id"],
                    "label": row["label"],
                    "state": row["state"],
                    "expires": None if row["state"] == "paired" else row["expires"],
                    "fingerprint": fingerprint(row["public_key"]) if row["public_key"] else None,
                    "online": online,
                    "last_seen": seen,
                    "cpu_count": row["cpu_count"] if online else None,
                    "load_one": row["load_one"] if online else None,
                }
            )
        return result


def invite(body: Invite) -> dict:
    label = body.label.strip()
    check_private(label)
    if not label.isprintable():
        raise HTTPException(422, "Use a printable device label.")
    code = secrets.token_urlsafe(24)
    key = secrets.token_hex(16)
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        now = time.time()
        if is_paused(db):
            raise HTTPException(409, "Resume jobs before pairing.")
        if (
            db.execute(
                "SELECT count(*) FROM devices WHERE state='paired' OR expires>?", (now,)
            ).fetchone()[0]
            >= 12
        ):
            raise HTTPException(409, "Remove an old device or pairing before creating another.")
        db.execute(
            """INSERT INTO devices(id,label,state,code_hash,expires)
            VALUES(?,?,'invited',?,?)""",
            (key, label, hash_code(code), now + LIFETIME),
        )
        event(db, "device.invited", key)
    return {"id": key, "code": code, "expires": now + LIFETIME}


def claim(body: Claim) -> dict:
    verify(body.public_key, enrollment(body.code, body.public_key), body.signature)
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        if is_paused(db):
            raise HTTPException(409, "Pairing paused.")
        row = db.execute(
            """UPDATE devices SET code_hash=NULL,public_key=?,state='review'
            WHERE code_hash=? AND state='invited' AND expires>?
            AND NOT EXISTS(SELECT 1 FROM devices WHERE public_key=?) RETURNING id""",
            (body.public_key, hash_code(body.code), time.time(), body.public_key),
        ).fetchone()
        if not row:
            raise HTTPException(403, "Invalid or expired pairing.")
        event(db, "device.claimed", row["id"])
    return {"device_id": row["id"]}


def confirm(key: str, body: Confirmation) -> dict:
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT public_key FROM devices WHERE id=? AND state='review' AND expires>?",
            (key, time.time()),
        ).fetchone()
        if not row or is_paused(db) or fingerprint(row["public_key"]) != body.fingerprint:
            raise HTTPException(409, "Pairing unavailable or fingerprint changed.")
        db.execute("UPDATE devices SET state='paired' WHERE id=?", (key,))
        event(db, "device.paired", key)
    return {"paired": True}


def revoke(key: str) -> dict:
    with connect() as db:
        if not db.execute("DELETE FROM devices WHERE id=?", (key,)).rowcount:
            raise HTTPException(404, "Device unavailable.")
        event(db, "device.revoked", key)
    return {"revoked": True}


def heartbeat(body: Heartbeat) -> dict:
    with connect() as db:
        row = db.execute(
            "SELECT public_key FROM devices WHERE id=? AND state='paired'", (body.device_id,)
        ).fetchone()
        if not row:
            raise HTTPException(403, "Device is not paired.")
        verify(row["public_key"], sample(body), body.signature)
        db.execute("BEGIN IMMEDIATE")
        now = time.time()
        if is_paused(db):
            raise HTTPException(409, "Device updates paused.")
        if abs(body.sent_ms - int(now * 1000)) > 30000:
            raise HTTPException(409, "Check device time.")
        previous = db.execute(
            """SELECT last_seen FROM devices WHERE id=? AND public_key=?
            AND state='paired' AND (last_stamp IS NULL OR last_stamp<?)""",
            (body.device_id, row["public_key"], body.sent_ms),
        ).fetchone()
        if not previous:
            raise HTTPException(409, "Device unavailable or report already received.")
        db.execute(
            """UPDATE devices SET last_seen=?,last_stamp=?,cpu_count=?,load_one=?
            WHERE id=?""",
            (now, body.sent_ms, body.cpu_count, body.load_one, body.device_id),
        )
        if previous["last_seen"] is None or now - previous["last_seen"] >= STALE_SECONDS:
            event(db, "device.online", body.device_id)
    return {"accepted": True}
