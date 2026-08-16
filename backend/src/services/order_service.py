import sys
import re
import json
from pathlib import Path
from typing import Dict, Any, Optional, List

# Ensure backend directory is in sys.path when script is executed directly
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from src.database.db import get_db_connection


def normalize_order_id(order_id_input: str) -> str:
    """Normalize various order ID formats (e.g., '#48201', '48201', 'ord-48201') into 'ORD-48201'."""
    clean = order_id_input.strip().upper()
    match = re.search(r'(?:ORD-)?(\d{5})', clean)
    if match:
        return f"ORD-{match.group(1)}"
    return clean


def extract_order_id(text: str, session_context: Optional[Dict[str, Any]] = None) -> Optional[str]:
    """
    Extract order ID from text or fallback to session context.
    Matches patterns like 'ORD-48201', '#48201', 'order 48201', 'order #48201'.
    """
    match = re.search(r'\bORD-(\d{5})\b|#(\d{5})\b|\border\s+(?:#)?(\d{5})\b', text, re.IGNORECASE)
    if match:
        digits = match.group(1) or match.group(2) or match.group(3)
        if digits:
            return f"ORD-{digits}"

    if session_context:
        if session_context.get("active_order_id"):
            return normalize_order_id(session_context["active_order_id"])
        if session_context.get("order_id"):
            return normalize_order_id(session_context["order_id"])

    return None


def get_order_details(order_id: str, db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """
    Look up real-time order record, status, carrier details, ETA, and package items from SQLite.
    """
    normalized_id = normalize_order_id(order_id)

    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT o.order_id, o.customer_id, o.status, o.items_json, o.total_amount,
                   o.tracking_carrier, o.tracking_number, o.estimated_delivery,
                   o.order_date, o.is_cancellable,
                   c.full_name, c.shipping_address, c.loyalty_tier
            FROM orders o
            LEFT JOIN customers c ON o.customer_id = c.customer_id
            WHERE o.order_id = ?
            """,
            (normalized_id,)
        )
        row = cursor.fetchone()
        if not row:
            return None

        order_dict = dict(row)
        try:
            order_dict["items"] = json.loads(order_dict.get("items_json", "[]"))
        except Exception:
            order_dict["items"] = []

        # Construct tracking tracking status descriptor
        carrier = order_dict.get("tracking_carrier") or "Carrier"
        trk_num = order_dict.get("tracking_number") or "N/A"
        order_dict["tracking_summary"] = f"{carrier} ({trk_num})"

        return order_dict


def check_cancellation_eligibility(order_id: str, db_path: Optional[str] = None) -> Dict[str, Any]:
    """
    Determine if an order can be cancelled based on its fulfillment status.
    - Only 'Processing' or 'Order Placed' orders can be cancelled.
    - 'In Transit', 'Out for Delivery', 'Shipped', or 'Delivered' orders cannot be cancelled.
    """
    order = get_order_details(order_id, db_path=db_path)
    if not order:
        return {
            "order_id": order_id,
            "is_cancellable": False,
            "status": "NOT_FOUND",
            "reason": f"Order {order_id} could not be found in our system."
        }

    status = order.get("status", "")
    carrier = order.get("tracking_carrier") or "shipping carrier"

    if status in ("Processing", "Order Placed", "Pending"):
        return {
            "order_id": order["order_id"],
            "is_cancellable": True,
            "status": status,
            "reason": f"Order {order['order_id']} is currently '{status}' and is eligible for immediate cancellation."
        }

    if status in ("In Transit", "Out for Delivery", "Shipped"):
        return {
            "order_id": order["order_id"],
            "is_cancellable": False,
            "status": status,
            "reason": (
                f"Order {order['order_id']} is currently '{status}' with {carrier} and has already left the fulfillment center. "
                "It cannot be cancelled in transit, but you can initiate a hassle-free return once delivered."
            )
        }

    if status == "Delivered":
        return {
            "order_id": order["order_id"],
            "is_cancellable": False,
            "status": status,
            "reason": f"Order {order['order_id']} was already delivered. You can initiate a return within our 30-day return window."
        }

    if status == "Cancelled":
        return {
            "order_id": order["order_id"],
            "is_cancellable": False,
            "status": status,
            "reason": f"Order {order['order_id']} is already cancelled."
        }

    return {
        "order_id": order["order_id"],
        "is_cancellable": False,
        "status": status,
        "reason": f"Order {order['order_id']} is in '{status}' status and cannot be cancelled automatically."
    }


def cancel_order(order_id: str, db_path: Optional[str] = None) -> Dict[str, Any]:
    """
    Execute order cancellation in SQLite database if eligible.
    """
    eligibility = check_cancellation_eligibility(order_id, db_path=db_path)
    if not eligibility["is_cancellable"]:
        return {
            "success": False,
            "order_id": eligibility["order_id"],
            "status": eligibility["status"],
            "message": eligibility["reason"]
        }

    normalized_id = eligibility["order_id"]
    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            UPDATE orders
            SET status = 'Cancelled', is_cancellable = 0
            WHERE order_id = ?
            """,
            (normalized_id,)
        )

    return {
        "success": True,
        "order_id": normalized_id,
        "status": "Cancelled",
        "message": f"Order **{normalized_id}** has been successfully cancelled. A full refund has been initiated to your original payment method."
    }


def format_order_card(order: Dict[str, Any]) -> str:
    """Format structured order details into an attractive Markdown summary card."""
    items_str = ", ".join([f"{it.get('name', 'Item')} (x{it.get('quantity', 1)})" for it in order.get("items", [])])
    if not items_str:
        items_str = "Standard package items"

    status = order.get("status", "Unknown")
    carrier = order.get("tracking_carrier", "Standard Carrier")
    trk_num = order.get("tracking_number", "Pending")
    delivery = order.get("estimated_delivery", "Pending Confirmation")
    total = order.get("total_amount", 0.0)

    # Status Emoji indicator
    status_emoji = "📦"
    if status == "In Transit":
        status_emoji = "🚚"
    elif status == "Out for Delivery":
        status_emoji = "🏃‍♂️"
    elif status == "Delivered":
        status_emoji = "✅"
    elif status == "Cancelled":
        status_emoji = "🚫"
    elif status == "Processing":
        status_emoji = "⚙️"

    lines = [
        f"### {status_emoji} Order Status: **{order.get('order_id')}**",
        f"- **Status:** {status}",
        f"- **Carrier:** {carrier} (Tracking: `{trk_num}`)",
        f"- **Estimated Delivery:** {delivery}",
        f"- **Total Amount:** ${total:.2f}",
        f"- **Items:** {items_str}"
    ]

    return "\n".join(lines)
