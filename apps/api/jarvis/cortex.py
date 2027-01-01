"""Cortex is a projection of local records. Only explicit links are traversed."""

import hashlib
import json
import math
import re
import time
import unicodedata
from collections import Counter, defaultdict
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from jarvis.core import uid
from jarvis.db import connect, event, is_paused
from jarvis.events import trace
from jarvis.privacy import check_private

router = APIRouter()
Kind = Literal[
    "fact", "preference", "project", "decision", "person", "note", "source", "handoff", "lead"
]
Relation = Literal[
    "related",
    "depends on",
    "cites",
    "works with",
    "supersedes",
    "duplicate",
    "conflict",
    "about",
    "provided",
]


def records(db, ids=None):
    # Avoid SQL concatenation and search indexes over private fields.
    items = {}
    for row in db.execute(
        """SELECT n.*,m.subject,m.value,m.source,m.expires,t.title,t.due,t.status,
      c.content,c.role,tm.thread FROM nodes n
      LEFT JOIN memories m ON m.id=n.id LEFT JOIN tasks t ON t.id=n.id
      LEFT JOIN messages c ON c.id=n.id LEFT JOIN thread_messages tm ON tm.message=n.id
      WHERE (m.expires IS NULL OR m.expires>?) AND (? IS NULL OR n.id IN (SELECT value FROM json_each(?)))
      ORDER BY n.updated DESC,n.rowid DESC""",
        (time.time(), None if ids is None else 1, json.dumps(ids)),
    ):
        item = dict(row)
        if row["kind"] == "task":
            item.update(subject=row["title"], value=row["status"], source="Tasks")
        if row["kind"] == "conversation":
            item.update(
                subject="You" if row["role"] == "user" else "JARVIS",
                value=row["content"],
                source="Chat",
            )
        for k in ("content", "title", "role", "status"):
            item.pop(k)
        items[row["id"]] = item
    return items


def links(db, items):
    return [
        dict(e)
        for e in db.execute("SELECT * FROM edges")
        if e["src"] in items and e["dst"] in items
    ]


@router.get("/cortex")
def graph():
    with connect() as db:
        db.execute("BEGIN")
        items = records(db)
        return {"nodes": list(items.values()), "edges": links(db, items)}


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Record(Strict):
    kind: Kind = "fact"
    subject: str = Field(min_length=1, max_length=100)
    value: str = Field(min_length=1, max_length=2000)
    source: str = Field(default="Owner", max_length=100)
    project: str = Field(default="", max_length=80)
    choice: Literal["review", "keep", "replace"] = "review"
    replace_id: str | None = None
    version: float | None = None
    tasks: list[str] = Field(default_factory=list, max_length=30)


def normalize(s):
    return " ".join(unicodedata.normalize("NFKC", s).casefold().split())


def save(db, body, key=None):
    check_private(body.subject, body.value, body.source)
    project = body.project.strip() or None
    if project:
        check_private(project)
    now = time.time()
    items = records(db)
    if key:
        current = items.get(key)
        if not current or current["kind"] in ("task", "conversation"):
            raise HTTPException(404, "Use the source to edit this record.")
        if any(
            k != key
            and not n["archived"]
            and n["project"] == project
            and n["kind"] == body.kind
            and normalize(n["subject"]) == normalize(body.subject)
            and normalize(n["value"]) == normalize(body.value)
            for k, n in items.items()
        ):
            raise HTTPException(409, "An identical record already exists. Review both originals.")
        if current["updated"] != body.version:
            raise HTTPException(409, "This memory changed. Reopen it first.")
    else:
        matches = [
            item
            for item in items.values()
            if item["project"] == project
            and item["kind"] == body.kind
            and not item["archived"]
            and normalize(item["subject"]) == normalize(body.subject)
        ]
        for item in matches:
            if normalize(item["value"]) == normalize(body.value):
                return {"id": item["id"], "duplicate": True}
        for item in matches:
            if body.choice == "review":
                linked = [
                    e["dst"] if e["src"] == item["id"] else e["src"]
                    for e in links(db, items)
                    if item["id"] in (e["src"], e["dst"]) and e["confirmed"]
                ]
                return {
                    "review": item,
                    "affected": [items[k]["subject"] for k in linked if items[k]["kind"] == "task"],
                }
            if (
                body.choice == "replace"
                and item["id"] == body.replace_id
                and item["updated"] == body.version
            ):
                key = item["id"]
                break
        if body.choice == "replace" and not key:
            raise HTTPException(409, "Review the changed memory again.")
    if key:
        db.execute(
            "UPDATE memories SET subject=?,value=?,source=?,updated=? WHERE id=?",
            (body.subject, body.value, body.source, now, key),
        )
        db.execute(
            "UPDATE approvals SET status='changed' WHERE target=? AND status='pending'", (key,)
        )
        event(db, "memory.updated", key)
    else:
        key = uid()
        db.execute(
            "INSERT INTO memories VALUES(?,?,?,?,?,?,NULL)",
            (key, body.subject, body.value, body.source, now, now),
        )
        event(db, "memory.created", key)
    db.execute(
        "UPDATE nodes SET kind=?,project=?,updated=? WHERE id=?", (body.kind, project, now, key)
    )
    for task in body.tasks:
        if task not in items or items[task]["kind"] != "task":
            raise HTTPException(422, "Unknown task")
        db.execute(
            "INSERT OR IGNORE INTO edges VALUES(?,?,?,'owner',1,?)", (key, task, "about", now)
        )
    return {"id": key}


@router.post("/cortex")
def create(body: Record):
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        return save(db, body)


@router.put("/cortex/{key}")
def edit(key: str, body: Record):
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        return save(db, body, key)


class Flags(Strict):
    pinned: bool | None = None
    archived: bool | None = None
    project: str | None = Field(default=None, max_length=80)


@router.patch("/cortex/{key}")
def flags(key: str, body: Flags):
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        if body.project and body.project.strip():
            check_private(body.project)
        if not db.execute("SELECT 1 FROM nodes WHERE id=?", (key,)).fetchone():
            raise HTTPException(404)
        for column, value in body.model_dump(exclude_none=True).items():
            if column == "project":
                value = value.strip() or None
                db.execute("DELETE FROM edges WHERE confirmed=0 AND (src=? OR dst=?)", (key, key))
            db.execute(
                f"UPDATE nodes SET {column}=?,updated=? WHERE id=?", (value, time.time(), key)
            )
        db.execute(
            "UPDATE approvals SET status='changed' WHERE target=? AND status='pending'", (key,)
        )
        event(db, "cortex.updated", key)
    return {"id": key}


class Link(Strict):
    src: str
    dst: str
    relation: Relation
    remove: bool = False


@router.post("/links")
def link(body: Link):
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        items = records(db)
        if body.src == body.dst or body.src not in items or body.dst not in items:
            raise HTTPException(422, "Select two current records.")
        if body.relation == "provided" and not body.remove:
            raise HTTPException(422, "Only an approved request creates a provided source.")
        args = (body.src, body.dst, body.relation)
        if body.remove:
            db.execute("DELETE FROM edges WHERE src=? AND dst=? AND relation=?", args)
        else:
            db.execute(
                """INSERT INTO edges VALUES(?,?,?,'owner',1,?) ON CONFLICT(src,dst,relation)
              DO UPDATE SET confirmed=1,provenance='owner',created=excluded.created""",
                (*args, time.time()),
            )
        trace(
            db,
            "cortex.link",
            body.src,
            [body.src, body.dst],
            [] if body.remove else [body.model_dump()],
        )
    return {"ok": True}


# Small auditable multilingual concept vocabulary. No model download or telemetry.
GROUPS = [
    "deadline due échéance limite موعد",
    "meeting meeting réunion rendezvous appointment اجتماع",
    "project projet projet مشروع",
    "task tasks tâche tâches reminder reminders rappel rappels تذكير",
    "work job travail خدمة",
    "customer client prospect lead زبون",
    "study course cours révision revision دراسة",
    "payment invoice facture paiement bill فاتورة",
    "email mail courriel بريد",
    "code coding développement programming logiciel",
    "exam exams examen امتحان",
    "design interface maquette prototype",
    "fix bug issue défaut erreur error",
]
CONCEPT = {w: group.split()[0] for group in GROUPS for w in group.split()}


def terms(text):
    return Counter(CONCEPT.get(w, w) for w in re.findall(r"\w+", normalize(text)) if len(w) > 1)


def similarity(a, b):
    dot = sum(v * b[k] for k, v in a.items())
    return dot / math.sqrt(max(1, sum(v * v for v in a.values()) * sum(v * v for v in b.values())))


class Query(Strict):
    query: str = Field(min_length=1, max_length=300)
    project: str = Field(default="", max_length=80)
    semantic: bool = True
    all_projects: bool = False


@router.post("/recall")
def recall(body: Query):
    check_private(body.query)
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        items = {
            k: v
            for k, v in records(db).items()
            if not v["archived"] and (body.all_projects or v["project"] in (body.project, None))
        }
        query = normalize(body.query)
        vector = terms(query)
        scores = {}
        for key, n in items.items():
            text = n["subject"] + " " + n["value"]
            if query in ("where was i?", "where was i", "où en étais-je"):
                if n["kind"] == "handoff":
                    scores[key] = 1
                continue
            score = int(query in normalize(text)) + (
                similarity(vector, terms(text)) if body.semantic else 0
            )
            if score >= 0.12:
                scores[key] = score
        hits = sorted(
            scores, key=lambda k: (scores[k], items[k]["pinned"], items[k]["updated"]), reverse=True
        )[:5]
        if query in ("where was i?", "where was i", "où en étais-je"):
            hits = [max(scores, key=lambda k: items[k]["updated"])] if scores else []
        chosen = dict.fromkeys(hits)
        traversed = []
        for edge in links(db, items):
            if not edge["confirmed"] or edge["relation"] in (
                "conflict",
                "duplicate",
                "supersedes",
                "provided",
            ):
                continue
            a, b = edge["src"], edge["dst"]
            if (a in hits or b in hits) and len(chosen) < 8:
                chosen[a] = chosen[b] = None
                traversed.append(edge)
        cited = [items[k] for k in chosen]
        cursor = trace(db, "cortex.recalled", "local", list(chosen), traversed)
        return {"event_id": cursor, "citations": cited, "edges": traversed, "direct": hits}


@router.post("/consolidate")
def consolidate():
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        if is_paused(db):
            raise HTTPException(409, "Jobs paused")
        buckets: dict = defaultdict(list)
        count = 0
        items = records(db)
        vectors = {}
        for key, item in items.items():
            if item["archived"] or item["kind"] == "conversation":
                continue
            subject = normalize(item["subject"])
            vec = terms(subject + " " + item["value"])
            vectors[key] = vec
            candidates = set()
            for tag in ["=" + subject, *sorted(vec)[:12]]:
                bucket = buckets[item["project"], tag]
                candidates.update(bucket[-10:])
                bucket.append(key)
            for other in sorted(candidates):
                match = items[other]
                if subject == normalize(match["subject"]) and item["kind"] == match["kind"]:
                    relation = (
                        "duplicate"
                        if normalize(item["value"]) == normalize(match["value"])
                        else "conflict"
                    )
                    reason = "same subject"
                elif similarity(vec, vectors[other]) >= 0.65:
                    relation, reason = "related", "concept overlap"
                else:
                    continue
                src, dst = sorted((key, other))
                count += db.execute(
                    "INSERT OR IGNORE INTO edges VALUES(?,?,?,?,0,?)",
                    (src, dst, relation, reason, time.time()),
                ).rowcount
                if count >= 100:
                    break
            if count >= 100:
                break
        event(db, "cortex.consolidated", "local")
        return {"suggested": count}


class Thread(Strict):
    name: str = Field(min_length=1, max_length=80)
    project: str = Field(default="", max_length=80)


@router.get("/threads")
def threads():
    with connect() as db:
        return [dict(r) for r in db.execute("SELECT * FROM threads ORDER BY created DESC")]


@router.post("/threads")
def new_thread(body: Thread):
    check_private(body.name)
    if body.project:
        check_private(body.project)
    with connect() as db:
        key = uid()
        db.execute(
            "INSERT INTO threads VALUES(?,?,?,?)",
            (key, body.name, body.project or None, time.time()),
        )
        event(db, "thread.created", key)
        return {"id": key}


def thread_review(db, key):
    row = db.execute("SELECT * FROM threads WHERE id=?", (key,)).fetchone()
    if not row:
        raise HTTPException(404)
    ids = [
        r[0]
        for r in db.execute(
            "SELECT message FROM thread_messages WHERE thread=? ORDER BY message", (key,)
        )
    ]
    return {
        "name": row["name"],
        "count": len(ids),
        "digest": hashlib.sha256(json.dumps([dict(row), ids]).encode()).hexdigest(),
        "memories": db.execute("SELECT count(*) FROM memories").fetchone()[0],
    }


@router.get("/threads/{key}")
def review(key: str):
    with connect() as db:
        return thread_review(db, key)


class Confirm(Strict):
    digest: str


@router.delete("/threads/{key}")
def delete_thread(key: str, body: Confirm):
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        if is_paused(db) or thread_review(db, key)["digest"] != body.digest:
            raise HTTPException(409, "Review this thread again.")
        db.execute(
            "DELETE FROM messages WHERE id IN (SELECT message FROM thread_messages WHERE thread=?)",
            (key,),
        )
        db.execute("DELETE FROM threads WHERE id=?", (key,))
        event(db, "thread.deleted", key)
    return {"ok": True}


def attach(db, key, conversation):
    if key is None:
        return
    row = db.execute("SELECT project FROM threads WHERE id=?", (key,)).fetchone()
    if not row:
        raise HTTPException(404, "Unknown thread.")
    db.execute(
        "INSERT INTO thread_messages SELECT id,? FROM messages WHERE conversation=?",
        (key, conversation),
    )
    db.execute(
        "UPDATE nodes SET project=? WHERE id IN (SELECT id FROM messages WHERE conversation=?)",
        (row[0], conversation),
    )
