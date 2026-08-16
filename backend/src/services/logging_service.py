import sys
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List

# Ensure backend directory is in sys.path when script is executed directly
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from src.database.db import get_db_connection


def log_chat_message(
    session_id: str,
    sender: str,
    content: str,
    intent: Optional[str] = None,
    sentiment_score: float = 0.0,
    retrieved_context: Optional[Any] = None,
    customer_id: Optional[str] = "CUST-1001",
    db_path: Optional[str] = None
) -> int:
    """
    Persist user query or assistant reply to SQLite messages table.
    Ensures session row exists and returns the auto-increment message ID.
    """
    timestamp = datetime.utcnow().isoformat()
    context_json = json.dumps(retrieved_context) if retrieved_context is not None else None

    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()

        # 1. Ensure session exists in sessions table
        cursor.execute(
            """
            INSERT OR IGNORE INTO sessions (session_id, customer_id, status, created_at, updated_at)
            VALUES (?, ?, 'ACTIVE', ?, ?)
            """,
            (session_id, customer_id, timestamp, timestamp)
        )

        # 2. Update session updated_at
        cursor.execute(
            "UPDATE sessions SET updated_at = ? WHERE session_id = ?",
            (timestamp, session_id)
        )

        # 3. Insert into messages table
        cursor.execute(
            """
            INSERT INTO messages (session_id, sender, content, intent, sentiment_score, retrieved_context_json, timestamp)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (session_id, sender, content, intent, sentiment_score, context_json, timestamp)
        )
        return cursor.lastrowid


def get_session_messages(session_id: str, db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Retrieve full chronological conversation transcript for a session."""
    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, session_id, sender, content, intent, sentiment_score, retrieved_context_json, timestamp
            FROM messages
            WHERE session_id = ?
            ORDER BY id ASC
            """,
            (session_id,)
        )
        rows = cursor.fetchall()
        
        messages = []
        for r in rows:
            m = dict(r)
            if m.get("retrieved_context_json"):
                try:
                    m["retrieved_context"] = json.loads(m["retrieved_context_json"])
                except Exception:
                    m["retrieved_context"] = []
            messages.append(m)
        return messages


def get_message(message_id: int, db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Retrieve single message by ID."""
    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM messages WHERE id = ?", (message_id,))
        row = cursor.fetchone()
        return dict(row) if row else None


def log_feedback(
    session_id: str,
    message_id: int,
    rating: int,
    comment: Optional[str] = None,
    disliked_category: Optional[str] = None,
    db_path: Optional[str] = None
) -> int:
    """
    Record user thumbs up (+1) or thumbs down (-1) feedback with optional comment and category.
    """
    timestamp = datetime.utcnow().isoformat()

    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO feedback (session_id, message_id, rating, comment, disliked_category, timestamp)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (session_id, message_id, rating, comment, disliked_category, timestamp)
        )
        return cursor.lastrowid
