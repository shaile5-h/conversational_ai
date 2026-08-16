import sys
import uuid
import re
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field

# Ensure backend directory is in sys.path when script is executed directly
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))


def extract_order_id_from_text(text: str) -> Optional[str]:
    """Extract and normalize order ID (e.g., ORD-48201, #48201, order 48201 -> ORD-48201)."""
    match = re.search(r'\bORD-(\d{5})\b|#(\d{5})\b|\border\s+(?:#)?(\d{5})\b', text, re.IGNORECASE)
    if match:
        digits = match.group(1) or match.group(2) or match.group(3)
        if digits:
            return f"ORD-{digits}"
    return None


class Turn(BaseModel):
    """Represents a single conversational turn in session memory."""
    role: str = Field(..., description="Speaker role: 'user', 'assistant', or 'system'")
    content: str = Field(..., description="Message text content")
    intent: Optional[str] = Field(default=None, description="Detected intent of the message")
    sentiment_score: float = Field(default=0.0, description="Sentiment compound score (-1.0 to 1.0)")
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat(), description="UTC timestamp")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Auxiliary turn metadata")


class SessionState(BaseModel):
    """Maintains state, metadata, and sliding history for a user conversation session."""
    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    customer_id: Optional[str] = Field(default=None)
    turns: List[Turn] = Field(default_factory=list)
    active_order_id: Optional[str] = Field(default=None)
    active_intent: Optional[str] = Field(default=None)
    unresolved_count: int = Field(default=0)
    frustration_count: int = Field(default=0)
    escalation_status: str = Field(default="ACTIVE")  # ACTIVE, PENDING_ESCALATION, ESCALATED
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())

    def add_turn(
        self,
        role: str,
        content: str,
        intent: Optional[str] = None,
        sentiment_score: float = 0.0,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Turn:
        """Append a new turn to the session history and update metadata."""
        turn = Turn(
            role=role,
            content=content,
            intent=intent,
            sentiment_score=sentiment_score,
            metadata=metadata or {}
        )
        self.turns.append(turn)
        self.updated_at = datetime.utcnow().isoformat()
        
        # Track active order ID if present in content
        found_order = extract_order_id_from_text(content)
        if found_order:
            self.active_order_id = found_order

        if intent:
            self.active_intent = intent

        return turn

    def get_recent_turns(self, k: int = 6) -> List[Turn]:
        """Return the most recent k turns (sliding window)."""
        return self.turns[-k:] if len(self.turns) > k else list(self.turns)

    def get_history_text(self, k: int = 6) -> str:
        """Format the last k turns into a clean text transcript for LLM prompts."""
        recent = self.get_recent_turns(k)
        if not recent:
            return "No previous conversation history."
        
        lines = []
        for t in recent:
            speaker = "Customer" if t.role == "user" else "Assistant"
            lines.append(f"{speaker}: {t.content}")
        return "\n".join(lines)

    def to_llm_messages(self, k: int = 6) -> List[Dict[str, str]]:
        """Format the last k turns into standard role/content dicts."""
        recent = self.get_recent_turns(k)
        return [{"role": t.role, "content": t.content} for t in recent]


def reformulate_query(query: str, history: List[Turn], active_order_id: Optional[str] = None) -> str:
    """
    Contextual Query Reformulation & Coreference Resolution.
    Resolves pronouns and follow-up references (e.g. 'it', 'that', 'how much does it cost?',
    'can I cancel it?', 'where is it?') using context from preceding turns.
    """
    clean_query = query.strip()
    if not history:
        return clean_query

    # Identify coreference / anaphora indicators
    pronoun_patterns = [
        r'\b(it|that|this|them|those|there)\b',
        r'\b(how much|how long|how fast|what about|can i cancel|where is|is there a fee)\b'
    ]
    has_pronoun = any(re.search(pat, clean_query, re.IGNORECASE) for pat in pronoun_patterns)
    is_short_followup = len(clean_query.split()) <= 6

    if not (has_pronoun or is_short_followup):
        return clean_query

    # Search backwards for relevant context subjects in user & assistant messages
    recent_turns = history[-4:] if len(history) >= 4 else list(history)
    
    # Check for order ID reference
    found_order_id = active_order_id
    if not found_order_id:
        for t in reversed(recent_turns):
            extracted = extract_order_id_from_text(t.content)
            if extracted:
                found_order_id = extracted
                break

    # If query is asking about cancellation or status and an active order exists
    if found_order_id and re.search(r'\b(cancel|track|status|where|return|modify|change)\b', clean_query, re.IGNORECASE):
        if found_order_id not in clean_query.upper():
            return f"{clean_query} for order {found_order_id}"

    # Extract topic subjects from previous user turns
    previous_user_turns = [t.content for t in recent_turns if t.role == "user"]
    if previous_user_turns:
        last_user_query = previous_user_turns[-1]
        
        # Check topic patterns
        # 1. Location shipping e.g., "Do you ship to Canada?" -> "How much does it cost?" -> "How much does shipping to Canada cost?"
        shipping_country_match = re.search(r'(?:ship|shipping|deliver|delivery)\s+(?:to|in)\s+([a-zA-Z\s]+)', last_user_query, re.IGNORECASE)
        if shipping_country_match:
            country = shipping_country_match.group(1).strip(" ?.")
            if re.search(r'\b(cost|price|fee|rate|how much|how long|time|days)\b', clean_query, re.IGNORECASE):
                if country.lower() not in clean_query.lower():
                    return f"{clean_query} for shipping to {country}"

        # 2. Return / Refund policy follow-ups
        if re.search(r'\b(return|refund|exchange)\b', last_user_query, re.IGNORECASE):
            if re.search(r'\b(how long|time|window|fee|cost|policy|rules|process|it)\b', clean_query, re.IGNORECASE):
                if not re.search(r'\b(return|refund|exchange)\b', clean_query, re.IGNORECASE):
                    return f"{clean_query} for returns and refunds"

        # 3. Warranty follow-ups
        if re.search(r'\b(warranty|guarantee)\b', last_user_query, re.IGNORECASE):
            if not re.search(r'\b(warranty|guarantee)\b', clean_query, re.IGNORECASE):
                return f"{clean_query} regarding warranty policy"

        # 4. Payment / Discount follow-ups
        if re.search(r'\b(payment|apple pay|paypal|credit card|discount|promo|coupon)\b', last_user_query, re.IGNORECASE):
            if re.search(r'\b(that|this|it|apply|use|work)\b', clean_query, re.IGNORECASE):
                # Extract the payment or discount keyword
                kw_match = re.search(r'\b(apple pay|paypal|credit card|gift card|klarna|afterpay|discount code|promo code)\b', last_user_query, re.IGNORECASE)
                if kw_match and kw_match.group(1).lower() not in clean_query.lower():
                    return f"{clean_query} using {kw_match.group(1)}"

    return clean_query


class SessionMemoryManager:
    """In-memory cache and session state manager."""

    def __init__(self):
        self._sessions: Dict[str, SessionState] = {}

    def get_or_create_session(
        self,
        session_id: Optional[str] = None,
        customer_id: Optional[str] = None
    ) -> SessionState:
        """Retrieve existing session or create a new one."""
        sid = session_id or str(uuid.uuid4())
        if sid not in self._sessions:
            self._sessions[sid] = SessionState(
                session_id=sid,
                customer_id=customer_id or "CUST-1001"
            )
        else:
            if customer_id and not self._sessions[sid].customer_id:
                self._sessions[sid].customer_id = customer_id
        return self._sessions[sid]

    def get_session(self, session_id: str) -> Optional[SessionState]:
        """Get session by ID if it exists."""
        return self._sessions.get(session_id)

    def save_session(self, session: SessionState) -> None:
        """Store or update session state."""
        self._sessions[session.session_id] = session

    def clear_session(self, session_id: str) -> bool:
        """Remove a session from memory."""
        if session_id in self._sessions:
            del self._sessions[session_id]
            return True
        return False

    def list_sessions(self) -> List[str]:
        """List all active session IDs."""
        return list(self._sessions.keys())


_session_manager_instance: Optional[SessionMemoryManager] = None

def get_session_manager() -> SessionMemoryManager:
    """Singleton getter for SessionMemoryManager instance."""
    global _session_manager_instance
    if _session_manager_instance is None:
        _session_manager_instance = SessionMemoryManager()
    return _session_manager_instance
