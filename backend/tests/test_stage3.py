import os
import json
import pytest
from pathlib import Path
from typing import Dict, Any

from src.config import settings
from src.database.db import init_db
from src.database.seed_data import seed_database
from src.services.customer_service import get_customer_profile, get_all_customers
from src.services.order_service import (
    get_order_details,
    extract_order_id,
    check_cancellation_eligibility,
    cancel_order,
    format_order_card,
    normalize_order_id
)
from src.core.sentiment import (
    get_sentiment_detector,
    SentimentDetector,
    LABEL_POSITIVE,
    LABEL_NEUTRAL,
    LABEL_FRUSTRATED,
    LABEL_CRITICAL_ANGRY
)
from src.services.escalation_service import get_escalation_service, EscalationService
from src.core.orchestrator import get_orchestrator, GroundedOrchestrator
from src.core.memory import SessionMemoryManager


@pytest.fixture(autouse=True)
def setup_test_database(tmp_path):
    """Set up temporary SQLite database seeded with mock customers and orders."""
    test_db = str(tmp_path / "test_stage3.db")
    init_db(test_db)
    seed_database(test_db)
    return test_db


# ==========================================
# 1. Customer Service Tests
# ==========================================

def test_get_customer_profile(setup_test_database):
    """Verify customer profile retrieval including loyalty tier and order history."""
    db_path = setup_test_database
    profile = get_customer_profile("CUST-1001", db_path=db_path)
    
    assert profile is not None
    assert profile["customer_id"] == "CUST-1001"
    assert profile["full_name"] == "Alex Johnson"
    assert profile["loyalty_tier"] == "Gold"
    assert "Springfield" in profile["shipping_address"]
    assert profile["order_count"] >= 2
    assert len(profile["orders"]) >= 2
    
    # Active order should be the in-transit order
    assert profile["active_order"] is not None
    assert profile["active_order"]["order_id"] == "ORD-48201"


def test_get_customer_profile_non_existent(setup_test_database):
    """Verify non-existent customer returns None."""
    db_path = setup_test_database
    profile = get_customer_profile("CUST-9999", db_path=db_path)
    assert profile is None


# ==========================================
# 2. Order Service Tests
# ==========================================

def test_get_order_details(setup_test_database):
    """Verify real-time order record lookup with items and carrier data."""
    db_path = setup_test_database
    order = get_order_details("ORD-48201", db_path=db_path)
    
    assert order is not None
    assert order["order_id"] == "ORD-48201"
    assert order["customer_id"] == "CUST-1001"
    assert order["status"] == "In Transit"
    assert order["tracking_carrier"] == "FedEx"
    assert order["tracking_number"] == "TRK-FDX-9948201"
    assert "Tomorrow" in order["estimated_delivery"]
    assert len(order["items"]) == 2
    assert any("Merino Wool" in it["name"] for it in order["items"])


def test_extract_order_id_patterns():
    """Verify extraction of order IDs across various syntax forms."""
    assert extract_order_id("Where is order ORD-48201?") == "ORD-48201"
    assert extract_order_id("Check status of #48205 please") == "ORD-48205"
    assert extract_order_id("Track order 31102") == "ORD-31102"
    assert extract_order_id("How do I return?", session_context={"active_order_id": "ORD-48201"}) == "ORD-48201"


def test_check_cancellation_eligibility(setup_test_database):
    """Verify cancellation rules based on fulfillment state."""
    db_path = setup_test_database
    
    # 1. Processing order is cancellable
    res_proc = check_cancellation_eligibility("ORD-31102", db_path=db_path)
    assert res_proc["is_cancellable"] is True
    assert res_proc["status"] == "Processing"

    # 2. In Transit order is NOT cancellable
    res_transit = check_cancellation_eligibility("ORD-48201", db_path=db_path)
    assert res_transit["is_cancellable"] is False
    assert "cannot be cancelled in transit" in res_transit["reason"].lower() or "already left" in res_transit["reason"].lower()

    # 3. Delivered order is NOT cancellable
    res_deliv = check_cancellation_eligibility("ORD-90210", db_path=db_path)
    assert res_deliv["is_cancellable"] is False
    assert "already delivered" in res_deliv["reason"].lower()


def test_cancel_order_execution(setup_test_database):
    """Verify cancellation state update in database."""
    db_path = setup_test_database
    
    # Attempt cancel on eligible order
    cancel_res = cancel_order("ORD-31102", db_path=db_path)
    assert cancel_res["success"] is True
    assert cancel_res["status"] == "Cancelled"
    
    # Verify status in database changed
    updated = get_order_details("ORD-31102", db_path=db_path)
    assert updated["status"] == "Cancelled"
    assert updated["is_cancellable"] == 0


# ==========================================
# 3. Sentiment & Frustration Detection Tests
# ==========================================

def test_sentiment_positive_detection():
    """Verify positive customer sentiment classification."""
    detector = get_sentiment_detector()
    res = detector.analyze("Thank you so much for your fast and helpful assistance! I love your products.")
    
    assert res.sentiment_label == LABEL_POSITIVE
    assert res.compound_score >= 0.25
    assert res.is_frustrated is False


def test_sentiment_neutral_detection():
    """Verify neutral inquiry classification."""
    detector = get_sentiment_detector()
    res = detector.analyze("What is the shipping cost to California for standard delivery?")
    
    assert res.sentiment_label == LABEL_NEUTRAL
    assert res.is_frustrated is False


def test_sentiment_frustrated_detection():
    """Verify frustration detection with negative lexicon."""
    detector = get_sentiment_detector()
    res = detector.analyze("This is ridiculous and terrible service, my package was supposed to arrive yesterday!")
    
    assert res.sentiment_label in (LABEL_FRUSTRATED, LABEL_CRITICAL_ANGRY)
    assert res.is_frustrated is True
    assert res.compound_score < 0.0


def test_sentiment_critical_angry_detection():
    """Verify critical anger with high caps, threats, or fraud keywords."""
    detector = get_sentiment_detector()
    
    # Critical threat keyword
    res1 = detector.analyze("THIS IS A COMPLETE SCAM AND I AM GOING TO SUE YOUR COMPANY WITH MY LAWYER!")
    assert res1.sentiment_label == LABEL_CRITICAL_ANGRY
    assert res1.is_critical is True
    assert res1.is_frustrated is True

    # High caps ratio with aggressive exclamations
    res2 = detector.analyze("WHERE IS MY REFUND??? GIVE ME MY MONEY BACK IMMEDIATELY!!!")
    assert res2.sentiment_label in (LABEL_CRITICAL_ANGRY, LABEL_FRUSTRATED)
    assert res2.is_frustrated is True


# ==========================================
# 4. Escalation Service & SQLite Persistence Tests
# ==========================================

def test_escalation_ticket_creation_and_persistence(setup_test_database):
    """Verify ticket generation, database persistence, and session state transition."""
    db_path = setup_test_database
    esc_service = EscalationService()
    
    ticket = esc_service.create_ticket(
        session_id="test_esc_sess_100",
        customer_id="CUST-1001",
        reason="Order arrived damaged with broken zipper",
        priority="HIGH",
        transcript_summary="User reported damaged package on ORD-48201",
        db_path=db_path
    )
    
    assert ticket.ticket_id.startswith("TICK-")
    assert ticket.priority == "HIGH"
    assert ticket.status == "OPEN"
    
    # Verify retrieval from database
    retrieved = esc_service.get_ticket(ticket.ticket_id, db_path=db_path)
    assert retrieved is not None
    assert retrieved["ticket_id"] == ticket.ticket_id
    assert retrieved["session_id"] == "test_esc_sess_100"
    assert retrieved["customer_id"] == "CUST-1001"
    assert retrieved["reason"] == "Order arrived damaged with broken zipper"
    assert retrieved["priority"] == "HIGH"
    assert retrieved["status"] == "OPEN"


# ==========================================
# 5. Automated Orchestrator Escalation Workflow Tests
# ==========================================

def test_orchestrator_explicit_escalation(setup_test_database):
    """Verify explicit escalation command creates ticket and returns handoff confirmation."""
    db_path = setup_test_database
    orchestrator = GroundedOrchestrator(db_path=db_path)
    
    response = orchestrator.process_message(
        "I need to speak to a real human agent immediately please",
        session_id="sess_explicit_esc"
    )
    
    assert response["is_escalated"] is True
    assert response["escalation_ticket_id"] is not None
    assert response["escalation_ticket_id"].startswith("TICK-")
    assert "ticket" in response["reply"].lower()


def test_orchestrator_consecutive_frustration_escalation(setup_test_database):
    """Verify 2 consecutive frustrated turns trigger automatic escalation."""
    db_path = setup_test_database
    orchestrator = GroundedOrchestrator(db_path=db_path)
    session_id = "sess_frust_esc"
    
    # Turn 1: Frustrated message
    res1 = orchestrator.process_message(
        "This service is awful, where is my package?",
        session_id=session_id
    )
    assert res1["is_frustrated"] is True
    assert res1["is_escalated"] is False

    # Turn 2: Second consecutive frustrated message
    res2 = orchestrator.process_message(
        "Still useless, nobody answered me and this is ridiculous garbage!",
        session_id=session_id
    )
    assert res2["is_frustrated"] is True
    assert res2["is_escalated"] is True
    assert res2["escalation_ticket_id"] is not None
    assert "apologize" in res2["reply"].lower() or "ticket" in res2["reply"].lower()


def test_orchestrator_critical_anger_immediate_escalation(setup_test_database):
    """Verify critical threat or dispute triggers immediate URGENT escalation."""
    db_path = setup_test_database
    orchestrator = GroundedOrchestrator(db_path=db_path)
    
    res = orchestrator.process_message(
        "THIS IS A TOTAL FRAUD SCAM AND I AM CALLING MY LAWYER TO SUE YOU!",
        session_id="sess_critical_esc"
    )
    
    assert res["is_escalated"] is True
    assert res["escalation_ticket_id"] is not None
    assert res["sentiment_label"] == LABEL_CRITICAL_ANGRY


# ==========================================
# 6. End-to-End Dynamic Tool & Orchestrator Flow
# ==========================================

def test_orchestrator_end_to_end_order_flow(setup_test_database):
    """
    Verify complete multi-turn flow:
    Turn 1: Tracking order #ORD-48201
    Turn 2: Follow-up cancellation check on the order
    Turn 3: General FAQ policy question
    """
    db_path = setup_test_database
    orchestrator = GroundedOrchestrator(db_path=db_path)
    session_id = "sess_e2e_tools"
    
    # Turn 1: Track order #ORD-48201
    res1 = orchestrator.process_message(
        "Where is my order #ORD-48201?",
        session_id=session_id,
        customer_id="CUST-1001"
    )
    assert res1["intent"] == "ORDER_TRACKING"
    assert res1["active_order_id"] == "ORD-48201"
    assert "In Transit" in res1["reply"] or "FedEx" in res1["reply"]

    # Turn 2: Cancellation inquiry using pronoun 'it'
    res2 = orchestrator.process_message(
        "Can I cancel it right now?",
        session_id=session_id,
        customer_id="CUST-1001"
    )
    assert "ORD-48201" in res2["reformulated_query"]
    assert any(phrase in res2["reply"].lower() for phrase in ["cannot be cancel", "cannot be cancelled", "in transit", "already left", "return the parcel"])

    # Turn 3: Return policy inquiry
    res3 = orchestrator.process_message(
        "What is the return window once it arrives?",
        session_id=session_id,
        customer_id="CUST-1001"
    )
    assert res3["is_confident"] is True
    assert len(res3["retrieved_sources"]) > 0
