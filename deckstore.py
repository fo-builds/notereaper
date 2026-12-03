"""SQLite persistence layer for NoteReaper decks."""

import json
import os
import sqlite3
from datetime import datetime

# Shared connection used only when DB_PATH is ":memory:" so that all
# callers share the same in-memory database (each sqlite3.connect(":memory:")
# would otherwise open a fresh, empty database).
_mem_conn: sqlite3.Connection | None = None


def _db_path() -> str:
    return os.environ.get("NOTEREAPER_DB", "notereaper.db")


def _connect() -> sqlite3.Connection:
    global _mem_conn
    path = _db_path()
    if path == ":memory:":
        if _mem_conn is None:
            _mem_conn = sqlite3.connect(":memory:", check_same_thread=False)
            _mem_conn.row_factory = sqlite3.Row
        return _mem_conn
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def _is_mem() -> bool:
    return _db_path() == ":memory:"


def init_db():
    conn = _connect()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS decks (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            title       TEXT    NOT NULL,
            created_at  TEXT    NOT NULL,
            source_text TEXT    NOT NULL,
            json_blob   TEXT    NOT NULL
        )
        """
    )
    conn.commit()


def reset_db():
    """Drop and recreate the decks table (used in tests for isolation)."""
    conn = _connect()
    conn.execute("DROP TABLE IF EXISTS decks")
    conn.commit()
    init_db()


def save_deck(title: str, source_text: str, payload: dict) -> int:
    """Persist a deck and return its new id."""
    conn = _connect()
    cur = conn.execute(
        "INSERT INTO decks (title, created_at, source_text, json_blob) VALUES (?, ?, ?, ?)",
        (title, datetime.utcnow().isoformat(timespec="seconds"), source_text, json.dumps(payload)),
    )
    conn.commit()
    return cur.lastrowid


def list_decks():
    """Return all decks, most recent first, without the source text."""
    conn = _connect()
    rows = conn.execute(
        "SELECT id, title, created_at FROM decks ORDER BY id DESC"
    ).fetchall()
    return [dict(r) for r in rows]


def get_deck(deck_id: int):
    """Return a single deck as a dict, or None."""
    conn = _connect()
    row = conn.execute(
        "SELECT id, title, created_at, source_text, json_blob FROM decks WHERE id = ?",
        (deck_id,),
    ).fetchone()
    if row is None:
        return None
    d = dict(row)
    d["payload"] = json.loads(d.pop("json_blob"))
    return d
