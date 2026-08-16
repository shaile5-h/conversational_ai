import sys
from pathlib import Path
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field

# Ensure backend directory is in sys.path when script is executed directly
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))


class RetrievedSource(BaseModel):
    """Retrieved FAQ chunk schema for source citation."""
    id: str = Field(..., description="FAQ policy ID e.g. FAQ-001", examples=["FAQ-001"])
    category: str = Field(..., description="Policy category", examples=["Shipping & Delivery"])
    question: str = Field(..., description="FAQ question title", examples=["How long does standard shipping take?"])
    confidence_score: float = Field(..., description="Cosine similarity score", examples=[0.88])
    is_confident: bool = Field(..., description="Whether confidence score exceeds threshold", examples=[True])


class ChatRequest(BaseModel):
    """Inbound chat request payload."""
    session_id: Optional[str] = Field(default=None, description="Optional UUID session ID. If omitted, a new session is generated.", examples=["550e8400-e29b-41d4-a716-446655440000"])
    customer_id: Optional[str] = Field(default="CUST-1001", description="Customer profile identifier", examples=["CUST-1001"])
    message: str = Field(..., min_length=1, max_length=2000, description="Customer message input", examples=["Where is my order #ORD-48201?"])


class ChatResponse(BaseModel):
    """Structured response payload from conversational engine."""
    session_id: str = Field(..., description="Active session ID")
    message_id: int = Field(..., description="Database ID of the assistant response message")
    user_message_id: int = Field(..., description="Database ID of the user message")
    reply: str = Field(..., description="Grounded assistant reply text")
    intent: str = Field(..., description="Classified intent", examples=["ORDER_TRACKING"])
    intent_confidence: float = Field(default=0.90, description="Confidence of intent classification")
    sentiment_score: float = Field(..., description="Sentiment compound score (-1.0 to 1.0)", examples=[0.15])
    sentiment_label: str = Field(..., description="POSITIVE, NEUTRAL, FRUSTRATED, or CRITICAL_ANGRY", examples=["NEUTRAL"])
    is_frustrated: bool = Field(default=False, description="Whether user exhibited frustration")
    is_confident: bool = Field(default=True, description="Whether RAG retrieval met confidence threshold")
    is_escalated: bool = Field(default=False, description="Whether session is escalated to human support")
    escalation_ticket_id: Optional[str] = Field(default=None, description="Support ticket ID if escalated", examples=["TICK-20260816-8941"])
    active_order_id: Optional[str] = Field(default=None, description="Active order ID discussed", examples=["ORD-48201"])
    order_details: Optional[Dict[str, Any]] = Field(default=None, description="Live order tracking details if order was queried")
    retrieved_sources: List[RetrievedSource] = Field(default_factory=list, description="Knowledge base source articles used for grounding")
    suggested_actions: List[str] = Field(default_factory=list, description="Contextual quick action suggestion pills")
    response_time_ms: float = Field(default=0.0, description="Processing latency in milliseconds")


class SessionCreateRequest(BaseModel):
    """Request to initiate a new session."""
    customer_id: Optional[str] = Field(default="CUST-1001", description="Customer ID to bind session to", examples=["CUST-1001"])


class ChatMessageRecord(BaseModel):
    """Chat message history record."""
    id: int = Field(..., description="Message ID")
    session_id: str = Field(..., description="Session ID")
    sender: str = Field(..., description="'user' or 'assistant'")
    content: str = Field(..., description="Message content")
    intent: Optional[str] = Field(default=None)
    sentiment_score: float = Field(default=0.0)
    timestamp: str = Field(...)


class SessionResponse(BaseModel):
    """Session transcript and status response."""
    session_id: str = Field(...)
    customer_id: Optional[str] = Field(default=None)
    status: str = Field(default="ACTIVE", description="ACTIVE, ESCALATED, or CLOSED")
    unresolved_count: int = Field(default=0)
    frustration_count: int = Field(default=0)
    active_order_id: Optional[str] = Field(default=None)
    messages: List[ChatMessageRecord] = Field(default_factory=list)
    created_at: str = Field(...)
    updated_at: str = Field(...)


class FeedbackSubmitRequest(BaseModel):
    """User feedback rating submission."""
    session_id: str = Field(..., description="Session ID", examples=["550e8400-e29b-41d4-a716-446655440000"])
    message_id: int = Field(..., description="ID of the assistant message being rated", examples=[2])
    rating: int = Field(..., description="+1 for Thumbs Up, -1 for Thumbs Down", ge=-1, le=1, examples=[1])
    comment: Optional[str] = Field(default=None, description="Optional text feedback or reason", examples=["Very clear explanation!"])
    disliked_category: Optional[str] = Field(default=None, description="Category tag if disliked e.g. 'Inaccurate Policy', 'Rude Tone', 'Unhelpful'", examples=["Inaccurate Policy"])


class FeedbackResponse(BaseModel):
    """Feedback submission acknowledgment."""
    feedback_id: int = Field(...)
    session_id: str = Field(...)
    message_id: int = Field(...)
    rating: int = Field(...)
    status: str = Field(default="recorded")
    message: str = Field(default="Feedback recorded successfully. Thank you!")


class DislikedFeedbackItem(BaseModel):
    """Record of negative feedback for continuous refinement."""
    feedback_id: int = Field(...)
    session_id: str = Field(...)
    message_id: int = Field(...)
    rating: int = Field(...)
    comment: Optional[str] = Field(default=None)
    disliked_category: Optional[str] = Field(default=None)
    user_query: Optional[str] = Field(default=None)
    bot_reply: Optional[str] = Field(default=None)
    timestamp: str = Field(...)


class OrderCancelRequest(BaseModel):
    """Order cancellation request payload."""
    reason: Optional[str] = Field(default="Customer requested cancellation", description="Reason for cancellation")


class AnalyticsMetricsResponse(BaseModel):
    """Telemetry and operational performance metrics."""
    total_sessions: int = Field(default=0)
    total_messages: int = Field(default=0)
    total_escalations: int = Field(default=0)
    escalation_rate_pct: float = Field(default=0.0)
    average_sentiment: float = Field(default=0.0)
    total_feedbacks: int = Field(default=0)
    positive_feedback_count: int = Field(default=0)
    negative_feedback_count: int = Field(default=0)
    positive_feedback_pct: float = Field(default=0.0)
    intent_distribution: Dict[str, int] = Field(default_factory=dict)
    disliked_categories: Dict[str, int] = Field(default_factory=dict)
