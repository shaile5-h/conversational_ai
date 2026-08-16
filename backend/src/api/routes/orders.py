import sys
from pathlib import Path
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, HTTPException, status

# Ensure backend directory is in sys.path when script is executed directly
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

from src.api.schemas import OrderCancelRequest
from src.services.order_service import (
    get_order_details,
    check_cancellation_eligibility,
    cancel_order,
    normalize_order_id
)
from src.services.customer_service import get_customer_profile

router = APIRouter(prefix="/orders", tags=["Orders"])


@router.get(
    "/{order_id}",
    summary="Get order details and live tracking status",
    description="Retrieves package status, items breakdown, carrier tracking number, and delivery date."
)
async def get_order(order_id: str) -> Dict[str, Any]:
    """Retrieve detailed order record."""
    norm_id = normalize_order_id(order_id)
    order = get_order_details(norm_id)
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order '{norm_id}' not found."
        )
    return order


@router.get(
    "/customer/{customer_id}",
    summary="List orders for customer",
    description="Fetches recent order history for a specific customer ID."
)
async def get_customer_orders(customer_id: str) -> List[Dict[str, Any]]:
    """Retrieve all orders placed by a customer."""
    profile = get_customer_profile(customer_id)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Customer '{customer_id}' not found."
        )
    return profile.get("orders", [])


@router.post(
    "/{order_id}/cancel",
    summary="Cancel order",
    description="Cancels an order if it is in 'Processing' or 'Order Placed' status."
)
async def request_order_cancellation(
    order_id: str,
    cancel_req: Optional[OrderCancelRequest] = None
) -> Dict[str, Any]:
    """Attempt order cancellation."""
    norm_id = normalize_order_id(order_id)
    result = cancel_order(norm_id)
    
    if not result["success"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result["message"]
        )
    return result
