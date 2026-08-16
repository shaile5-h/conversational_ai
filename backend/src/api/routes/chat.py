import sys
import time
import uuid
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, HTTPException, status

# Ensure backend directory is in sys.path when script is executed directly
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

from src.api.schemas import ChatRequest, ChatResponse, RetrievedSource
from src.core.orchestrator import get_orchestrator
from src.services.logging_service import log_chat_message

router = APIRouter(prefix="/chat", tags=["Chat"])


@router.post(
    "",
    response_model=ChatResponse,
    status_code=status.HTTP_200_OK,
    summary="Process conversational message",
    description="Main conversational endpoint. Routes intent, queries Hybrid RAG, executes order tools, runs sentiment analysis, applies grounding with Gemini 2.5 Flash, and persists conversation turns."
)
async def process_chat_message(request: ChatRequest) -> ChatResponse:
    """
    Process incoming user message through the Grounded Conversational Orchestrator.
    """
    start_time = time.perf_counter()
    session_id = request.session_id or str(uuid.uuid4())
    customer_id = request.customer_id or "CUST-1001"

    try:
        orchestrator = get_orchestrator()
        result = orchestrator.process_message(
            message=request.message,
            session_id=session_id,
            customer_id=customer_id
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while processing message: {str(e)}"
        )

    # Calculate response latency in milliseconds
    elapsed_ms = (time.perf_counter() - start_time) * 1000.0

    # 1. Log User Message to Database
    user_msg_id = log_chat_message(
        session_id=session_id,
        sender="user",
        content=request.message,
        intent=result.get("intent"),
        sentiment_score=result.get("sentiment_score", 0.0),
        customer_id=customer_id
    )

    # 2. Log Assistant Message to Database
    bot_msg_id = log_chat_message(
        session_id=session_id,
        sender="assistant",
        content=result.get("reply", ""),
        intent=result.get("intent"),
        sentiment_score=0.0,
        retrieved_context=result.get("retrieved_sources", []),
        customer_id=customer_id
    )

    # Convert retrieved sources to typed schema
    typed_sources = []
    for s in result.get("retrieved_sources", []):
        typed_sources.append(
            RetrievedSource(
                id=s.get("id", "FAQ-000"),
                category=s.get("category", "General"),
                question=s.get("question", ""),
                confidence_score=float(s.get("confidence_score", 0.0)),
                is_confident=bool(s.get("is_confident", True))
            )
        )

    return ChatResponse(
        session_id=session_id,
        message_id=bot_msg_id,
        user_message_id=user_msg_id,
        reply=result.get("reply", ""),
        intent=result.get("intent", "FAQ_KNOWLEDGE_QUERY"),
        intent_confidence=result.get("intent_confidence", 0.90),
        sentiment_score=result.get("sentiment_score", 0.0),
        sentiment_label=result.get("sentiment_label", "NEUTRAL"),
        is_frustrated=result.get("is_frustrated", False),
        is_confident=result.get("is_confident", True),
        is_escalated=result.get("is_escalated", False),
        escalation_ticket_id=result.get("escalation_ticket_id"),
        active_order_id=result.get("active_order_id"),
        order_details=result.get("order_details"),
        retrieved_sources=typed_sources,
        suggested_actions=result.get("suggested_actions", []),
        response_time_ms=round(elapsed_ms, 2)
    )
