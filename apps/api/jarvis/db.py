import os
import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager

from dotenv import load_dotenv

from jarvis import vault

load_dotenv(".env")

MIGRATIONS = [
    """
    CREATE TABLE sessions (token TEXT PRIMARY KEY, expires REAL NOT NULL);
    CREATE TABLE tasks (id TEXT PRIMARY KEY, title TEXT NOT NULL, due REAL NOT NULL,
      timezone TEXT NOT NULL, status TEXT NOT NULL, interval_seconds INTEGER);
    CREATE TABLE occurrences (id TEXT PRIMARY KEY, task_id TEXT NOT NULL REFERENCES tasks(id),
      due REAL NOT NULL, status TEXT NOT NULL, lease REAL, attempts INTEGER NOT NULL DEFAULT 0,
      UNIQUE(task_id,due));
    CREATE TABLE deliveries (occurrence_id TEXT PRIMARY KEY REFERENCES occurrences(id), created REAL NOT NULL);
    CREATE TABLE events (id INTEGER PRIMARY KEY AUTOINCREMENT, type TEXT NOT NULL,
      object_id TEXT NOT NULL, created REAL NOT NULL);
    CREATE TABLE messages (id TEXT PRIMARY KEY, conversation TEXT NOT NULL, role TEXT NOT NULL,
      content TEXT NOT NULL, created REAL NOT NULL);
    CREATE TABLE memories (id TEXT PRIMARY KEY, subject TEXT NOT NULL, value TEXT NOT NULL,
      source TEXT NOT NULL, created REAL NOT NULL, updated REAL NOT NULL);
    """,
    """
    CREATE TABLE approvals (id TEXT PRIMARY KEY, target TEXT NOT NULL, digest TEXT NOT NULL,
      expires REAL NOT NULL, status TEXT NOT NULL);
    ALTER TABLE memories ADD COLUMN expires REAL;
    """,
    """
    ALTER TABLE occurrences ADD COLUMN claim_token TEXT;
    ALTER TABLE occurrences ADD COLUMN retry_at REAL;
    CREATE INDEX occurrence_schedule ON occurrences(status,due);
    CREATE INDEX event_kind ON events(type,id);
    CREATE INDEX expiry ON memories(expires);
    CREATE TABLE worker_status (id INTEGER PRIMARY KEY CHECK (id=1), last_seen REAL NOT NULL);
    """,
    """
    CREATE TABLE bot_updates (
        scope TEXT NOT NULL, update_id INTEGER NOT NULL, received REAL NOT NULL,
        status TEXT NOT NULL, PRIMARY KEY(scope, update_id));
    CREATE INDEX bot_cursor ON bot_updates(scope,received);
    """,
    """
    CREATE TABLE bot_notifications (
        occurrence_id TEXT PRIMARY KEY REFERENCES occurrences(id),
        scope TEXT NOT NULL, consent TEXT NOT NULL, status TEXT NOT NULL,
        expires REAL NOT NULL, message_id INTEGER);
    CREATE INDEX bot_due ON bot_notifications(scope,status,expires);
    CREATE TABLE bot_status(id INTEGER PRIMARY KEY CHECK(id=1), last_poll REAL NOT NULL,
        reminders INTEGER NOT NULL);
    """,
    """
    CREATE TABLE model_attempts (
        id INTEGER PRIMARY KEY, model TEXT NOT NULL, started REAL NOT NULL,
        reserved_tokens INTEGER NOT NULL, result TEXT NOT NULL DEFAULT 'unknown',
        reported_tokens INTEGER, cooldown_until REAL, latency_ms INTEGER);
    CREATE INDEX model_window ON model_attempts(model,started);
    """,
    """
    CREATE TABLE bot_reviews(
        occurrence_id TEXT PRIMARY KEY REFERENCES bot_notifications(occurrence_id),
        preview_hash TEXT NOT NULL, allow_hash TEXT NOT NULL, deny_hash TEXT NOT NULL,
        preview_id INTEGER);
    CREATE INDEX bot_previews ON bot_reviews(preview_id);
    CREATE TRIGGER forget_review AFTER UPDATE OF status ON bot_notifications
        WHEN old.status='review' AND new.status!='review'
        BEGIN DELETE FROM bot_reviews WHERE occurrence_id=new.occurrence_id; END;
    INSERT INTO events(type,object_id,created)
        SELECT 'telegram.revoked',occurrence_id,strftime('%s','now') FROM bot_notifications WHERE status='pending';
    UPDATE bot_notifications SET status='revoked' WHERE status='pending';
    """,
    """
    ALTER TABLE bot_status ADD COLUMN voice_queries INTEGER NOT NULL DEFAULT 0;
    """,
    """
    CREATE TABLE devices(
        id TEXT PRIMARY KEY, label TEXT NOT NULL, state TEXT NOT NULL,
        code_hash TEXT UNIQUE, expires REAL NOT NULL, public_key TEXT UNIQUE,
        last_seen REAL, last_stamp INTEGER, cpu_count INTEGER, load_one REAL);
    """,
    """
    CREATE TABLE vault(ref TEXT PRIMARY KEY);
    CREATE TABLE nodes(id TEXT PRIMARY KEY,kind TEXT NOT NULL,project TEXT,pinned INTEGER DEFAULT 0,
        archived INTEGER DEFAULT 0,created REAL NOT NULL,updated REAL NOT NULL);
    CREATE TABLE edges(src TEXT REFERENCES nodes ON DELETE CASCADE,dst TEXT REFERENCES nodes ON DELETE CASCADE,
        relation TEXT,provenance TEXT,confirmed INTEGER,created REAL,PRIMARY KEY(src,dst,relation),CHECK(src!=dst));
    CREATE INDEX edge_dst ON edges(dst);
    CREATE TABLE threads(id TEXT PRIMARY KEY,name TEXT,project TEXT,created REAL);
    CREATE TABLE thread_messages(message TEXT PRIMARY KEY REFERENCES messages ON DELETE CASCADE,
        thread TEXT REFERENCES threads ON DELETE CASCADE);
    INSERT INTO nodes SELECT id,'fact',NULL,0,0,created,updated FROM memories;
    INSERT INTO nodes SELECT id,'task',NULL,0,0,unixepoch(),unixepoch() FROM tasks;
    INSERT INTO nodes SELECT id,'conversation',NULL,0,0,created,created FROM messages;
    CREATE TRIGGER memory_node AFTER INSERT ON memories BEGIN
        INSERT INTO nodes(id,kind,created,updated) VALUES(new.id,'fact',new.created,new.updated); END;
    CREATE TRIGGER memory_change AFTER UPDATE OF value,subject ON memories BEGIN
        UPDATE nodes SET updated=new.updated WHERE id=new.id;
        DELETE FROM edges WHERE confirmed=0 AND (src=new.id OR dst=new.id); END;
    CREATE TRIGGER forget_node AFTER DELETE ON memories BEGIN DELETE FROM nodes WHERE id=old.id; END;
    CREATE TRIGGER task_node AFTER INSERT ON tasks BEGIN
        INSERT INTO nodes(id,kind,created,updated) VALUES(new.id,'task',unixepoch(),unixepoch()); END;
    CREATE TRIGGER task_change AFTER UPDATE OF title,due,status ON tasks BEGIN
        UPDATE nodes SET updated=unixepoch() WHERE id=new.id;
        DELETE FROM edges WHERE confirmed=0 AND (src=new.id OR dst=new.id); END;
    CREATE TRIGGER forget_task AFTER DELETE ON tasks BEGIN DELETE FROM nodes WHERE id=old.id; END;
    CREATE TRIGGER message_node AFTER INSERT ON messages BEGIN
        INSERT INTO nodes(id,kind,created,updated) VALUES(new.id,'conversation',new.created,new.created); END;
    CREATE TRIGGER forget_message AFTER DELETE ON messages BEGIN DELETE FROM nodes WHERE id=old.id; END;
    """
    + "\n".join(vault.triggers()),
    """
    CREATE TABLE alerts(occurrence TEXT PRIMARY KEY REFERENCES deliveries(occurrence_id),
        available REAL NOT NULL,state TEXT NOT NULL DEFAULT 'open',revision INTEGER DEFAULT 0,
        announced INTEGER DEFAULT 0);
    CREATE TRIGGER notify_delivery AFTER INSERT ON deliveries BEGIN
        INSERT INTO alerts(occurrence,available) VALUES(new.occurrence_id,new.created); END;
    CREATE TABLE captures(request_id TEXT PRIMARY KEY,object_id TEXT);
    CREATE TABLE locked(token TEXT PRIMARY KEY REFERENCES sessions ON DELETE CASCADE);
    CREATE TABLE phone_actions(occurrence TEXT PRIMARY KEY REFERENCES alerts,
        revision INTEGER,done_hash TEXT,snooze_hash TEXT,expires REAL);
    """,
    """
    CREATE TABLE free_probe(model TEXT PRIMARY KEY, binding TEXT, verified REAL);
    CREATE TABLE previews(nonce TEXT PRIMARY KEY,digest TEXT,expires REAL);
    """,
    """
    CREATE TABLE delegated(task TEXT PRIMARY KEY REFERENCES tasks,host TEXT,authority TEXT,synced REAL,state TEXT,available REAL,remote_id TEXT);
    CREATE TABLE received(origin TEXT PRIMARY KEY,task TEXT UNIQUE REFERENCES tasks);
    CREATE TABLE briefs(scope TEXT PRIMARY KEY,zone TEXT,start INTEGER,end INTEGER,expires REAL,state TEXT);
    """,
    """
    CREATE TABLE atlas_activity(
        event_id INTEGER REFERENCES events ON DELETE CASCADE, position INTEGER,
        src TEXT REFERENCES nodes ON DELETE CASCADE, revision REAL, dst TEXT REFERENCES nodes ON DELETE CASCADE,
        target_revision REAL, relation TEXT, edge_created REAL, PRIMARY KEY(event_id,position));
    CREATE INDEX atlas_src ON atlas_activity(src);
    CREATE INDEX atlas_dst ON atlas_activity(dst);
    """,
    """
    CREATE TABLE integration(
        id INTEGER PRIMARY KEY CHECK(id=1), state TEXT DEFAULT 'first', ref TEXT, model TEXT,
        verified REAL, result TEXT, ticket TEXT, rpm INTEGER DEFAULT 1,rpd INTEGER DEFAULT 5,tpm INTEGER DEFAULT 2048);
    INSERT INTO integration(id) VALUES(1);
    """,
    """
    CREATE TABLE missions(id TEXT PRIMARY KEY,goal BLOB NOT NULL,kind TEXT,version INTEGER,state TEXT,
        created REAL,started REAL,ended REAL);
    CREATE TABLE steps(mission TEXT REFERENCES missions ON DELETE CASCADE,version INTEGER,
        num INTEGER,tool TEXT,source TEXT,revision REAL,weight INTEGER,deps TEXT,criteria TEXT,
        state TEXT,attempts INTEGER DEFAULT 0,started REAL,ended REAL,retry REAL,token TEXT,lease REAL,
        proof BLOB,PRIMARY KEY(mission,version,num));
    CREATE INDEX available_steps ON steps(state, retry);
    CREATE TABLE mission_log(mission TEXT REFERENCES missions ON DELETE CASCADE,version INTEGER,
        num INTEGER,action TEXT,at REAL);
    """,
    """
    CREATE TABLE agent_grants(mission TEXT PRIMARY KEY REFERENCES missions ON DELETE CASCADE,
        scope BLOB NOT NULL,approval TEXT,expires REAL NOT NULL,approved REAL,dispatched REAL,reason TEXT,
        intent TEXT,delivered REAL);
    CREATE TABLE agent_results(mission TEXT REFERENCES missions ON DELETE CASCADE,version INTEGER,
        tool TEXT,artifact BLOB NOT NULL,PRIMARY KEY(mission,version,tool));
    """,
    """
    ALTER TABLE integration ADD COLUMN probe_http INTEGER;
    ALTER TABLE integration ADD COLUMN probe_latency INTEGER;
    ALTER TABLE integration ADD COLUMN checked REAL;
    """,
]


@contextmanager
def connect(path: str | None = None) -> Iterator[sqlite3.Connection]:
    db = sqlite3.connect(path or os.getenv("JARVIS_DB") or "./jarvis.sqlite", timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    try:
        db.execute("PRAGMA secure_delete=ON")
        db.execute("PRAGMA temp_store=MEMORY")
        vault.bind(db)
        with db:
            yield db
    finally:
        db.close()


def enable_wal(db: sqlite3.Connection) -> None:
    # Concurrent first opens can race when SQLite upgrades its journal lock.
    # This PRAGMA can report BUSY immediately despite the connection timeout.
    deadline = time.monotonic() + 10
    delay = 0.01
    while True:
        try:
            mode = db.execute("PRAGMA journal_mode=WAL").fetchone()[0]
            if mode != "wal":
                raise RuntimeError("SQLite WAL mode is unavailable.")
            return
        except sqlite3.OperationalError as exc:
            if (
                getattr(exc, "sqlite_errorcode", None) != sqlite3.SQLITE_BUSY
                or time.monotonic() >= deadline
            ):
                raise
            time.sleep(delay)
            delay = min(0.25, 2 * delay)


def migrate(path: str | None = None) -> None:
    with connect(path) as db:
        enable_wal(db)
        db.execute("BEGIN IMMEDIATE")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version > len(MIGRATIONS):
            raise RuntimeError("Database schema is newer than this build.")
        for i in range(version, len(MIGRATIONS)):
            statement = ""
            for line in MIGRATIONS[i].splitlines(keepends=True):
                statement += line
                if sqlite3.complete_statement(statement):
                    db.execute(statement)
                    statement = ""
            if statement.strip():
                raise RuntimeError("Incomplete database migration")
            if i == 9:
                vault.bind(db, create=True)
            db.execute(f"PRAGMA user_version={i + 1}")
        if 0 < version < 10:
            db.commit()
            db.execute("PRAGMA wal_checkpoint(TRUNCATE)")


def event(db: sqlite3.Connection, kind: str, obj: str) -> None:
    db.execute("INSERT INTO events(type,object_id,created) VALUES(?,?,?)", (kind, obj, time.time()))


def is_paused(db: sqlite3.Connection) -> bool:
    row = db.execute(
        "SELECT type FROM events WHERE type IN ('system.paused','system.resumed') ORDER BY id DESC LIMIT 1"
    ).fetchone()
    return bool(row and row["type"] == "system.paused")


def paused() -> bool:
    with connect() as db:
        return is_paused(db)
