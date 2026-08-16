import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List
from fastapi import APIRouter, HTTPException, status

# Ensure backend directory is in sys.path when script is executed directly
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

from src.api.schemas import SessionCreateRequest, SessionResponse, ChatMessageRecord
from src.core.memory import get_session_manager
from src.core.prompts import build_onboarding_greeting
from src.services.customer_service import get_customer_profile
from src.services.logging_service import log_chat_message, get_session_messages
from src.database.db import get_db_connection

router = APIRouter(prefix="/session", tags=["Session"])


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    summary="Create new conversational session",
    description="Initializes a new session ID, personalizes greeting with customer profile, and logs welcome message."
)
async def create_new_session(request: Optional[SessionCreateRequest] = None) -> Dict[str, Any]:
    """Create a new chat session with onboarding greeting."""
    customer_id = request.customer_id if request else "CUST-1001"
    session_id = str(uuid.uuid4())
    now_iso = datetime.utcnow().isoformat()

    # Get customer profile for personalization
    profile = get_customer_profile(customer_id)
    cust_name = profile.get("full_name") if profile else None

    greeting_data = build_onboarding_greeting(customer_name=cust_name)
    greeting_text = greeting_data["reply"]
    actions = greeting_data["suggested_actions"]

    # Initialize in SessionMemoryManager
    session_mgr = get_session_manager()
    session_state = session_mgr.get_or_create_session(session_id, customer_id)
    session_state.add_turn("assistant", greeting_text, intent="GREETING_ONBOARDING")

    # Persist session and welcome message
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO sessions (session_id, customer_id, status, created_at, updated_at)
            VALUES (?, ?, 'ACTIVE', ?, ?)
            """,
            (session_id, customer_id, now_iso, now_iso)
        )

    msg_id = log_chat_message(
        session_id=session_id,
        sender="assistant",
        content=greeting_text,
        intent="GREETING_ONBOARDING",
        customer_id=customer_id
    )

    return {
        "session_id": session_id,
        "customer_id": customer_id,
        "customer_name": cust_name,
        "loyalty_tier": profile.get("loyalty_tier", "Bronze") if profile else "Bronze",
        "greeting_message_id": msg_id,
        "greeting": greeting_text,
        "suggested_actions": actions,
        "created_at": now_iso
    }


@router.get(
    "/{session_id}",
    response_model=SessionResponse,
    summary="Get session transcript and state",
    description="Recovers complete message history and conversational state for session resumption."
)
async def get_session_details(session_id: str) -> SessionResponse:
    """Retrieve session details and full conversation history."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM sessions WHERE session_id = ?", (session_id,))
        row = cursor.fetchone()
        
        if not row:
            # Check in-memory session manager
            session_mgr = get_session_manager()
            mem_session = session_mgr.get_session(session_id)
            if not mem_session:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Session '{session_id}' not found."
                )
            row = {
                "session_id": mem_session.session_id,
                "customer_id": mem_session.customer_id,
                "status": mem_session.escalation_status,
                "unresolved_count": mem_session.unresolved_count,
                "frustration_count": mem_session.frustration_count,
                "created_at": mem_session.created_at,
                "updated_at": mem_session.updated_at
            }
        else:
            row = dict(row)

    # Fetch messages
    db_messages = get_session_messages(session_id)
    typed_messages = []
    for m in db_messages:
        typed_messages.append(
            ChatMessageRecord(
                id=m["id"],
                session_id=m["session_id"],
                sender=m["sender"],
                content=m["content"],
                intent=m.get("intent"),
                sentiment_score=float(m.get("sentiment_score", 0.0)),
                timestamp=str(m["timestamp"])
            )
        )

    # Check active order ID from memory
    session_mgr = get_session_manager()
    mem_sess = session_mgr.get_session(session_id)
    active_order = mem_sess.active_order_id if mem_sess else None

    return SessionResponse(
        session_id=session_id,
        customer_id=row.get("customer_id"),
        status=row.get("status", "ACTIVE"),
        unresolved_count=row.get("unresolved_count", 0),
        frustration_count=row.get("frustration_count", 0),
        active_order_id=active_order,
        messages=typed_messages,
        created_at=str(row.get("created_at")),
        updated_at=str(row.get("updated_at"))
    )


@router.delete(
    "/{session_id}",
    summary="Close or reset conversational session",
    description="Marks session as CLOSED in SQLite and purges memory buffer."
)
async def close_session(session_id: str) -> Dict[str, Any]:
    """Close active session."""
    session_mgr = get_session_manager()
    session_mgr.clear_session(session_id)

    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE sessions SET status = 'CLOSED', updated_at = ? WHERE session_id = ?",
            (datetime.utcnow().isoformat(), session_id)
        )

    return {
        "session_id": session_id,
        "status": "CLOSED",
        "message": f"Session '{session_id}' has been closed."
    }
