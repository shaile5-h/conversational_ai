import sys
from pathlib import Path
from typing import Dict, Any, List
from fastapi import APIRouter, HTTPException, status

# Ensure backend directory is in sys.path when script is executed directly
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

from src.services.customer_service import get_customer_profile, get_all_customers

router = APIRouter(prefix="/customers", tags=["Customers"])


@router.get(
    "",
    summary="List all mock customer profiles",
    description="Retrieves the list of seeded customer accounts."
)
async def list_customers() -> List[Dict[str, Any]]:
    """List all available customer profiles."""
    return get_all_customers()


@router.get(
    "/{customer_id}",
    summary="Get customer profile and order history",
    description="Retrieves account details, loyalty tier, and complete order history for a customer."
)
async def get_customer(customer_id: str) -> Dict[str, Any]:
    """Retrieve detailed customer profile."""
    profile = get_customer_profile(customer_id)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Customer '{customer_id}' not found."
        )
    return profile
