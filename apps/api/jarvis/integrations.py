"""Owner-only local integration enrollment. No credentials in SQLite or exports."""

import os
import secrets
import time
from typing import Literal, TypedDict

from cryptography.fernet import Fernet
from fastapi import APIRouter, HTTPException
from pydantic import Field, SecretStr

from jarvis import cortex, quota, vault
from jarvis import gemini_probe as probe
from jarvis.db import connect, event, is_paused

router = APIRouter(prefix="/integrations")


class Provider(TypedDict):
    name: str
    models: list[str]
    text: bool
    tools: bool
    voice: bool


PROVIDERS: dict[str, Provider] = {
    "gemini": {
        "name": "Gemini",
        "models": sorted(probe.REVIEWED_MODELS),
        "text": True,
        "tools": False,
        "voice": False,
    }
}


class Choice(cortex.Strict):
    provider: Literal["gemini"]
    model: str


class Credential(cortex.Strict):
    provider: Literal["gemini"]
    key: SecretStr


class Check(Choice):
    free_confirmed: Literal[True]


class Finish(Choice):
    rpm: int = Field(ge=1, le=5)
    rpd: int = Field(ge=1, le=25)
    tpm: int = Field(ge=256, le=2048)


def row(db):
    return db.execute("SELECT * FROM integration").fetchone()


def limits(item):
    return item["rpm"], item["rpd"], item["tpm"]


def box(db):
    return Fernet(vault.secret(db.execute("SELECT ref FROM vault").fetchone()[0]))


def read(db, item):
    data = box(db).decrypt(vault.secret(item["ref"]))
    if not data.startswith((item["ref"] + ":").encode()):
        raise ValueError()
    return data[33:].decode()


def current(item):
    return bool(
        item["ref"]
        and item["model"] in probe.REVIEWED_MODELS
        and item["verified"]
        and item["verified"] > time.time() - 86400
    )


def authorized(db):
    item = row(db)
    if (
        item["state"] == "first"
        and not item["ref"]
        and os.getenv("JARVIS_CLOUD_CHAT") == "1"
        and probe.check_config() == "configured"
    ):
        model = os.environ["GEMINI_MODEL"]
        if db.execute(
            "SELECT 1 FROM free_probe WHERE model=? AND binding=? AND verified>?",
            (model, probe.binding(model), time.time() - 86400),
        ).fetchone():
            return model, os.environ["GEMINI_API_KEY"], None
    if item["state"] == "active" and current(item):
        try:
            key = read(db, item)
            if probe.check_config(item["model"], key) == "configured":
                return item["model"], key, limits(item)
        except Exception:  # noqa: BLE001 - vault and SDK diagnostics may contain secrets
            return "", "", None
    return "", "", None


@router.get("")
def status():
    with connect() as db:
        item = row(db)
        model = item["model"] or PROVIDERS["gemini"]["models"][0]
        now = time.time()
        stats = db.execute(
            """SELECT count(*) FILTER(WHERE started>=?) AS today,
        count(*) FILTER(WHERE started>?) AS minute,
        coalesce(sum(max(reserved_tokens,coalesce(reported_tokens,0))) FILTER(WHERE started>?),0) AS reserved,
        max(cooldown_until) AS cooldown FROM model_attempts WHERE model=?""",
            (quota.day_start(now), now - 60, now - 60, model),
        ).fetchone()
        return {
            "providers": PROVIDERS,
            "state": item["state"],
            "identifier": ("•••• " + item["ref"][-6:]) if item["ref"] else None,
            "verified": [model] if current(item) else [],
            "tested": item["verified"],
            "receipt": {
                "http": item["probe_http"],
                "latency": item["probe_latency"],
                "checked": item["checked"],
            }
            if item["checked"]
            else None,
            "billing": "unverified",
            "result": item["result"],
            "model": model,
            "rpm": item["rpm"],
            "rpd": item["rpd"],
            "tpm": item["tpm"],
            "usage": dict(stats),
        }


def invalidate(db, kind):
    db.execute("DELETE FROM previews")
    db.execute("DELETE FROM free_probe")
    db.execute(
        "UPDATE integration SET verified=NULL,result=NULL,ticket=NULL,probe_http=NULL,probe_latency=NULL,checked=NULL,state=CASE WHEN state='first' THEN 'first' ELSE 'offline' END"
    )
    event(db, "integration." + kind, "gemini")


def replace(value: str | None):
    try:
        with connect() as db:
            db.execute("BEGIN IMMEDIATE")
            item = row(db)
            old = item["ref"]
            if old:
                read(db, item)
            ref = secrets.token_hex(16) if value else None
            if ref and value:
                vault.secret(ref, box(db).encrypt((ref + ":" + value).encode()))
            invalidate(db, "stored" if value else "removed")
            db.execute("UPDATE integration SET ref=?, model=NULL", (ref,))
            if old:
                vault.remove_credential(old)
    except Exception:  # noqa: BLE001 - vault and SDK diagnostics may contain secrets
        raise HTTPException(503, "Could not update the private credential vault.") from None
    return status()


@router.put("/key")
def save(body: Credential):
    key = body.key.get_secret_value().strip()
    if not 12 <= len(key) <= 256 or not key.isascii() or not key.isprintable() or " " in key:
        raise HTTPException(422, "Invalid key format.")
    return replace(key)


@router.delete("/key")
def remove():
    return replace(None)


@router.post("/offline")
def offline():
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        invalidate(db, "offline")
        db.execute("UPDATE integration SET state='offline'")
    return status()


@router.post("/test")
def test(body: Check):
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        item = row(db)
        if is_paused(db) or os.getenv("JARVIS_ROLE", "pc") != "pc":
            raise HTTPException(409, "Testing requires an active local PC.")
        if item["ticket"] and item["checked"] and item["checked"] > time.time() - 30:
            raise HTTPException(409, "A connection test is already running.")
        if not item["ref"] or body.model not in PROVIDERS[body.provider]["models"]:
            raise HTTPException(409, "Save a key and select a reviewed model first.")
        try:
            key = read(db, item)
        except Exception:  # noqa: BLE001 - vault and SDK diagnostics may contain secrets
            raise HTTPException(503, "Credential vault unavailable.") from None
        invalidate(db, "testing")
        ticket = secrets.token_hex(16)
        db.execute(
            "UPDATE integration SET model=?,result='testing',ticket=?,checked=?",
            (body.model, ticket, time.time()),
        )
    try:
        result = probe.probe(
            free_confirmed=body.free_confirmed,
            send_once=True,
            model=body.model,
            credential=key,
            limits=limits(item),
        )
    except Exception:  # noqa: BLE001 - vault and SDK diagnostics may contain secrets
        result = probe.Result("provider_unavailable")
    with connect() as db:
        if not db.execute(
            "UPDATE integration SET verified=?,result=?,ticket=NULL,probe_http=?,probe_latency=?,checked=? WHERE ticket=? AND ref=?",
            (
                time.time() if result.status == "verified" else None,
                result.status,
                result.http_status,
                result.latency_ms,
                time.time(),
                ticket,
                item["ref"],
            ),
        ).rowcount:
            raise HTTPException(409, "Test superseded by a newer choice.")
    return status()


@router.post("/finish")
def finish(body: Finish):
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        item = row(db)
        if not current(item) or item["model"] != body.model:
            raise HTTPException(409, "Verify the selected model first.")
        db.execute(
            "UPDATE integration SET state='active',rpm=?,rpd=?,tpm=?",
            (body.rpm, body.rpd, body.tpm),
        )
        db.execute("DELETE FROM previews")
        event(db, "integration.enabled", body.provider)
    return status()
