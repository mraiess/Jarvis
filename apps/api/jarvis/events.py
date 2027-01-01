"""Replayable SQLite activity feed and authenticated SSE connection."""

import asyncio
import json
import time
from collections.abc import AsyncIterator

from fastapi import Request
from starlette.concurrency import run_in_threadpool

from jarvis.db import connect


def fetch_events(after: int | None = None, token: str | None = None) -> list[dict] | None:
    with connect() as db:
        if (
            token
            and not db.execute(
                "SELECT 1 FROM sessions WHERE token=? AND expires>? AND token NOT IN (SELECT token FROM locked)",
                (token, time.time()),
            ).fetchone()
        ):
            return None
        if after is None:
            data = db.execute(
                "SELECT * FROM (SELECT * FROM events ORDER BY id DESC LIMIT 200) ORDER BY id"
            )
        else:
            data = db.execute("SELECT * FROM events WHERE id>? ORDER BY id LIMIT 200", (after,))
        return [dict(row) for row in data]


async def stream(request: Request, cursor: int, token: str) -> AsyncIterator[str]:
    while not await request.is_disconnected():
        records = await run_in_threadpool(fetch_events, cursor, token)
        if records is None:
            yield "event: signout\ndata: {}\n\n"
            return
        for record in records:
            cursor = record["id"]
            yield f"id: {cursor}\ndata: {json.dumps(record)}\n\n"
        if len(records) < 200:
            yield ": connected\n\n"
            await asyncio.sleep(1.5)
