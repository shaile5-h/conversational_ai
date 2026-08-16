import sys
import json
from pathlib import Path
from typing import Dict, Any, Optional, List

# Ensure backend directory is in sys.path when script is executed directly
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from src.config import settings
from src.database.db import get_db_connection


def get_disliked_feedbacks(limit: int = 50, db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Retrieve negative feedback logs with associated customer question and assistant reply
    for diagnostic analysis and continuous knowledge base / prompt refinement.
    """
    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT f.id as feedback_id, f.session_id, f.message_id, f.rating,
                   f.comment, f.disliked_category, f.timestamp,
                   m.content as bot_reply, m.intent, m.retrieved_context_json
            FROM feedback f
            JOIN messages m ON f.message_id = m.id
            WHERE f.rating < 0
            ORDER BY f.id DESC
            LIMIT ?
            """,
            (limit,)
        )
        rows = cursor.fetchall()

        results = []
        for r in rows:
            item = dict(r)
            
            # Find preceding user query for context
            cursor.execute(
                """
                SELECT content FROM messages
                WHERE session_id = ? AND id < ? AND sender = 'user'
                ORDER BY id DESC LIMIT 1
                """,
                (item["session_id"], item["message_id"])
            )
            user_msg_row = cursor.fetchone()
            item["user_query"] = user_msg_row["content"] if user_msg_row else "N/A"
            
            if item.get("retrieved_context_json"):
                try:
                    item["retrieved_context"] = json.loads(item["retrieved_context_json"])
                except Exception:
                    item["retrieved_context"] = []

            results.append(item)

        return results


def export_feedback_data(export_path: Optional[str] = None, db_path: Optional[str] = None) -> str:
    """Export negative feedback data to a JSON file for dataset augmentation."""
    out_path = export_path or str(Path(settings.DATABASE_PATH).parent / "feedback_export.json")
    disliked_items = get_disliked_feedbacks(limit=500, db_path=db_path)

    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({
            "count": len(disliked_items),
            "items": disliked_items
        }, f, indent=2, ensure_ascii=False)

    return out_path


def get_analytics_summary(db_path: Optional[str] = None) -> Dict[str, Any]:
    """
    Calculate telemetry metrics across sessions, messages, feedback, and escalations.
    """
    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()

        # 1. Total Sessions
        cursor.execute("SELECT COUNT(*) FROM sessions")
        total_sessions = cursor.fetchone()[0]

        # 2. Total Messages & Average Sentiment
        cursor.execute("SELECT COUNT(*), AVG(sentiment_score) FROM messages")
        msg_row = cursor.fetchone()
        total_messages = msg_row[0]
        avg_sentiment = float(msg_row[1]) if msg_row[1] is not None else 0.0

        # 3. Total Escalations
        cursor.execute("SELECT COUNT(*) FROM escalation_tickets")
        total_escalations = cursor.fetchone()[0]

        # 4. Feedback Stats
        cursor.execute("SELECT COUNT(*), SUM(CASE WHEN rating > 0 THEN 1 ELSE 0 END), SUM(CASE WHEN rating < 0 THEN 1 ELSE 0 END) FROM feedback")
        fb_row = cursor.fetchone()
        total_feedbacks = fb_row[0] or 0
        pos_feedbacks = fb_row[1] or 0
        neg_feedbacks = fb_row[2] or 0

        # 5. Intent Distribution
        cursor.execute("SELECT intent, COUNT(*) FROM messages WHERE sender = 'user' AND intent IS NOT NULL GROUP BY intent")
        intent_rows = cursor.fetchall()
        intent_dist = {r[0]: r[1] for r in intent_rows}

        # 6. Disliked Categories
        cursor.execute("SELECT disliked_category, COUNT(*) FROM feedback WHERE disliked_category IS NOT NULL GROUP BY disliked_category")
        disliked_rows = cursor.fetchall()
        disliked_cats = {r[0]: r[1] for r in disliked_rows}

        # Calculate Percentages
        esc_rate = (total_escalations / total_sessions * 100.0) if total_sessions > 0 else 0.0
        pos_rate = (pos_feedbacks / total_feedbacks * 100.0) if total_feedbacks > 0 else 0.0

        return {
            "total_sessions": total_sessions,
            "total_messages": total_messages,
            "total_escalations": total_escalations,
            "escalation_rate_pct": round(esc_rate, 2),
            "average_sentiment": round(avg_sentiment, 3),
            "total_feedbacks": total_feedbacks,
            "positive_feedback_count": pos_feedbacks,
            "negative_feedback_count": neg_feedbacks,
            "positive_feedback_pct": round(pos_rate, 2),
            "intent_distribution": intent_dist,
            "disliked_categories": disliked_cats
        }
