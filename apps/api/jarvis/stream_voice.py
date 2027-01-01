"""One authenticated, short-lived PC voice channel. No audio or transcript persistence."""

import asyncio
import os
import secrets
import time
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass
from threading import Lock
from typing import Literal
from urllib.parse import urlsplit
from urllib.request import getproxies

from fastapi import HTTPException, WebSocket, WebSocketDisconnect
from pydantic import StrictBool

from jarvis import cortex, integrations, quota
from jarvis.db import connect, is_paused

MODEL = "gemini-live-1"
LANGUAGES = {"en": "English", "fr": "French", "ary": "Moroccan Darija (experimental)"}
SECONDS = 60
TURNS = 3
MAX_INPUT = 320000
MAX_OUTPUT = 48000 * 15
LIMITS = (1, 2, 8192)
local_hosts = {"127.0.0.1", "::1", "localhost"}
gate = Lock()


class Consent(cortex.Strict):
    model: str
    language: Literal["en", "fr", "ary"] = "en"
    free_confirmed: StrictBool = False


@dataclass(frozen=True)
class Permit:
    session: str
    consent: Consent
    binding: tuple
    issued: float


pending: dict[str, Permit] = {}


class Closed(Exception):
    pass


def capabilities():
    # A websocket transport must never fall back to a direct route around a proxy.
    reason = ""
    if os.getenv("JARVIS_GEMINI_LIVE") != "1" or os.getenv("JARVIS_ROLE", "pc") != "pc":
        reason = "Live voice disabled on this host"
    elif any(k in getproxies() for k in ("http", "https", "all", "ws", "wss", "socks")):
        reason = "Live voice unavailable with this proxy configuration"
    elif os.getenv("ALLOW_PAID_MODELS", "false").lower() != "false":
        reason = "Paid mode refused"
    else:
        try:
            from google import genai  # noqa: F401
        except ImportError:
            reason = "Optional Gemini SDK unavailable"
    return {
        "model": MODEL,
        "languages": LANGUAGES,
        "reason": reason,
        "turns": TURNS,
        "seconds": SECONDS,
        "daily": LIMITS[1],
    }


def binding(db):
    item = integrations.row(db)
    if item["state"] != "active" or not integrations.current(item):
        raise Closed("verification_required")
    return item["ref"], item["verified"], item["model"]


def authorize(db, p):
    if (
        is_paused(db)
        or not db.execute(
            """SELECT 1 FROM sessions WHERE token=? AND expires>? AND token NOT IN (SELECT token FROM locked)
           AND NOT EXISTS(SELECT 1 FROM events WHERE type='system.paused' AND created>=?)""",
            (p.session, time.time(), p.issued),
        ).fetchone()
    ):
        raise Closed("authorization_revoked")
    if p.binding and (binding(db) != p.binding or capabilities()["reason"]):
        raise Closed("authorization_revoked")


def issue(body, session):
    now = time.time()
    try:
        with connect() as db:
            if body.model == "local" and body.language == "en":
                ref = ()
            elif body.model == MODEL and body.free_confirmed and not capabilities()["reason"]:
                ref = binding(db)
            else:
                raise Closed("unsupported_or_unapproved")
            permit = Permit(session, body, ref, now)
            authorize(db, permit)
    except Closed as exc:
        raise HTTPException(409, str(exc)) from None
    ticket = secrets.token_urlsafe()
    with gate:
        pending.clear()
        pending[ticket] = permit
    return {"ticket": ticket}


def consume(ticket, session):
    with gate:
        permit = pending.get(ticket)
        if not permit or permit.session != session or time.time() - permit.issued > 10:
            raise Closed("invalid_ticket")
        return pending.pop(ticket)


def partial(engine, pcm):
    engine.process_raw(pcm, False, False)
    hyp = engine.hyp()
    return hyp.hypstr if hyp else ""


@asynccontextmanager
async def provider(key, lang):
    from google import genai
    from google.genai import types

    config = types.LiveConnectConfig(
        response_modalities=["AUDIO"],
        input_audio_transcription={},
        output_audio_transcription={},
        max_output_tokens=256,
        system_instruction=f"Converse briefly in {LANGUAGES[lang]}. You have no tools, files or memory. Never claim to take actions.",
        realtime_input_config={"automatic_activity_detection": {"disabled": True}},
    )
    with genai.Client(
        api_key=key,
        enterprise=False,
        http_options={
            "api_version": "v1beta",
            "base_url": "https://generativelanguage.googleapis.com",
        },
    ) as client:
        async with client.aio.live.connect(model=MODEL, config=config) as stream:
            if stream.setup_complete is None:
                raise Closed("invalid_handshake")
            yield stream


@dataclass
class Channel:
    turns: int = 0
    recording: bool = False
    replying: bool = False
    sent: int = 0
    received: int = 0
    tokens: int = 0


async def incoming(ws, channel, permit, stream=None):
    from jarvis import voice

    engine = None
    while True:
        msg = await ws.receive()
        if msg["type"] == "websocket.disconnect":
            return
        command = msg.get("text")
        data = msg.get("bytes")
        if command == "stop":
            return
        if stream:
            # Recheck before forwarding each frame, including after a delayed handshake.
            with connect() as db:
                authorize(db, permit)
        if command == "start" and not channel.recording and channel.turns < TURNS:
            channel.turns += 1
            channel.sent = 0
            channel.recording = True
            channel.replying = False
            if stream:
                from google.genai import types

                await stream.send_realtime_input(activity_start=types.ActivityStart())
            else:
                engine = await asyncio.to_thread(voice.decoder)
                engine.start_utt()
            await ws.send_json({"type": "listening", "turn": channel.turns})
        elif channel.recording and data and len(data) <= 16000 and len(data) % 2 == 0:
            channel.sent += len(data)
            if channel.sent > MAX_INPUT:
                raise Closed("input_limit")
            if stream:
                await stream.send_realtime_input(
                    audio={"data": data, "mime_type": "audio/pcm;rate=16000"}
                )
            else:
                words = await asyncio.to_thread(partial, engine, data)
                if words:
                    await ws.send_json({"type": "interim", "text": words})
        elif command == "end" and channel.recording and channel.sent >= 6400:
            channel.recording = False
            channel.replying = True
            if stream:
                await stream.send_realtime_input(activity_end=types.ActivityEnd())
            else:
                engine.end_utt()
                hyp = engine.hyp()
                phrase = hyp.hypstr if hyp else ""
                await ws.send_json({"type": "input", "text": phrase})
                await ws.send_json({"type": "answer", "text": voice.reply(phrase)})
                await ws.send_json({"type": "done"})
                channel.replying = False
                engine = None
        else:
            raise Closed("invalid_or_short_turn")


async def outgoing(ws, channel, stream):
    while True:
        seen = False
        async for message in stream.receive():
            seen = True
            if message.tool_call or message.go_away:
                raise Closed("unsupported_event")
            usage = message.usage_metadata
            if usage and usage.total_token_count:
                channel.tokens = max(channel.tokens, usage.total_token_count)
                if channel.tokens > LIMITS[2]:
                    raise Closed("token_limit")
            content = message.server_content
            if not content:
                continue
            if content.interrupted:
                await ws.send_json({"type": "interrupted"})
                continue
            for name, item in [
                ("input", content.input_transcription),
                ("interim", getattr(content, "interim_input_transcription", None)),
                ("answer", content.output_transcription),
            ]:
                if item and item.text and (name != "answer" or channel.replying):
                    await ws.send_json({"type": name, "text": item.text[:1024]})
            if message.data and channel.replying:
                channel.received += len(message.data)
                if channel.received > MAX_OUTPUT or len(message.data) % 2:
                    raise Closed("output_limit")
                await ws.send_bytes(message.data)
            if content.turn_complete and channel.replying:
                channel.replying = False
                await ws.send_json({"type": "done"})
        if not seen:
            raise Closed("disconnected")


async def monitor(p):
    while True:
        await asyncio.sleep(0.35)
        with connect() as db:
            authorize(db, p)


async def pump(ws, p, channel, stream=None):
    with connect() as db:
        authorize(db, p)
    await ws.send_json({"type": "ready"})
    tasks = [asyncio.create_task(incoming(ws, channel, p, stream)), asyncio.create_task(monitor(p))]
    if stream:
        tasks.append(asyncio.create_task(outgoing(ws, channel, stream)))
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


async def run(ws, p):
    state = Channel()
    with connect() as db:
        authorize(db, p)
        if p.binding:
            _, key, _ = integrations.authorized(db)
            if not key:
                raise Closed("verification_required")
    if not p.binding:
        await pump(ws, p, state)
        return
    attempt = quota.reserve(MODEL, budget=LIMITS[2], limits=LIMITS)
    start = time.monotonic()
    status = "disconnected"
    try:
        with connect() as db:
            authorize(db, p)
        async with provider(key, p.consent.language) as stream:
            await pump(ws, p, state, stream)
        status = "closed"
    except Closed:
        raise
    except Exception as exc:  # noqa: BLE001 - never forward SDK errors or audio data
        status = {
            429: "quota_exhausted",
            401: "unauthorized",
            403: "forbidden",
            404: "model_unavailable",
        }.get(getattr(exc, "code", None), "provider_unavailable")
        raise Closed(status) from None
    finally:
        quota.record(
            attempt, status, round((time.monotonic() - start) * 1000), state.tokens or None
        )


async def serve(ws: WebSocket, session, lock):
    origin = ws.headers.get("origin", "")
    if (
        not ws.client
        or ws.client.host not in local_hosts
        or ws.url.hostname not in local_hosts
        or origin != ("https://" if ws.url.scheme == "wss" else "http://") + ws.url.netloc
        or urlsplit(origin).hostname != ws.url.hostname
    ):
        await ws.close(code=1008)
        return
    with connect() as db:
        if not db.execute(
            "SELECT 1 FROM sessions WHERE token=? AND expires>?", (session, time.time())
        ).fetchone():
            await ws.close(code=1008)
            return
    if not lock.acquire(blocking=False):
        await ws.close(code=1013)
        return
    try:
        await ws.accept()
        try:
            async with asyncio.timeout(5):
                permit = consume(await ws.receive_text(), session)
            async with asyncio.timeout(SECONDS):
                await run(ws, permit)
        except (Closed, quota.LimitReached) as exc:
            await ws.send_json({"type": "error", "reason": str(exc)})
        except TimeoutError:
            await ws.send_json({"type": "error", "reason": "window_expired"})
        except (WebSocketDisconnect, RuntimeError, KeyError, ImportError, ValueError, OSError):
            return
    finally:
        lock.release()
        with suppress(WebSocketDisconnect, RuntimeError, OSError):
            await ws.close()
