import sys
from pathlib import Path
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, HTTPException, status, Query

# Ensure backend directory is in sys.path when script is executed directly
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

from src.api.schemas import (
    FeedbackSubmitRequest,
    FeedbackResponse,
    DislikedFeedbackItem
)
from src.services.logging_service import log_feedback
from src.services.feedback_service import get_disliked_feedbacks, export_feedback_data

router = APIRouter(prefix="/feedback", tags=["Feedback"])


@router.post(
    "",
    response_model=FeedbackResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit message feedback rating",
    description="Records thumbs up (+1) or thumbs down (-1) on an assistant message with optional text review and dissatisfaction category."
)
async def submit_feedback(request: FeedbackSubmitRequest) -> FeedbackResponse:
    """Submit user rating and feedback for a specific bot reply."""
    if request.rating not in (1, -1):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Rating must be either +1 (Thumbs Up) or -1 (Thumbs Down)."
        )

    try:
        feedback_id = log_feedback(
            session_id=request.session_id,
            message_id=request.message_id,
            rating=request.rating,
            comment=request.comment,
            disliked_category=request.disliked_category
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to record feedback: {str(e)}"
        )

    msg = "Thank you for the positive feedback!" if request.rating > 0 else "Thank you for your feedback. We will review this to improve our answers."

    return FeedbackResponse(
        feedback_id=feedback_id,
        session_id=request.session_id,
        message_id=request.message_id,
        rating=request.rating,
        status="recorded",
        message=msg
    )


@router.get(
    "/disliked",
    response_model=List[DislikedFeedbackItem],
    summary="Retrieve disliked response logs",
    description="Fetches negative feedback instances paired with the original query and bot reply for prompt and knowledge base optimization."
)
async def get_negative_feedback_logs(
    limit: int = Query(default=50, ge=1, le=500, description="Max feedback records to return")
) -> List[DislikedFeedbackItem]:
    """Retrieve negative feedback items for diagnostics and refinement."""
    raw_items = get_disliked_feedbacks(limit=limit)
    
    items: List[DislikedFeedbackItem] = []
    for r in raw_items:
        items.append(
            DislikedFeedbackItem(
                feedback_id=r["feedback_id"],
                session_id=r["session_id"],
                message_id=r["message_id"],
                rating=r["rating"],
                comment=r.get("comment"),
                disliked_category=r.get("disliked_category"),
                user_query=r.get("user_query"),
                bot_reply=r.get("bot_reply"),
                timestamp=str(r["timestamp"])
            )
        )
    return items


@router.get(
    "/export",
    summary="Export negative feedback dataset",
    description="Exports disliked feedbacks to JSON format for continuous retraining and prompt tuning."
)
async def export_feedback_dataset() -> Dict[str, Any]:
    """Export feedback logs to JSON file."""
    try:
        out_path = export_feedback_data()
        return {
            "success": True,
            "export_path": out_path,
            "message": "Feedback dataset successfully exported for model refinement."
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to export feedback dataset: {str(e)}"
        )
