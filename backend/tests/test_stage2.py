import os
import pytest
from typing import Dict, Any

from src.config import settings
from src.core.rag_engine import get_rag_engine, RAGEngine, RetrievedDoc
from src.core.memory import (
    get_session_manager,
    SessionMemoryManager,
    SessionState,
    reformulate_query
)
from src.core.router import (
    get_intent_router,
    IntentRouter,
    INTENT_GREETING,
    INTENT_FAQ_QUERY,
    INTENT_ORDER_TRACKING,
    INTENT_OUT_OF_SCOPE,
    INTENT_HUMAN_ESCALATION
)
from src.core.llm_client import get_llm_client, GeminiClient, LocalFallbackEngine
from src.core.prompts import (
    GROUNDED_SYSTEM_INSTRUCTION,
    OUT_OF_SCOPE_REPLY,
    build_grounded_rag_prompt,
    build_onboarding_greeting
)
from src.core.orchestrator import get_orchestrator, GroundedOrchestrator


# ==========================================
# 1. Hybrid RAG Retrieval & RRF Tests
# ==========================================

def test_hybrid_rag_retrieval_and_doc_structure():
    """Verify Hybrid RAG accurately retrieves policy details with structured RetrievedDoc."""
    rag = get_rag_engine()
    
    query = "How long does standard shipping take to arrive?"
    docs = rag.retrieve(query, top_k=3)
    
    assert len(docs) > 0
    top_doc = docs[0]
    
    # Check structure
    assert isinstance(top_doc, RetrievedDoc)
    assert top_doc.id.startswith("FAQ-")
    assert len(top_doc.category) > 0
    assert len(top_doc.question) > 0
    assert len(top_doc.answer) > 0
    assert top_doc.confidence_score > 0.65
    assert top_doc.rrf_score > 0.0
    assert top_doc.is_confident is True
    assert "Shipping" in top_doc.category or "shipping" in top_doc.question.lower()


def test_hybrid_rag_context_formatting():
    """Verify formatted context generation for prompt injection."""
    rag = get_rag_engine()
    result = rag.retrieve_context("What payment options do you support?", top_k=2)
    
    assert "docs" in result
    assert "formatted_context" in result
    assert "is_confident" in result
    assert "sources" in result
    assert result["is_confident"] is True
    assert len(result["docs"]) == 2
    assert "[FAQ-" in result["formatted_context"]
    assert "Category:" in result["formatted_context"]


def test_confidence_gating_on_unrelated_queries():
    """Verify that irrelevant queries fail the confidence threshold (tau = 0.62)."""
    rag = get_rag_engine()
    
    irrelevant_query = "Quantum mechanics wave equation probability density calculation"
    docs = rag.retrieve(irrelevant_query, top_k=3)
    
    # Top score should be below similarity threshold
    if docs:
        assert docs[0].confidence_score < settings.SIMILARITY_THRESHOLD or not docs[0].is_confident


# ==========================================
# 2. Multi-Turn Session Memory Tests
# ==========================================

def test_session_memory_sliding_window():
    """Verify sliding context window preserves exactly last k turns and tracks state."""
    manager = SessionMemoryManager()
    session = manager.get_or_create_session("test_sess_001", customer_id="CUST-1001")
    
    # Add 8 turns (4 user + 4 assistant)
    for i in range(1, 9):
        role = "user" if i % 2 != 0 else "assistant"
        session.add_turn(role=role, content=f"Message {i}")
        
    assert len(session.turns) == 8
    
    # Check sliding window k=6
    recent_turns = session.get_recent_turns(k=6)
    assert len(recent_turns) == 6
    assert recent_turns[0].content == "Message 3"
    assert recent_turns[-1].content == "Message 8"
    
    history_text = session.get_history_text(k=4)
    assert "Message 5" in history_text
    assert "Message 8" in history_text
    assert "Message 1" not in history_text


def test_session_state_order_id_tracking():
    """Verify session automatically tracks active order ID from conversation."""
    session = SessionState(session_id="test_sess_002")
    session.add_turn("user", "Where is my order ORD-48201?")
    
    assert session.active_order_id == "ORD-48201"
    
    session.add_turn("user", "Also check #48205 please")
    assert session.active_order_id == "ORD-48205"


# ==========================================
# 3. Contextual Query Reformulation Tests
# ==========================================

def test_query_reformulation_pronoun_resolution():
    """Verify follow-up queries with pronouns resolve context from prior turns."""
    session = SessionState(session_id="test_sess_003")
    
    # Turn 1: Shipping to Canada
    session.add_turn("user", "Do you ship to Canada?")
    session.add_turn("assistant", "Yes, standard shipping to Canada takes 5-7 business days.")
    
    # Turn 2: Follow-up question with 'it'
    follow_up = "How much does it cost?"
    reformulated = reformulate_query(follow_up, session.turns)
    
    assert "shipping to Canada" in reformulated.lower() or "canada" in reformulated.lower()
    
    # Turn 3: Return policy follow-up
    session.add_turn("user", "I want to return an item.")
    session.add_turn("assistant", "Our return policy allows 30 days for returns.")
    
    follow_up_2 = "How long do I have to return it?"
    reformulated_2 = reformulate_query(follow_up_2, session.turns)
    assert "return" in reformulated_2.lower()


def test_query_reformulation_order_id_resolution():
    """Verify follow-up query inherits active order ID."""
    session = SessionState(session_id="test_sess_004", active_order_id="ORD-48201")
    session.add_turn("user", "Where is order ORD-48201?")
    session.add_turn("assistant", "It is in transit with FedEx.")
    
    follow_up = "Can I cancel it?"
    reformulated = reformulate_query(follow_up, session.turns, active_order_id=session.active_order_id)
    
    assert "ORD-48201" in reformulated


# ==========================================
# 4. Intent Router & Guardrails Tests
# ==========================================

def test_intent_router_classification_all_intents():
    """Verify accurate intent classification for all 5 target categories."""
    router = get_intent_router()
    
    # 1. Greeting / Onboarding
    intent, conf, _ = router.classify("Hello there, what can you help me with?")
    assert intent == INTENT_GREETING
    
    intent, conf, _ = router.classify("Hi")
    assert intent == INTENT_GREETING

    # 2. FAQ Knowledge Query
    intent, conf, _ = router.classify("What is your refund and exchange policy?")
    assert intent == INTENT_FAQ_QUERY
    
    intent, conf, _ = router.classify("Do you accept Apple Pay and credit cards?")
    assert intent == INTENT_FAQ_QUERY

    # 3. Order Tracking Intent
    intent, conf, ent = router.classify("Where is my package for order #ORD-48201?")
    assert intent == INTENT_ORDER_TRACKING
    assert ent.get("order_id") == "ORD-48201"

    # 4. Out of Scope Intent (Coding, Math, Weather, Trivia)
    intent, conf, _ = router.classify("Write me python code for binary search algorithm")
    assert intent == INTENT_OUT_OF_SCOPE
    
    intent, conf, _ = router.classify("What is the weather forecast in New York?")
    assert intent == INTENT_OUT_OF_SCOPE

    # 5. Human Escalation Intent
    intent, conf, _ = router.classify("I want to speak with a human agent immediately")
    assert intent == INTENT_HUMAN_ESCALATION
    
    intent, conf, _ = router.classify("Transfer me to a live customer service representative")
    assert intent == INTENT_HUMAN_ESCALATION


def test_intent_router_suggested_actions():
    """Verify contextual suggested action pills are generated."""
    router = get_intent_router()
    actions = router.get_suggested_actions(INTENT_GREETING)
    
    assert len(actions) >= 3
    assert any("Track Order" in a for a in actions)
    assert any("Return" in a for a in actions)


# ==========================================
# 5. LLM Client, Fallback & Grounding Tests
# ==========================================

def test_gemini_client_grounded_response_with_fallback():
    """Verify Gemini client / local fallback synthesizes grounded response with source citation."""
    llm = get_llm_client()
    
    context = (
        "[FAQ-001] (Category: Shipping & Delivery)\n"
        "Question: How long does standard shipping take?\n"
        "Answer: Standard shipping takes 3-5 business days for domestic orders.\n"
    )
    
    reply = llm.generate_grounded_response(
        query="How long does standard shipping take?",
        formatted_context=context,
        customer_info={"full_name": "Alex Johnson"}
    )
    
    assert "[FAQ-001]" in reply
    assert "3-5" in reply or "business days" in reply


def test_zero_hallucination_on_unknown_queries():
    """Verify queries outside knowledge base return [UNKNOWN_OR_ESCALATE] rather than hallucinating."""
    llm = get_llm_client()
    
    context = (
        "[FAQ-001] (Category: Shipping & Delivery)\n"
        "Question: How long does standard shipping take?\n"
        "Answer: Standard shipping takes 3-5 business days for domestic orders.\n"
    )
    
    # Query unrelated to the context provided
    reply = llm.generate_grounded_response(
        query="Do you sell international airline flight tickets and hotel bookings?",
        formatted_context=context
    )
    
    assert reply == "[UNKNOWN_OR_ESCALATE]"


# ==========================================
# 6. End-to-End Orchestrator Workflow Tests
# ==========================================

def test_orchestrator_multi_turn_flow():
    """Verify end-to-end multi-turn conversation flow through the Grounded Orchestrator."""
    orchestrator = get_orchestrator()
    session_id = "test_e2e_session_001"
    
    # Turn 1: Greeting
    res1 = orchestrator.process_message("Hello!", session_id=session_id)
    assert res1["intent"] == INTENT_GREETING
    assert "Welcome" in res1["reply"] or "Hello" in res1["reply"]
    assert len(res1["suggested_actions"]) > 0

    # Turn 2: FAQ Query
    res2 = orchestrator.process_message(
        "What is your return policy for damaged items?",
        session_id=session_id
    )
    assert res2["intent"] == INTENT_FAQ_QUERY
    assert res2["is_confident"] is True
    assert len(res2["retrieved_sources"]) > 0
    assert any("FAQ-" in s["id"] for s in res2["retrieved_sources"])

    # Turn 3: Out-of-scope query rejection
    res3 = orchestrator.process_message(
        "Can you write a JavaScript function to sort an array?",
        session_id=session_id
    )
    assert res3["intent"] == INTENT_OUT_OF_SCOPE
    assert "unable to assist with topics outside" in res3["reply"] or "Customer Support" in res3["reply"]

    # Turn 4: Escalation request
    res4 = orchestrator.process_message(
        "I need to talk to a human agent please",
        session_id=session_id
    )
    assert res4["intent"] == INTENT_HUMAN_ESCALATION
    assert res4["is_escalated"] is True
    assert res4["escalation_ticket_id"] is not None
    assert "ticket" in res4["reply"].lower()
