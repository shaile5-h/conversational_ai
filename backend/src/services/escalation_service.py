import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List
from pydantic import BaseModel, Field

# Ensure backend directory is in sys.path when script is executed directly
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from src.database.db import get_db_connection


class EscalationTicket(BaseModel):
    """Structured human escalation ticket model."""
    ticket_id: str = Field(..., description="Unique ticket ID e.g. TICK-20260816-8941")
    session_id: str = Field(..., description="Active session ID")
    customer_id: Optional[str] = Field(default=None)
    reason: str = Field(..., description="Reason for escalation")
    priority: str = Field(default="MEDIUM", description="LOW, MEDIUM, HIGH, or URGENT")
    transcript_summary: str = Field(default="", description="Summary of conversation context")
    status: str = Field(default="OPEN", description="OPEN, IN_PROGRESS, or RESOLVED")
    created_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())


class EscalationService:
    """
    Manages support ticket generation, SQLite database persistence,
    and live agent handoff queues.
    """

    def generate_ticket_id(self) -> str:
        """Generate human-readable ticket ID."""
        date_str = datetime.utcnow().strftime("%Y%m%d")
        rand_suffix = uuid.uuid4().hex[:4].upper()
        return f"TICK-{date_str}-{rand_suffix}"

    def create_ticket(
        self,
        session_id: str,
        customer_id: Optional[str] = None,
        reason: str = "Customer requested live support",
        priority: str = "MEDIUM",
        transcript_summary: str = "",
        db_path: Optional[str] = None
    ) -> EscalationTicket:
        """
        Create and persist a new escalation ticket in the database.
        """
        ticket_id = self.generate_ticket_id()
        created_at = datetime.utcnow().isoformat()

        with get_db_connection(db_path) as conn:
            cursor = conn.cursor()
            
            # 0. Ensure session row exists to satisfy Foreign Key constraint
            cursor.execute(
                """
                INSERT OR IGNORE INTO sessions (session_id, customer_id, status, created_at, updated_at)
                VALUES (?, ?, 'ACTIVE', ?, ?)
                """,
                (session_id, customer_id, created_at, created_at)
            )

            # 1. Insert into escalation_tickets table
            cursor.execute(
                """
                INSERT INTO escalation_tickets (
                    ticket_id, session_id, customer_id, reason, priority,
                    transcript_summary, status, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ticket_id,
                    session_id,
                    customer_id,
                    reason,
                    priority,
                    transcript_summary,
                    "OPEN",
                    created_at
                )
            )

            # 2. Update session state to ESCALATED
            cursor.execute(
                """
                UPDATE sessions
                SET status = 'ESCALATED', updated_at = ?
                WHERE session_id = ?
                """,
                (created_at, session_id)
            )

        return EscalationTicket(
            ticket_id=ticket_id,
            session_id=session_id,
            customer_id=customer_id,
            reason=reason,
            priority=priority,
            transcript_summary=transcript_summary,
            status="OPEN",
            created_at=created_at
        )

    def get_ticket(self, ticket_id: str, db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Retrieve ticket by ID."""
        with get_db_connection(db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT ticket_id, session_id, customer_id, reason, priority,
                       transcript_summary, status, created_at
                FROM escalation_tickets
                WHERE ticket_id = ?
                """,
                (ticket_id,)
            )
            row = cursor.fetchone()
            return dict(row) if row else None

    def list_tickets(
        self,
        session_id: Optional[str] = None,
        status: Optional[str] = None,
        db_path: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """List escalation tickets filtered by session or status."""
        query = "SELECT * FROM escalation_tickets WHERE 1=1"
        params: List[Any] = []

        if session_id:
            query += " AND session_id = ?"
            params.append(session_id)
        if status:
            query += " AND status = ?"
            params.append(status)

        query += " ORDER BY created_at DESC"

        with get_db_connection(db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(query, tuple(params))
            return [dict(r) for r in cursor.fetchall()]

    def update_ticket_status(self, ticket_id: str, new_status: str, db_path: Optional[str] = None) -> bool:
        """Update ticket status (e.g., 'IN_PROGRESS', 'RESOLVED')."""
        with get_db_connection(db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE escalation_tickets SET status = ? WHERE ticket_id = ?",
                (new_status, ticket_id)
            )
            return cursor.rowcount > 0


_escalation_service_instance: Optional[EscalationService] = None

def get_escalation_service() -> EscalationService:
    """Singleton getter for EscalationService instance."""
    global _escalation_service_instance
    if _escalation_service_instance is None:
        _escalation_service_instance = EscalationService()
    return _escalation_service_instance
