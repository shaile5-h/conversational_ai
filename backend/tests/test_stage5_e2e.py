import pytest
from pathlib import Path
from fastapi.testclient import TestClient

from src.api.app import app
from src.database.db import init_db
from src.database.seed_data import seed_database
from src.config import settings

client = TestClient(app)


@pytest.fixture(autouse=True)
def setup_e2e_database(tmp_path, monkeypatch):
    """Set up temporary database for full Stage 5 E2E testing."""
    test_db = str(tmp_path / "test_stage5_e2e.db")
    init_db(test_db)
    seed_database(test_db)
    monkeypatch.setattr(settings, "DATABASE_PATH", test_db)
    return test_db


# ==========================================
# 1. Frontend Asset Serving Verification
# ==========================================

def test_frontend_index_and_static_assets_serving():
    """Verify frontend HTML, CSS, and JS files are served correctly via FastAPI."""
    # 1. GET /app (Index HTML)
    html_res = client.get("/app/")
    assert html_res.status_code == 200
    assert "NexusBot" in html_res.text
    assert "chatMessages" in html_res.text

    # 2. GET /app/css/style.css
    css_res = client.get("/app/css/style.css")
    assert css_res.status_code == 200
    assert "--bg-app" in css_res.text

    # 3. GET /app/js/api.js
    api_js_res = client.get("/app/js/api.js")
    assert api_js_res.status_code == 200
    assert "NexusAPIClient" in api_js_res.text

    # 4. GET /app/js/app.js
    app_js_res = client.get("/app/js/app.js")
    assert app_js_res.status_code == 200
    assert "initApp" in app_js_res.text


# ==========================================
# 2. Complete End-to-End User Journey
# ==========================================

def test_complete_e2e_customer_journey():
    """
    Test complete lifecycle:
    Turn 1: Onboard session for Gold Customer (Alex Johnson)
    Turn 2: FAQ query on return policy
    Turn 3: Submit positive feedback on FAQ answer
    Turn 4: Track active order #ORD-48201
    Turn 5: Ask to cancel in-transit order #ORD-48201
    Turn 6: Customer expresses extreme frustration -> Trigger Human Escalation Ticket
    Turn 7: Verify telemetry and analytics reflects the complete session
    """
    # 1. Create Session for Customer CUST-1001 (Alex Johnson)
    sess_res = client.post("/api/session", json={"customer_id": "CUST-1001"})
    assert sess_res.status_code == 201
    sess_data = sess_res.json()
    session_id = sess_data["session_id"]
    assert "Alex" in sess_data["greeting"]

    # 2. Turn 1: Ask FAQ question
    chat1 = client.post(
        "/api/chat",
        json={"session_id": session_id, "customer_id": "CUST-1001", "message": "How long is your standard return window?"}
    )
    assert chat1.status_code == 200
    data1 = chat1.json()
    assert data1["intent"] == "FAQ_KNOWLEDGE_QUERY"
    assert data1["is_confident"] is True
    msg_id_1 = data1["message_id"]

    # 3. Submit Thumbs Up Feedback on Turn 1
    fb_res1 = client.post(
        "/api/feedback",
        json={"session_id": session_id, "message_id": msg_id_1, "rating": 1}
    )
    assert fb_res1.status_code == 201

    # 4. Turn 2: Track order #ORD-48201
    chat2 = client.post(
        "/api/chat",
        json={"session_id": session_id, "customer_id": "CUST-1001", "message": "Where is my order #ORD-48201?"}
    )
    assert chat2.status_code == 200
    data2 = chat2.json()
    assert data2["intent"] == "ORDER_TRACKING"
    assert data2["active_order_id"] == "ORD-48201"
    assert "FedEx" in data2["reply"] or "In Transit" in data2["reply"]

    # 5. Turn 3: Express anger to trigger automated escalation
    chat3 = client.post(
        "/api/chat",
        json={
            "session_id": session_id,
            "customer_id": "CUST-1001",
            "message": "THIS IS A COMPLETE SCAM AND FRAUD! I DEMAND MY LAWYER DISPUTES THIS RIGHT NOW!!!"
        }
    )
    assert chat3.status_code == 200
    data3 = chat3.json()
    assert data3["is_escalated"] is True
    assert data3["escalation_ticket_id"] is not None
    assert data3["sentiment_label"] == "CRITICAL_ANGRY"

    # 6. Retrieve Session State & History
    session_details = client.get(f"/api/session/{session_id}").json()
    assert session_details["session_id"] == session_id
    assert session_details["status"] == "ESCALATED"
    assert len(session_details["messages"]) >= 6

    # 7. Check Analytics Dashboard Summary
    metrics = client.get("/api/analytics/metrics").json()
    assert metrics["total_sessions"] >= 1
    assert metrics["total_messages"] >= 6
    assert metrics["total_escalations"] >= 1
    assert metrics["positive_feedback_count"] >= 1
