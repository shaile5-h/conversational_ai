import sys
import json
import sqlite3
from pathlib import Path

# Ensure backend directory is in sys.path when script is executed directly
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from typing import Optional
from src.config import settings
from src.database.db import get_db_connection, init_db

MOCK_CUSTOMERS = [
    {
        "customer_id": "CUST-1001",
        "full_name": "Alex Johnson",
        "email": "alex.johnson@example.com",
        "loyalty_tier": "Gold",
        "shipping_address": "742 Evergreen Terrace, Springfield, OR 97477"
    },
    {
        "customer_id": "CUST-1002",
        "full_name": "Sarah Lee",
        "email": "sarah.lee@example.com",
        "loyalty_tier": "VIP",
        "shipping_address": "10880 Wilshire Blvd, Suite 400, Los Angeles, CA 90024"
    },
    {
        "customer_id": "CUST-1003",
        "full_name": "Marcus Chen",
        "email": "marcus.chen@example.com",
        "loyalty_tier": "Silver",
        "shipping_address": "450 Serra Mall, Stanford, CA 94305"
    },
    {
        "customer_id": "CUST-1004",
        "full_name": "Emily Davis",
        "email": "emily.davis@example.com",
        "loyalty_tier": "Bronze",
        "shipping_address": "221B Baker St, Boston, MA 02116"
    },
    {
        "customer_id": "CUST-1005",
        "full_name": "David Miller",
        "email": "david.miller@example.com",
        "loyalty_tier": "Bronze",
        "shipping_address": "500 S Buena Vista St, Burbank, CA 91521"
    }
]

MOCK_ORDERS = [
    {
        "order_id": "ORD-48201",
        "customer_id": "CUST-1001",
        "status": "In Transit",
        "items_json": json.dumps([
            {"sku": "SKU-JKT-01", "name": "Merino Wool Winter Jacket (Navy, M)", "quantity": 1, "price": 149.99},
            {"sku": "SKU-GLV-02", "name": "Thermal Touchscreen Gloves (Black)", "quantity": 1, "price": 29.99}
        ]),
        "total_amount": 179.98,
        "tracking_carrier": "FedEx",
        "tracking_number": "TRK-FDX-9948201",
        "estimated_delivery": "Tomorrow by 2:00 PM",
        "order_date": "2026-08-14 10:30:00",
        "is_cancellable": 0
    },
    {
        "order_id": "ORD-90210",
        "customer_id": "CUST-1001",
        "status": "Delivered",
        "items_json": json.dumps([
            {"sku": "SKU-SHO-09", "name": "Eco-Stride Running Shoes (Grey, 10.5)", "quantity": 1, "price": 119.50}
        ]),
        "total_amount": 119.50,
        "tracking_carrier": "UPS",
        "tracking_number": "TRK-UPS-8840210",
        "estimated_delivery": "Delivered on Aug 13, 2026",
        "order_date": "2026-08-10 14:15:00",
        "is_cancellable": 0
    },
    {
        "order_id": "ORD-31102",
        "customer_id": "CUST-1002",
        "status": "Processing",
        "items_json": json.dumps([
            {"sku": "SKU-BAG-04", "name": "Italian Leather Commuter Tote (Cognac)", "quantity": 1, "price": 220.00}
        ]),
        "total_amount": 220.00,
        "tracking_carrier": "FedEx",
        "tracking_number": "Pending Label Creation",
        "estimated_delivery": "Aug 19, 2026",
        "order_date": "2026-08-16 09:00:00",
        "is_cancellable": 1
    },
    {
        "order_id": "ORD-55419",
        "customer_id": "CUST-1002",
        "status": "Out for Delivery",
        "items_json": json.dumps([
            {"sku": "SKU-WAT-11", "name": "Solar Chronograph Watch (Silver/Mesh)", "quantity": 1, "price": 185.00}
        ]),
        "total_amount": 185.00,
        "tracking_carrier": "USPS",
        "tracking_number": "TRK-USPS-7755419",
        "estimated_delivery": "Today by 7:00 PM",
        "order_date": "2026-08-13 11:20:00",
        "is_cancellable": 0
    },
    {
        "order_id": "ORD-66720",
        "customer_id": "CUST-1003",
        "status": "Delivered",
        "items_json": json.dumps([
            {"sku": "SKU-HDY-07", "name": "Organic Heavyweight Hoodie (Charcoal, L)", "quantity": 2, "price": 75.00}
        ]),
        "total_amount": 150.00,
        "tracking_carrier": "DHL Express",
        "tracking_number": "TRK-DHL-1166720",
        "estimated_delivery": "Delivered on Aug 11, 2026",
        "order_date": "2026-08-08 16:45:00",
        "is_cancellable": 0
    },
    {
        "order_id": "ORD-12940",
        "customer_id": "CUST-1003",
        "status": "Cancelled",
        "items_json": json.dumps([
            {"sku": "SKU-TSH-03", "name": "Vintage Crewneck Tee (Washed Olive, M)", "quantity": 1, "price": 38.00}
        ]),
        "total_amount": 38.00,
        "tracking_carrier": "None",
        "tracking_number": "N/A",
        "estimated_delivery": "Cancelled by Customer",
        "order_date": "2026-08-15 08:10:00",
        "is_cancellable": 0
    },
    {
        "order_id": "ORD-78231",
        "customer_id": "CUST-1004",
        "status": "In Transit",
        "items_json": json.dumps([
            {"sku": "SKU-BLZ-15", "name": "Tailored Linen Blazer (Beige, 38R)", "quantity": 1, "price": 165.00}
        ]),
        "total_amount": 165.00,
        "tracking_carrier": "UPS",
        "tracking_number": "TRK-UPS-3378231",
        "estimated_delivery": "In 3 days (Aug 19, 2026)",
        "order_date": "2026-08-14 13:00:00",
        "is_cancellable": 0
    },
    {
        "order_id": "ORD-84910",
        "customer_id": "CUST-1004",
        "status": "Processing",
        "items_json": json.dumps([
            {"sku": "SKU-SNC-01", "name": "Bamboo Crew Socks 3-Pack (Multi)", "quantity": 2, "price": 18.00}
        ]),
        "total_amount": 36.00,
        "tracking_carrier": "USPS",
        "tracking_number": "Pending Dispatch",
        "estimated_delivery": "Aug 21, 2026",
        "order_date": "2026-08-16 11:15:00",
        "is_cancellable": 1
    },
    {
        "order_id": "ORD-22019",
        "customer_id": "CUST-1005",
        "status": "Delivered",
        "items_json": json.dumps([
            {"sku": "SKU-SUN-08", "name": "Polarized Aviator Sunglasses (Gold/Green)", "quantity": 1, "price": 89.00}
        ]),
        "total_amount": 89.00,
        "tracking_carrier": "FedEx",
        "tracking_number": "TRK-FDX-4422019",
        "estimated_delivery": "Delivered on Aug 02, 2026",
        "order_date": "2026-07-28 17:30:00",
        "is_cancellable": 0
    },
    {
        "order_id": "ORD-99182",
        "customer_id": "CUST-1005",
        "status": "In Transit",
        "items_json": json.dumps([
            {"sku": "SKU-SLP-06", "name": "Organic Cotton Sleep Set (Heather Grey, L)", "quantity": 1, "price": 68.00}
        ]),
        "total_amount": 68.00,
        "tracking_carrier": "USPS",
        "tracking_number": "TRK-USPS-5599182",
        "estimated_delivery": "Friday by 8:00 PM",
        "order_date": "2026-08-15 15:20:00",
        "is_cancellable": 0
    }
]

def seed_database(custom_path: Optional[str] = None) -> None:
    """Seed the SQLite database with customers and orders."""
    init_db(custom_path)
    
    with get_db_connection(custom_path) as conn:
        cursor = conn.cursor()
        
        # Seed Customers
        for c in MOCK_CUSTOMERS:
            cursor.execute("""
                INSERT OR REPLACE INTO customers (customer_id, full_name, email, loyalty_tier, shipping_address)
                VALUES (?, ?, ?, ?, ?)
            """, (c["customer_id"], c["full_name"], c["email"], c["loyalty_tier"], c["shipping_address"]))
            
        # Seed Orders
        for o in MOCK_ORDERS:
            cursor.execute("""
                INSERT OR REPLACE INTO orders (
                    order_id, customer_id, status, items_json, total_amount, 
                    tracking_carrier, tracking_number, estimated_delivery, order_date, is_cancellable
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                o["order_id"], o["customer_id"], o["status"], o["items_json"], o["total_amount"],
                o["tracking_carrier"], o["tracking_number"], o["estimated_delivery"], o["order_date"], o["is_cancellable"]
            ))
            
    print(f"Successfully seeded {len(MOCK_CUSTOMERS)} customers and {len(MOCK_ORDERS)} orders into SQLite.")

if __name__ == "__main__":
    seed_database()
