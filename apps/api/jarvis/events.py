"""Replayable SQLite activity feed and authenticated SSE connection."""

import asyncio
import json
import time
from collections.abc import AsyncIterator

from fastapi import Request
from starlette.concurrency import run_in_threadpool

from jarvis.db import connect, event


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
        result = [dict(row) for row in data]
        if result:
            by_id = {r["id"]: r for r in result}
            for ref in db.execute(
                """SELECT a.* FROM atlas_activity a
                JOIN nodes s ON s.id=a.src AND s.updated=a.revision AND s.archived=0
                LEFT JOIN nodes t ON t.id=a.dst AND t.updated=a.target_revision AND t.archived=0
                LEFT JOIN edges e ON e.src=a.src AND e.dst=a.dst AND e.relation=a.relation
                WHERE event_id BETWEEN ? AND ? AND (a.dst IS NULL OR
                    (t.id IS NOT NULL AND e.confirmed AND e.created=a.edge_created))
                AND NOT EXISTS(SELECT 1 FROM memories m WHERE m.id IN (a.src,a.dst) AND m.expires<=?)
                ORDER BY event_id,position""",
                (result[0]["id"], result[-1]["id"], time.time()),
            ):
                by_id[ref["event_id"]].setdefault("trace", []).append(dict(ref))
        return result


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


def trace(db, kind, key, ids, edges=()):
    """Only actual inputs and the traversed subset, in execution order."""
    event(db, kind, key)
    cursor = db.execute("SELECT last_insert_rowid()").fetchone()[0]
    for i, source in enumerate(dict.fromkeys(ids)):
        db.execute(
            """INSERT INTO atlas_activity SELECT ?,?,id,updated,NULL,NULL,NULL,NULL
            FROM nodes WHERE id=? AND archived=0""",
            (cursor, i, source),
        )
    for j, edge in enumerate(edges, len(ids)):
        db.execute(
            """INSERT INTO atlas_activity
            SELECT ?,?,s.id,s.updated,t.id,t.updated,e.relation,e.created FROM edges e
            JOIN nodes s ON s.id=e.src JOIN nodes t ON t.id=e.dst
            WHERE e.src=? AND e.dst=? AND e.relation=? AND e.confirmed=1""",
            (cursor, j, edge["src"], edge["dst"], edge["relation"]),
        )
    return cursor
