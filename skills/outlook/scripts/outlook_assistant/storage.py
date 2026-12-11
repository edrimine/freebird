import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from .common import OutlookError, dumps, now

SCHEMA = """
CREATE TABLE metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE messages(id TEXT PRIMARY KEY, metadata TEXT NOT NULL, body TEXT,
 version TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'pending', classification TEXT,
 processed_at TEXT, original_folder TEXT);
CREATE TABLE memberships(message_id TEXT REFERENCES messages(id), folder TEXT,
 present INTEGER NOT NULL, PRIMARY KEY(message_id,folder));
CREATE TABLE sync_state(folder TEXT PRIMARY KEY, cursor TEXT, initial_url TEXT NOT NULL,
 last_success TEXT, error TEXT);
CREATE TABLE items(id TEXT PRIMARY KEY, data TEXT NOT NULL, revision INTEGER NOT NULL,
 identity_key TEXT UNIQUE, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE sources(item_id TEXT REFERENCES items(id), message_id TEXT REFERENCES messages(id),
 evidence TEXT NOT NULL, PRIMARY KEY(item_id,message_id));
CREATE TABLE relationships(source_id TEXT REFERENCES items(id), target_id TEXT REFERENCES items(id),
 kind TEXT NOT NULL, PRIMARY KEY(source_id,target_id,kind));
CREATE TABLE revisions(seq INTEGER PRIMARY KEY AUTOINCREMENT, item_id TEXT REFERENCES items(id),
 revision INTEGER, before_data TEXT, after_data TEXT, reason TEXT NOT NULL, actor TEXT NOT NULL,
 created_at TEXT NOT NULL);
CREATE TABLE overrides(item_id TEXT REFERENCES items(id), field TEXT, value TEXT NOT NULL,
 reason TEXT NOT NULL, created_at TEXT NOT NULL, PRIMARY KEY(item_id,field));
CREATE TABLE reviews(id INTEGER PRIMARY KEY AUTOINCREMENT, item_id TEXT REFERENCES items(id),
 message_id TEXT REFERENCES messages(id), reason TEXT NOT NULL, resolved INTEGER DEFAULT 0,
 created_at TEXT NOT NULL);
CREATE TABLE preferences(id TEXT PRIMARY KEY, data TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE runs(id TEXT PRIMARY KEY, kind TEXT NOT NULL, started_at TEXT NOT NULL,
 completed_at TEXT, status TEXT NOT NULL, detail TEXT);
CREATE TABLE batches(id TEXT PRIMARY KEY, payload_hash TEXT NOT NULL, result TEXT NOT NULL);
CREATE INDEX message_state_idx ON messages(state);
CREATE INDEX revisions_time_idx ON revisions(created_at);
"""


@contextmanager
def writer_lock(data_dir):
    path = Path(data_dir)
    path.mkdir(parents=True, exist_ok=True)
    handle = (path / ".writer.lock").open("a+b")
    locked = False
    try:
        handle.seek(0, os.SEEK_END)
        if not handle.tell():
            handle.write(b"0")
            handle.flush()
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            locked = True
        except OSError:
            raise OutlookError("busy", "Another writer is active; retry after it finishes.") from None
        yield
    finally:
        if locked:
            handle.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_UN)
        handle.close()


def connect(data_dir, readonly=False):
    path = Path(data_dir) / "outlook.db"
    if readonly:
        if not path.exists():
            raise OutlookError("not_initialized", "Run init first; read commands never create a database.")
        db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    else:
        Path(data_dir).mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA busy_timeout=5000")
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version == 0 and not readonly:
        db.executescript("BEGIN IMMEDIATE;\n" + SCHEMA + "\nPRAGMA user_version=1; COMMIT;")
    elif version != 1:
        db.close()
        raise OutlookError("schema_version", "Unsupported database version; back up before migrating.")
    if readonly:
        db.execute("PRAGMA query_only=ON")
    return db


def stage(db, message, folder):
    old = db.execute("SELECT version FROM messages WHERE id=?", (message["id"],)).fetchone()
    if old is None:
        db.execute("INSERT INTO messages(id,metadata,body,version,original_folder) VALUES(?,?,?,?,?)",
                   (message["id"], dumps(message["metadata"]), message["body"], message["version"],
                    message["metadata"].get("parentFolderId") or folder))
    elif old["version"] != message["version"]:
        db.execute("UPDATE messages SET metadata=?,body=?,version=?,state='pending',classification=NULL,processed_at=NULL WHERE id=?",
                   (dumps(message["metadata"]), message["body"], message["version"], message["id"]))
    db.execute("INSERT INTO memberships VALUES(?,?,1) ON CONFLICT(message_id,folder) DO UPDATE SET present=1",
               (message["id"], folder))


def item_view(db, row):
    result = json.loads(row["data"])
    result.update(id=row["id"], revision=row["revision"], created_at=row["created_at"], updated_at=row["updated_at"])
    result["sources"] = [dict(r) for r in db.execute("SELECT message_id,evidence FROM sources WHERE item_id=?", (row["id"],))]
    return result


def get_item(db, item_id):
    row = db.execute("SELECT * FROM items WHERE id=?", (item_id,)).fetchone()
    if row is None:
        raise OutlookError("not_found", "Tracked item not found.")
    return item_view(db, row)


def message_view(row):
    result = dict(row)
    result["metadata"] = json.loads(result["metadata"])
    if result["classification"]:
        result["classification"] = json.loads(result["classification"])
    return result


def status(db):
    return {"messages": {r[0]: r[1] for r in db.execute("SELECT state,count(*) FROM messages GROUP BY state")},
            "items": db.execute("SELECT count(*) FROM items").fetchone()[0],
            "unresolved_reviews": db.execute("SELECT count(*) FROM reviews WHERE resolved=0").fetchone()[0],
            "sources": [dict(r) for r in db.execute("SELECT folder,last_success,error FROM sync_state")],
            "recent_runs": [dict(r) for r in db.execute("SELECT * FROM runs ORDER BY started_at DESC LIMIT 10")],
            "mailbox_mutations_supported": False}
