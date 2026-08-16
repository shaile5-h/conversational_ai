import sys
import uuid
from pathlib import Path
from typing import Dict, Any, Optional, List

# Ensure backend directory is in sys.path when script is executed directly
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from src.config import settings
from src.core.rag_engine import get_rag_engine, RAGEngine
from src.core.memory import get_session_manager, SessionMemoryManager, SessionState, reformulate_query
from src.core.sentiment import get_sentiment_detector, SentimentDetector, LABEL_CRITICAL_ANGRY, LABEL_FRUSTRATED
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
from src.services.customer_service import get_customer_profile
from src.services.order_service import (
    get_order_details,
    extract_order_id,
    check_cancellation_eligibility,
    cancel_order,
    format_order_card
)
from src.services.escalation_service import get_escalation_service, EscalationService


class GroundedOrchestrator:
    """
    Unified Conversational Orchestrator.
    Coordinates Session Memory, Intent Routing, Sentiment Detection,
    Hybrid RAG Retrieval, Dynamic Order/Customer Tools, Gemini 2.5 Flash Grounding,
    and Automated Support Escalation.
    """

    def __init__(
        self,
        rag_engine: Optional[RAGEngine] = None,
        llm_client: Optional[GeminiClient] = None,
        router: Optional[IntentRouter] = None,
        session_manager: Optional[SessionMemoryManager] = None,
        sentiment_detector: Optional[SentimentDetector] = None,
        escalation_service: Optional[EscalationService] = None,
        db_path: Optional[str] = None
    ):
        self.rag_engine = rag_engine or get_rag_engine()
        self.llm_client = llm_client or get_llm_client()
        self.router = router or get_intent_router()
        self.session_manager = session_manager or get_session_manager()
        self.sentiment_detector = sentiment_detector or get_sentiment_detector()
        self.escalation_service = escalation_service or get_escalation_service()
        self.db_path = db_path

    def process_message(
        self,
        message: str,
        session_id: Optional[str] = None,
        customer_id: Optional[str] = "CUST-1001",
        customer_info: Optional[Dict[str, Any]] = None,
        order_info: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Execute full multi-turn conversational turn pipeline.
        """
        user_text = message.strip()
        session = self.session_manager.get_or_create_session(session_id, customer_id)

        # 1. Resolve Customer Profile Context
        cust_profile = customer_info
        if not cust_profile and session.customer_id:
            cust_profile = get_customer_profile(session.customer_id, db_path=self.db_path)

        # 2. Multidimensional Sentiment & Frustration Detection
        sentiment_res = self.sentiment_detector.analyze(user_text)
        sentiment_score = sentiment_res.compound_score
        sentiment_label = sentiment_res.sentiment_label
        is_frustrated = sentiment_res.is_frustrated

        if is_frustrated:
            session.frustration_count += 1
        else:
            session.frustration_count = max(0, session.frustration_count - 1)

        # 3. Order ID Extraction & Memory Tracking
        extracted_order_id = extract_order_id(
            user_text,
            session_context={"active_order_id": session.active_order_id}
        )
        if extracted_order_id:
            session.active_order_id = extracted_order_id

        # 4. Intent Classification
        intent, intent_confidence, entities = self.router.classify(
            user_text,
            active_order_id=session.active_order_id
        )

        # 5. Contextual Query Reformulation (for multi-turn follow-ups)
        reformulated_text = reformulate_query(
            user_text,
            session.turns,
            active_order_id=session.active_order_id
        )

        # 6. Automatic Escalation Evaluation
        should_escalate_auto, esc_prio, esc_reason = self.sentiment_detector.check_escalation_needed(
            [sentiment_res],
            unresolved_count=session.unresolved_count
        )
        if session.frustration_count >= 2 and not should_escalate_auto:
            should_escalate_auto = True
            esc_prio = "HIGH"
            esc_reason = "Customer exhibited repeated frustration over consecutive turns."

        reply = ""
        retrieved_sources: List[Dict[str, Any]] = []
        is_confident = True
        is_escalated = (session.escalation_status == "ESCALATED")
        escalation_ticket_id = None
        suggested_actions = self.router.get_suggested_actions(intent, entities)
        active_order_details = None

        # 7. Pipeline Execution Routing
        # Branch A: Critical Anger or Repeated Frustration (Automatic Escalation)
        if should_escalate_auto and intent != INTENT_GREETING:
            ticket = self.escalation_service.create_ticket(
                session_id=session.session_id,
                customer_id=session.customer_id,
                reason=esc_reason,
                priority=esc_prio,
                transcript_summary=session.get_history_text(k=4),
                db_path=self.db_path
            )
            session.escalation_status = "ESCALATED"
            is_escalated = True
            escalation_ticket_id = ticket.ticket_id

            reply = (
                f"I sincerely apologize for the difficulty and frustration you've experienced. "
                f"I have created an escalation ticket **#{ticket.ticket_id}** (Priority: **{ticket.priority}**).\n\n"
                "A live support specialist has been notified with your conversation summary and will assist you shortly."
            )
            suggested_actions = self.router.get_suggested_actions(INTENT_HUMAN_ESCALATION, entities)

        # Branch B: Explicit Human Escalation
        elif intent == INTENT_HUMAN_ESCALATION:
            ticket = self.escalation_service.create_ticket(
                session_id=session.session_id,
                customer_id=session.customer_id,
                reason="Customer requested live human support",
                priority="MEDIUM",
                transcript_summary=session.get_history_text(k=4),
                db_path=self.db_path
            )
            session.escalation_status = "ESCALATED"
            is_escalated = True
            escalation_ticket_id = ticket.ticket_id
            reply = build_escalation_response(ticket.ticket_id, reason="Customer requested human agent")
            suggested_actions = self.router.get_suggested_actions(intent, entities)

        # Branch C: Greeting & Onboarding
        elif intent == INTENT_GREETING:
            greeting_data = build_onboarding_greeting(
                customer_name=cust_profile.get("full_name") if cust_profile else None
            )
            reply = greeting_data["reply"]
            suggested_actions = greeting_data["suggested_actions"]

        # Branch D: Out of Scope
        elif intent == INTENT_OUT_OF_SCOPE:
            reply = OUT_OF_SCOPE_REPLY
            suggested_actions = self.router.get_suggested_actions(intent, entities)

        # Branch E: Order Tracking / Cancellation Tool Execution
        elif intent == INTENT_ORDER_TRACKING:
            target_order_id = session.active_order_id or (cust_profile.get("active_order", {}).get("order_id") if cust_profile else None)

            # Check if query is an order cancellation request
            if any(w in user_text.lower() for w in ["cancel", "cancellation", "cancel my order", "stop shipment"]):
                if target_order_id:
                    cancel_res = cancel_order(target_order_id, db_path=self.db_path)
                    reply = cancel_res["message"]
                else:
                    reply = "Could you please provide the Order ID you wish to cancel (e.g. #ORD-48201)?"
            else:
                # Order tracking / status request
                if target_order_id:
                    active_order_details = get_order_details(target_order_id, db_path=self.db_path)
                    if active_order_details:
                        session.active_order_id = target_order_id
                        history_text = session.get_history_text(k=4)
                        
                        # Generate grounded reply using LLM (or Fallback) with live order data
                        reply = self.llm_client.generate_grounded_response(
                            query=user_text,
                            formatted_context=f"Order Information for {target_order_id}",
                            history_text=history_text,
                            customer_info=cust_profile,
                            order_info=active_order_details
                        )
                        suggested_actions = self.router.get_suggested_actions(INTENT_ORDER_TRACKING, {"order_id": target_order_id})
                    else:
                        reply = f"I could not find order **{target_order_id}** in our database. Please double-check the order number."
                else:
                    reply = (
                        "I would be glad to check your shipment status! "
                        "Please provide your Order ID (for example, #ORD-48201)."
                    )

        # Branch F: FAQ Domain Knowledge Query (Hybrid RAG)
        else:
            rag_result = self.rag_engine.retrieve_context(
                query=reformulated_text,
                top_k=settings.TOP_K_RESULTS,
                threshold=settings.SIMILARITY_THRESHOLD
            )

            is_confident = rag_result["is_confident"]
            retrieved_sources = rag_result["sources"]

            if not is_confident or not rag_result["docs"]:
                session.unresolved_count += 1
                if session.unresolved_count >= 2:
                    ticket = self.escalation_service.create_ticket(
                        session_id=session.session_id,
                        customer_id=session.customer_id,
                        reason=f"Unresolved knowledge inquiry: '{user_text}'",
                        priority="MEDIUM",
                        transcript_summary=session.get_history_text(k=4),
                        db_path=self.db_path
                    )
                    session.escalation_status = "ESCALATED"
                    is_escalated = True
                    escalation_ticket_id = ticket.ticket_id
                    reply = (
                        "I want to make sure you get the exact answer you need. Since I couldn't find a definitive "
                        f"policy in my database, I've created support ticket **#{ticket.ticket_id}** and will connect you with a specialist."
                    )
                else:
                    reply = build_low_confidence_response()
            else:
                history_text = session.get_history_text(k=6)
                llm_output = self.llm_client.generate_grounded_response(
                    query=user_text,
                    formatted_context=rag_result["formatted_context"],
                    history_text=history_text,
                    customer_info=cust_profile,
                    order_info=order_info
                )

                if "[UNKNOWN_OR_ESCALATE]" in llm_output or "UNKNOWN_OR_ESCALATE" in llm_output:
                    session.unresolved_count += 1
                    is_confident = False
                    if session.unresolved_count >= 2:
                        ticket = self.escalation_service.create_ticket(
                            session_id=session.session_id,
                            customer_id=session.customer_id,
                            reason=f"Unresolved inquiry: '{user_text}'",
                            priority="MEDIUM",
                            transcript_summary=session.get_history_text(k=4),
                            db_path=self.db_path
                        )
                        session.escalation_status = "ESCALATED"
                        is_escalated = True
                        escalation_ticket_id = ticket.ticket_id
                        reply = (
                            "I couldn't verify that in our store policies. I have created support ticket "
                            f"**#{ticket.ticket_id}** to have a live specialist assist you."
                        )
                    else:
                        reply = build_low_confidence_response()
                else:
                    session.unresolved_count = 0
                    reply = llm_output

        # 8. Update Multi-Turn Session Memory
        session.add_turn(
            role="user",
            content=user_text,
            intent=intent,
            sentiment_score=sentiment_score,
            metadata={"reformulated_query": reformulated_text, "sentiment_label": sentiment_label}
        )
        session.add_turn(
            role="assistant",
            content=reply,
            intent=intent,
            metadata={
                "is_confident": is_confident,
                "is_escalated": is_escalated,
                "escalation_ticket_id": escalation_ticket_id,
                "sources": [s["id"] for s in retrieved_sources]
            }
        )

        return {
            "session_id": session.session_id,
            "customer_id": session.customer_id,
            "reply": reply,
            "intent": intent,
            "intent_confidence": intent_confidence,
            "sentiment_score": sentiment_score,
            "sentiment_label": sentiment_label,
            "is_frustrated": is_frustrated,
            "is_confident": is_confident,
            "is_escalated": is_escalated,
            "escalation_ticket_id": escalation_ticket_id,
            "active_order_id": session.active_order_id,
            "order_details": active_order_details,
            "retrieved_sources": retrieved_sources,
            "suggested_actions": suggested_actions,
            "reformulated_query": reformulated_text
        }


_orchestrator_instance: Optional[GroundedOrchestrator] = None

def get_orchestrator() -> GroundedOrchestrator:
    """Singleton getter for GroundedOrchestrator instance."""
    global _orchestrator_instance
    if _orchestrator_instance is None:
        _orchestrator_instance = GroundedOrchestrator()
    return _orchestrator_instance
