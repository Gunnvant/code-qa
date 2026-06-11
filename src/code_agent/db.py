"""SQLite persistence for chat sessions."""

import logging
import os
import sqlite3
import uuid
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

INIT_SQL = """
CREATE TABLE IF NOT EXISTS sessions (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    uuid       TEXT UNIQUE NOT NULL,
    repo_path  TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS messages (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    role       TEXT NOT NULL CHECK(role IN ('user', 'assistant', 'system')),
    content    TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id);
"""


def _default_db_path() -> str:
    base = os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")
    dir_path = Path(base) / "code-agent"
    dir_path.mkdir(parents=True, exist_ok=True)
    return str(dir_path / "code-agent.db")


def get_db_path(configured_path: str | None = None) -> str:
    return configured_path or _default_db_path()


def init_db(db_path: str | None = None) -> None:
    path = get_db_path(db_path)
    logger.info("Initialising database at %s", path)
    with sqlite3.connect(path) as conn:
        conn.executescript(INIT_SQL)
        conn.commit()


def _conn(db_path: str | None = None) -> sqlite3.Connection:
    path = get_db_path(db_path)
    return sqlite3.connect(path)


def create_session(repo_path: str, db_path: str | None = None) -> str:
    """Create a new session record and return its uuid."""
    sess_uuid = f"sess_{uuid.uuid4().hex[:8]}"
    repo = str(Path(repo_path).resolve())
    with _conn(db_path) as conn:
        conn.execute(
            "INSERT INTO sessions (uuid, repo_path) VALUES (?, ?)",
            (sess_uuid, repo),
        )
        conn.commit()
    logger.info("Created session %s for %s", sess_uuid, repo)
    return sess_uuid


def save_message(
    session_uuid: str, role: str, content: str, db_path: str | None = None
) -> None:
    """Persist a single chat message."""
    with _conn(db_path) as conn:
        cursor = conn.execute("SELECT id FROM sessions WHERE uuid = ?", (session_uuid,))
        row = cursor.fetchone()
        if row is None:
            raise ValueError(f"Session {session_uuid} not found")
        session_id = row[0]
        conn.execute(
            "INSERT INTO messages (session_id, role, content) VALUES (?, ?, ?)",
            (session_id, role, content),
        )
        conn.execute(
            "UPDATE sessions SET updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (session_id,),
        )
        conn.commit()


def get_messages(session_uuid: str, db_path: str | None = None) -> list[dict[str, Any]]:
    """Return all messages for a session, ordered chronologically."""
    with _conn(db_path) as conn:
        cursor = conn.execute(
            """
            SELECT m.role, m.content
            FROM messages m
            JOIN sessions s ON s.id = m.session_id
            WHERE s.uuid = ?
            ORDER BY m.created_at ASC, m.id ASC
            """,
            (session_uuid,),
        )
        rows = cursor.fetchall()
    return [{"role": role, "content": content} for role, content in rows]


def list_sessions(db_path: str | None = None) -> list[dict[str, Any]]:
    """Return metadata for all sessions, most recent first."""
    with _conn(db_path) as conn:
        cursor = conn.execute(
            """
            SELECT
                s.uuid,
                s.repo_path,
                s.created_at,
                s.updated_at,
                COUNT(m.id) AS message_count
            FROM sessions s
            LEFT JOIN messages m ON m.session_id = s.id
            GROUP BY s.id
            ORDER BY s.updated_at DESC
            """
        )
        cols = [desc[0] for desc in cursor.description]
        return [dict(zip(cols, row)) for row in cursor.fetchall()]


def get_session(session_uuid: str, db_path: str | None = None) -> dict[str, Any] | None:
    """Return a single session record by uuid, or None."""
    with _conn(db_path) as conn:
        cursor = conn.execute(
            (
                "SELECT uuid, repo_path, created_at, updated_at "
                "FROM sessions WHERE uuid = ?"
            ),
            (session_uuid,),
        )
        row = cursor.fetchone()
        if row is None:
            return None
        return {
            "uuid": row[0],
            "repo_path": row[1],
            "created_at": row[2],
            "updated_at": row[3],
        }


def delete_session_messages(session_uuid: str, db_path: str | None = None) -> None:
    """Remove all messages for a session (used by /clear)."""
    with _conn(db_path) as conn:
        cursor = conn.execute("SELECT id FROM sessions WHERE uuid = ?", (session_uuid,))
        row = cursor.fetchone()
        if row is None:
            return
        session_id = row[0]
        conn.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
        conn.execute(
            "UPDATE sessions SET updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (session_id,),
        )
        conn.commit()
    logger.info("Cleared messages for session %s", session_uuid)


def delete_session(session_uuid: str, db_path: str | None = None) -> None:
    """Remove a session and all its messages entirely."""
    with _conn(db_path) as conn:
        conn.execute("DELETE FROM sessions WHERE uuid = ?", (session_uuid,))
        conn.commit()
    logger.info("Deleted session %s", session_uuid)
