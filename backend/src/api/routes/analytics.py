import sys
from pathlib import Path
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, Query

# Ensure backend directory is in sys.path when script is executed directly
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

from src.api.schemas import AnalyticsMetricsResponse
from src.services.feedback_service import get_analytics_summary
from src.services.escalation_service import get_escalation_service

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get(
    "/metrics",
    response_model=AnalyticsMetricsResponse,
    summary="Get system operational metrics and telemetry",
    description="Calculates real-time totals for chat sessions, messages, escalation rates, sentiment trends, and feedback distribution."
)
async def get_metrics() -> AnalyticsMetricsResponse:
    """Retrieve telemetry metrics dashboard summary."""
    data = get_analytics_summary()
    return AnalyticsMetricsResponse(**data)


@router.get(
    "/escalations",
    summary="List escalation support tickets",
    description="Retrieves live agent escalation queue and handoff records."
)
async def list_escalations(
    status: Optional[str] = Query(default=None, description="Filter by status e.g. OPEN, IN_PROGRESS, RESOLVED"),
    session_id: Optional[str] = Query(default=None, description="Filter by session ID")
) -> List[Dict[str, Any]]:
    """List escalation tickets."""
    esc_service = get_escalation_service()
    return esc_service.list_tickets(session_id=session_id, status=status)
