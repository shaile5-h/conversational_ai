import os
import json
import pytest
from pathlib import Path
from fastapi.testclient import TestClient

from src.api.app import app
from src.database.db import init_db
from src.database.seed_data import seed_database
from src.config import settings

client = TestClient(app)


@pytest.fixture(autouse=True)
def setup_api_database(tmp_path, monkeypatch):
    """Set up temporary SQLite database for clean API testing."""
    test_db = str(tmp_path / "test_stage4_api.db")
    init_db(test_db)
    seed_database(test_db)
    monkeypatch.setattr(settings, "DATABASE_PATH", test_db)
    return test_db


# ==========================================
# 1. Root & Health Check Tests
# ==========================================

def test_api_root_endpoint():
    """Verify root endpoint returns API metadata and documentation links."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "NexusBot Conversational AI API"
    assert data["status"] == "online"
    assert data["documentation"]["swagger_ui"] == "/docs"
    assert "endpoints" in data


def test_api_health_check_endpoint():
    """Verify /api/health endpoint confirms database connectivity and index state."""
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["database_connected"] is True
    assert data["indexed_faqs_count"] >= 75
    assert data["fallback_engine_available"] is True


# ==========================================
# 2. Chat Endpoint Tests (POST /api/chat)
# ==========================================

def test_chat_endpoint_faq_inquiry():
    """Verify POST /api/chat accurately answers store policy questions."""
    payload = {
        "customer_id": "CUST-1001",
        "message": "What is your standard return policy window?"
    }
    response = client.post("/api/chat", json=payload)
    assert response.status_code == 200
    data = response.json()
    
    assert "session_id" in data
    assert data["message_id"] > 0
    assert data["intent"] == "FAQ_KNOWLEDGE_QUERY"
    assert data["is_confident"] is True
    assert len(data["retrieved_sources"]) > 0
    assert any("30" in data["reply"] or "return" in data["reply"].lower() for _ in [1])
    assert "response_time_ms" in data


def test_chat_endpoint_order_tracking():
    """Verify POST /api/chat fetches real-time carrier tracking for orders."""
    payload = {
        "customer_id": "CUST-1001",
        "message": "Where is my order #ORD-48201?"
    }
    response = client.post("/api/chat", json=payload)
    assert response.status_code == 200
    data = response.json()
    
    assert data["intent"] == "ORDER_TRACKING"
    assert data["active_order_id"] == "ORD-48201"
    assert "In Transit" in data["reply"] or "FedEx" in data["reply"]
    assert len(data["suggested_actions"]) > 0


def test_chat_endpoint_escalation_flow():
    """Verify POST /api/chat creates escalation ticket on explicit request."""
    payload = {
        "customer_id": "CUST-1001",
        "message": "I need to talk to a human agent right now"
    }
    response = client.post("/api/chat", json=payload)
    assert response.status_code == 200
    data = response.json()
    
    assert data["intent"] == "HUMAN_ESCALATION"
    assert data["is_escalated"] is True
    assert data["escalation_ticket_id"] is not None
    assert data["escalation_ticket_id"].startswith("TICK-")


def test_chat_endpoint_out_of_scope_rejection():
    """Verify POST /api/chat politely declines non-ecommerce requests."""
    payload = {
        "customer_id": "CUST-1001",
        "message": "Write a python script for depth first search"
    }
    response = client.post("/api/chat", json=payload)
    assert response.status_code == 200
    data = response.json()
    
    assert data["intent"] == "OUT_OF_SCOPE"
    assert "unable to assist with topics outside" in data["reply"] or "Customer Support" in data["reply"]


# ==========================================
# 3. Session Endpoints Tests
# ==========================================

def test_session_lifecycle():
    """Verify session creation, transcript retrieval, and session closing."""
    # 1. Create Session
    create_res = client.post("/api/session", json={"customer_id": "CUST-1001"})
    assert create_res.status_code == 201
    sess_data = create_res.json()
    session_id = sess_data["session_id"]
    assert "greeting" in sess_data
    assert len(sess_data["suggested_actions"]) > 0

    # 2. Post a chat message in the session
    chat_res = client.post(
        "/api/chat",
        json={"session_id": session_id, "customer_id": "CUST-1001", "message": "Do you accept Apple Pay?"}
    )
    assert chat_res.status_code == 200

    # 3. Retrieve Session Details & History
    get_res = client.get(f"/api/session/{session_id}")
    assert get_res.status_code == 200
    details = get_res.json()
    assert details["session_id"] == session_id
    assert len(details["messages"]) >= 2  # greeting + user + assistant
    assert any("Apple Pay" in m["content"] for m in details["messages"])

    # 4. Close Session
    del_res = client.delete(f"/api/session/{session_id}")
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "CLOSED"


# ==========================================
# 4. Feedback Endpoints Tests
# ==========================================

def test_feedback_submission_and_retrieval():
    """Verify thumbs up/down rating recording and negative feedback logs."""
    # 1. Create a chat exchange
    chat_res = client.post(
        "/api/chat",
        json={"customer_id": "CUST-1001", "message": "What is the warranty policy?"}
    )
    chat_data = chat_res.json()
    session_id = chat_data["session_id"]
    message_id = chat_data["message_id"]

    # 2. Submit Thumbs Down feedback
    fb_payload = {
        "session_id": session_id,
        "message_id": message_id,
        "rating": -1,
        "comment": "Did not specify electronics warranty duration",
        "disliked_category": "Inaccurate Policy"
    }
    fb_res = client.post("/api/feedback", json=fb_payload)
    assert fb_res.status_code == 201
    fb_data = fb_res.json()
    assert fb_data["feedback_id"] > 0
    assert fb_data["status"] == "recorded"

    # 3. Retrieve Disliked Feedback Logs
    disliked_res = client.get("/api/feedback/disliked")
    assert disliked_res.status_code == 200
    disliked_list = disliked_res.json()
    assert len(disliked_list) > 0
    assert disliked_list[0]["disliked_category"] == "Inaccurate Policy"
    assert "warranty" in disliked_list[0]["comment"].lower()

    # 4. Export Feedback Dataset
    export_res = client.get("/api/feedback/export")
    assert export_res.status_code == 200
    assert export_res.json()["success"] is True


# ==========================================
# 5. Orders Endpoints Tests
# ==========================================

def test_orders_endpoints():
    """Verify GET /api/orders/{order_id} and POST /api/orders/{order_id}/cancel."""
    # 1. Lookup in-transit order
    res1 = client.get("/api/orders/ORD-48201")
    assert res1.status_code == 200
    order1 = res1.json()
    assert order1["order_id"] == "ORD-48201"
    assert order1["status"] == "In Transit"
    assert order1["tracking_carrier"] == "FedEx"
    assert len(order1["items"]) == 2

    # 2. Attempt cancel on in-transit order (should fail 400)
    cancel_fail = client.post("/api/orders/ORD-48201/cancel")
    assert cancel_fail.status_code == 400

    # 3. Attempt cancel on processing order (should succeed)
    cancel_ok = client.post("/api/orders/ORD-31102/cancel")
    assert cancel_ok.status_code == 200
    assert cancel_ok.json()["status"] == "Cancelled"

    # 4. Customer order history
    cust_orders = client.get("/api/orders/customer/CUST-1001")
    assert cust_orders.status_code == 200
    assert len(cust_orders.json()) >= 2


# ==========================================
# 6. Customers Endpoints Tests
# ==========================================

def test_customers_endpoints():
    """Verify customer profile lookups."""
    # 1. List all customers
    all_cust = client.get("/api/customers")
    assert all_cust.status_code == 200
    assert len(all_cust.json()) >= 5

    # 2. Single customer profile
    single = client.get("/api/customers/CUST-1001")
    assert single.status_code == 200
    data = single.json()
    assert data["customer_id"] == "CUST-1001"
    assert data["loyalty_tier"] == "Gold"


# ==========================================
# 7. Analytics Metrics Endpoint Tests
# ==========================================

def test_analytics_metrics_endpoint():
    """Verify operational telemetry and metrics calculation."""
    # Generate some chat activity
    client.post("/api/chat", json={"message": "What is the return policy?"})
    client.post("/api/chat", json={"message": "Where is order ORD-48201?"})

    res = client.get("/api/analytics/metrics")
    assert res.status_code == 200
    metrics = res.json()
    
    assert metrics["total_sessions"] >= 1
    assert metrics["total_messages"] >= 2
    assert "escalation_rate_pct" in metrics
    assert "intent_distribution" in metrics
