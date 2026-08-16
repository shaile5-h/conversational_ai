import sys
import uuid
from pathlib import Path
from typing import Dict, Any, Optional, List

# Ensure backend directory is in sys.path when script is executed directly
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from src.config import settings
from src.core.rag_engine import get_rag_engine, RAGEngine
from src.core.memory import get_session_manager, SessionMemoryManager, SessionState, reformulate_query
from src.core.router import (
    get_intent_router,
    IntentRouter,
    INTENT_GREETING,
    INTENT_FAQ_QUERY,
    INTENT_ORDER_TRACKING,
    INTENT_OUT_OF_SCOPE,
    INTENT_HUMAN_ESCALATION,
)
from src.core.prompts import (
    OUT_OF_SCOPE_REPLY,
    build_onboarding_greeting,
    build_low_confidence_response,
    build_escalation_response,
    DEFAULT_SUGGESTED_ACTIONS
)
from src.core.llm_client import get_llm_client, GeminiClient


class GroundedOrchestrator:
    """
    Conversational Orchestrator.
    Coordinates Session Memory, Intent Routing, Hybrid RAG Retrieval, LLM Grounding, and Guardrails.
    """

    def __init__(
        self,
        rag_engine: Optional[RAGEngine] = None,
        llm_client: Optional[GeminiClient] = None,
        router: Optional[IntentRouter] = None,
        session_manager: Optional[SessionMemoryManager] = None
    ):
        self.rag_engine = rag_engine or get_rag_engine()
        self.llm_client = llm_client or get_llm_client()
        self.router = router or get_intent_router()
        self.session_manager = session_manager or get_session_manager()

    def process_message(
        self,
        message: str,
        session_id: Optional[str] = None,
        customer_id: Optional[str] = "CUST-1001",
        customer_info: Optional[Dict[str, Any]] = None,
        order_info: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Execute full conversational turn pipeline for user message.
        """
        user_text = message.strip()
        session = self.session_manager.get_or_create_session(session_id, customer_id)

        # 1. Intent Classification & Entity Extraction
        intent, intent_confidence, entities = self.router.classify(
            user_text,
            active_order_id=session.active_order_id
        )

        if entities.get("order_id"):
            session.active_order_id = entities["order_id"]

        # 2. Contextual Query Reformulation (for multi-turn follow-ups)
        reformulated_text = reformulate_query(
            user_text,
            session.turns,
            active_order_id=session.active_order_id
        )

        reply = ""
        retrieved_sources: List[Dict[str, Any]] = []
        is_confident = True
        is_escalated = (session.escalation_status == "ESCALATED")
        escalation_ticket_id = None
        suggested_actions = self.router.get_suggested_actions(intent, entities)

        # 3. Route Branching
        if intent == INTENT_GREETING:
            greeting_data = build_onboarding_greeting(
                customer_name=customer_info.get("full_name") if customer_info else None
            )
            reply = greeting_data["reply"]
            suggested_actions = greeting_data["suggested_actions"]

        elif intent == INTENT_OUT_OF_SCOPE:
            reply = OUT_OF_SCOPE_REPLY
            suggested_actions = self.router.get_suggested_actions(intent, entities)

        elif intent == INTENT_HUMAN_ESCALATION:
            ticket_id = f"TCK-{uuid.uuid4().hex[:6].upper()}"
            session.escalation_status = "ESCALATED"
            is_escalated = True
            escalation_ticket_id = ticket_id
            reply = build_escalation_response(ticket_id, reason="Customer requested human agent")
            suggested_actions = self.router.get_suggested_actions(intent, entities)

        elif intent == INTENT_ORDER_TRACKING:
            # In Stage 2, acknowledge order tracking intent; Stage 3 will attach live order service
            order_id = entities.get("order_id") or session.active_order_id
            if order_id:
                reply = (
                    f"I have located your order **{order_id}**. "
                    "I am pulling up the real-time shipping carrier updates and tracking details for you."
                )
            else:
                reply = (
                    "I would be glad to help you track your package! "
                    "Could you please provide your Order ID (for example, #ORD-48201)?"
                )

        else:
            # INTENT_FAQ_QUERY: Hybrid RAG Knowledge Retrieval Pipeline
            rag_result = self.rag_engine.retrieve_context(
                query=reformulated_text,
                top_k=settings.TOP_K_RESULTS,
                threshold=settings.SIMILARITY_THRESHOLD
            )

            is_confident = rag_result["is_confident"]
            retrieved_sources = rag_result["sources"]

            if not is_confident or not rag_result["docs"]:
                session.unresolved_count += 1
                reply = build_low_confidence_response()
                if session.unresolved_count >= 2:
                    ticket_id = f"TCK-{uuid.uuid4().hex[:6].upper()}"
                    session.escalation_status = "PENDING_ESCALATION"
                    escalation_ticket_id = ticket_id
                    reply = (
                        "I'm still having trouble locating the exact policy in our knowledge base. "
                        f"I have opened a support ticket **#{ticket_id}** and will connect you with a specialist."
                    )
            else:
                # Generate Grounded LLM Response
                history_text = session.get_history_text(k=6)
                llm_output = self.llm_client.generate_grounded_response(
                    query=user_text,
                    formatted_context=rag_result["formatted_context"],
                    history_text=history_text,
                    customer_info=customer_info,
                    order_info=order_info
                )

                # Check Grounding Guardrail
                if "[UNKNOWN_OR_ESCALATE]" in llm_output or "UNKNOWN_OR_ESCALATE" in llm_output:
                    session.unresolved_count += 1
                    is_confident = False
                    reply = build_low_confidence_response()
                else:
                    session.unresolved_count = 0
                    reply = llm_output

        # 4. Update Multi-Turn Session Memory
        session.add_turn(
            role="user",
            content=user_text,
            intent=intent,
            metadata={"reformulated_query": reformulated_text}
        )
        session.add_turn(
            role="assistant",
            content=reply,
            intent=intent,
            metadata={
                "is_confident": is_confident,
                "sources": [s["id"] for s in retrieved_sources]
            }
        )

        return {
            "session_id": session.session_id,
            "customer_id": session.customer_id,
            "reply": reply,
            "intent": intent,
            "intent_confidence": intent_confidence,
            "is_confident": is_confident,
            "is_escalated": is_escalated,
            "escalation_ticket_id": escalation_ticket_id,
            "retrieved_sources": retrieved_sources,
            "suggested_actions": suggested_actions,
            "active_order_id": session.active_order_id,
            "reformulated_query": reformulated_text
        }


_orchestrator_instance: Optional[GroundedOrchestrator] = None

def get_orchestrator() -> GroundedOrchestrator:
    """Singleton getter for GroundedOrchestrator instance."""
    global _orchestrator_instance
    if _orchestrator_instance is None:
        _orchestrator_instance = GroundedOrchestrator()
    return _orchestrator_instance
