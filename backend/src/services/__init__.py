"""Services module containing Customer, Order, and Escalation services."""

from src.services.customer_service import get_customer_profile, get_all_customers
from src.services.order_service import (
    get_order_details,
    extract_order_id,
    check_cancellation_eligibility,
    cancel_order,
    format_order_card,
    normalize_order_id
)
from src.services.escalation_service import (
    get_escalation_service,
    EscalationService,
    EscalationTicket
)

__all__ = [
    "get_customer_profile",
    "get_all_customers",
    "get_order_details",
    "extract_order_id",
    "check_cancellation_eligibility",
    "cancel_order",
    "format_order_card",
    "normalize_order_id",
    "get_escalation_service",
    "EscalationService",
    "EscalationTicket"
]
