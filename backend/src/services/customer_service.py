import sys
import json
from pathlib import Path
from typing import Dict, Any, Optional, List

# Ensure backend directory is in sys.path when script is executed directly
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from src.database.db import get_db_connection


def get_customer_profile(customer_id: str, db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """
    Retrieve customer record, loyalty tier, address, and recent order history from SQLite.
    """
    if not customer_id:
        return None

    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        
        # 1. Fetch customer details
        cursor.execute(
            """
            SELECT customer_id, full_name, email, loyalty_tier, shipping_address, created_at
            FROM customers
            WHERE customer_id = ?
            """,
            (customer_id,)
        )
        row = cursor.fetchone()
        if not row:
            return None

        profile = dict(row)

        # 2. Fetch associated orders
        cursor.execute(
            """
            SELECT order_id, status, items_json, total_amount, tracking_carrier,
                   tracking_number, estimated_delivery, order_date, is_cancellable
            FROM orders
            WHERE customer_id = ?
            ORDER BY order_date DESC
            """,
            (customer_id,)
        )
        order_rows = cursor.fetchall()
        
        orders_list = []
        for o_row in order_rows:
            o_dict = dict(o_row)
            try:
                o_dict["items"] = json.loads(o_dict.get("items_json", "[]"))
            except Exception:
                o_dict["items"] = []
            orders_list.append(o_dict)

        profile["orders"] = orders_list
        profile["order_count"] = len(orders_list)
        
        # Active order is the most recent order that is not Delivered/Cancelled
        active_orders = [o for o in orders_list if o["status"] not in ("Delivered", "Cancelled", "Refunded")]
        profile["active_order"] = active_orders[0] if active_orders else (orders_list[0] if orders_list else None)

        return profile


def get_all_customers(db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Retrieve all customer profiles for system management."""
    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT customer_id, full_name, email, loyalty_tier, shipping_address FROM customers")
        return [dict(r) for r in cursor.fetchall()]
