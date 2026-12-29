"""
SQLite Persistence Layer for Negotia AI.

Stores completed negotiation sessions and turn-by-turn message transcripts
in a local SQLite database (negotia.db) using Python's built-in sqlite3 module.
"""

from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from typing import Any, Optional

from .schemas import NegotiationSession

DB_PATH = Path(__file__).resolve().parent.parent / "negotia.db"


def _connect(db_path: Path = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: Path = DB_PATH) -> None:
    """Create sessions and messages tables if they do not exist."""
    with _connect(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                scenario_name TEXT NOT NULL,
                mode TEXT NOT NULL DEFAULT 'Simulation',
                status TEXT NOT NULL,
                rounds_completed INTEGER NOT NULL,
                max_rounds INTEGER NOT NULL,
                outcome_reason TEXT,
                mediator_interventions INTEGER NOT NULL DEFAULT 0,
                deadlock_detected INTEGER NOT NULL DEFAULT 0,
                deadlock_round INTEGER,
                deadlock_reason TEXT,
                deadlock_resolution REAL,
                agents_json TEXT NOT NULL,
                concession_metrics_json TEXT NOT NULL,
                token_usage_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                round_number INTEGER NOT NULL,
                sender_id TEXT NOT NULL,
                decision TEXT,
                offer_amount REAL,
                offer_terms_json TEXT,
                content TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
            );
            """
        )
        # Safely migrate older negotia.db files that lack the mode column
        cols = [row["name"] for row in conn.execute("PRAGMA table_info(sessions)").fetchall()]
        if "mode" not in cols:
            conn.execute("ALTER TABLE sessions ADD COLUMN mode TEXT NOT NULL DEFAULT 'Simulation';")
        # Safely migrate older negotia.db files that lack the token_usage_json column
        if "token_usage_json" not in cols:
            conn.execute("ALTER TABLE sessions ADD COLUMN token_usage_json TEXT NOT NULL DEFAULT '{}';")
        for col, ddl in [
            ("deadlock_detected", "ALTER TABLE sessions ADD COLUMN deadlock_detected INTEGER NOT NULL DEFAULT 0;"),
            ("deadlock_round", "ALTER TABLE sessions ADD COLUMN deadlock_round INTEGER;"),
            ("deadlock_reason", "ALTER TABLE sessions ADD COLUMN deadlock_reason TEXT;"),
            ("deadlock_resolution", "ALTER TABLE sessions ADD COLUMN deadlock_resolution REAL;"),
        ]:
            if col not in cols:
                conn.execute(ddl)


def save_session(
    session: NegotiationSession,
    mode: str = "Simulation",
    db_path: Path = DB_PATH,
) -> None:
    """Persist a NegotiationSession and its full message transcript."""
    init_db(db_path)
    created_at = datetime.now(timezone.utc).isoformat()
    rounds_completed = min(session.current_round, session.max_rounds)

    with _connect(db_path) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO sessions (
                session_id, scenario_name, mode, status, rounds_completed,
                max_rounds, outcome_reason, mediator_interventions,
                deadlock_detected, deadlock_round, deadlock_reason, deadlock_resolution,
                agents_json, concession_metrics_json, token_usage_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session.session_id,
                session.scenario_name,
                mode,
                session.status.value,
                rounds_completed,
                session.max_rounds,
                session.outcome_reason,
                session.mediator_interventions,
                1 if session.deadlock_detected else 0,
                session.deadlock_round,
                session.deadlock_reason,
                session.deadlock_resolution,
                json.dumps([agent.model_dump() for agent in session.agents]),
                json.dumps(session.concession_metrics),
                json.dumps(session.token_usage.model_dump()),
                created_at,
            ),
        )

        conn.execute("DELETE FROM messages WHERE session_id = ?", (session.session_id,))

        for msg in session.history:
            offer_amount = msg.offer.amount if msg.offer else None
            offer_terms = json.dumps(msg.offer.terms) if msg.offer else None
            conn.execute(
                """
                INSERT INTO messages (
                    session_id, round_number, sender_id, decision,
                    offer_amount, offer_terms_json, content, timestamp
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session.session_id,
                    msg.round_number,
                    msg.sender_id,
                    msg.decision,
                    offer_amount,
                    offer_terms,
                    msg.content,
                    msg.timestamp.isoformat(),
                ),
            )


def list_sessions(db_path: Path = DB_PATH) -> list[dict[str, Any]]:
    """Return summary metadata for all saved sessions with at least 1 message (newest first)."""
    init_db(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT s.session_id, s.scenario_name, s.mode, s.status, s.rounds_completed,
                   s.max_rounds, s.outcome_reason, s.mediator_interventions,
                   s.created_at, COUNT(m.id) AS message_count
            FROM sessions s
            LEFT JOIN messages m ON s.session_id = m.session_id
            GROUP BY s.session_id
            HAVING COUNT(m.id) > 0
            ORDER BY s.created_at DESC
            """
        ).fetchall()
    return [dict(row) for row in rows]


def get_session(session_id: str, db_path: Path = DB_PATH) -> Optional[dict[str, Any]]:
    """Return a single session along with its full turn-by-turn history."""
    init_db(db_path)
    with _connect(db_path) as conn:
        session_row = conn.execute(
            "SELECT * FROM sessions WHERE session_id = ?", (session_id,)
        ).fetchone()
        if session_row is None:
            return None

        message_rows = conn.execute(
            """
            SELECT round_number, sender_id, decision, offer_amount,
                   offer_terms_json, content, timestamp
            FROM messages
            WHERE session_id = ?
            ORDER BY id ASC
            """,
            (session_id,),
        ).fetchall()

    data = dict(session_row)
    data["agents"] = json.loads(data.pop("agents_json"))
    data["concession_metrics"] = json.loads(data.pop("concession_metrics_json"))
    data["deadlock_detected"] = bool(data.pop("deadlock_detected", 0))
    data["deadlock_round"] = data.pop("deadlock_round", None)
    data["deadlock_reason"] = data.pop("deadlock_reason", None)
    data["deadlock_resolution"] = data.pop("deadlock_resolution", None)
    data["token_usage"] = json.loads(data.pop("token_usage_json", "{}") or "{}")
    data["history"] = [
        {
            "round_number": m["round_number"],
            "sender_id": m["sender_id"],
            "decision": m["decision"],
            "offer_amount": m["offer_amount"],
            "offer_terms": json.loads(m["offer_terms_json"]) if m["offer_terms_json"] else None,
            "content": m["content"],
            "timestamp": m["timestamp"],
        }
        for m in message_rows
    ]
    return data