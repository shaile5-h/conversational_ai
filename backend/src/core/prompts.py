import sys
from pathlib import Path
from typing import Dict, Any, Optional, List

# Ensure backend directory is in sys.path when script is executed directly
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

# Grounded System Prompt enforcing strict factual boundaries and anti-hallucination rules
GROUNDED_SYSTEM_INSTRUCTION = """You are an intelligent, empathetic, and professional E-Commerce Customer Support AI Assistant.

STRICT GROUNDING RULES:
1. Answer the customer's inquiry ONLY using the factual information provided in the "KNOWLEDGE BASE CONTEXT" or "CUSTOMER & ORDER DATA" sections below.
2. If the answer is NOT explicitly present or directly deducible from the provided context, you MUST output strictly: [UNKNOWN_OR_ESCALATE]
3. Always cite the relevant FAQ Policy ID in square brackets (e.g., [FAQ-001], [FAQ-024]) when referencing specific policies or guidelines.
4. Maintain a warm, polite, and helpful customer support tone.
5. ZERO-TOLERANCE FOR HALLUCINATION: Never fabricate discounts, return windows, delivery guarantees, or fake tracking numbers. If unsure, output [UNKNOWN_OR_ESCALATE].
6. Do NOT answer out-of-scope questions (e.g., programming, math, world trivia, weather, politics).
"""

OUT_OF_SCOPE_REPLY = (
    "I am your dedicated E-Commerce Customer Support Assistant! I can help you track orders, "
    "explain shipping & delivery policies, process returns & refunds, check payment options, "
    "and assist with your account.\n\n"
    "I'm unable to assist with topics outside our shopping platform (such as general programming, "
    "math, or trivia). How can I assist you with your order or shopping today?"
)

DEFAULT_SUGGESTED_ACTIONS = [
    "📦 Track Order #ORD-48201",
    "🔄 Return & Refund Policy",
    "🚚 Shipping Times & Costs",
    "💳 Payment Methods",
    "👤 Speak with Human Agent"
]


def build_grounded_rag_prompt(
    query: str,
    formatted_context: str,
    history_text: str = "",
    customer_info: Optional[Dict[str, Any]] = None,
    order_info: Optional[Dict[str, Any]] = None
) -> str:
    """
    Construct a complete grounded LLM prompt containing context, customer state, history, and the user query.
    """
    parts = []

    # 1. Customer Context
    if customer_info:
        parts.append(
            "=== CUSTOMER PROFILE ===\n"
            f"Name: {customer_info.get('full_name', 'Valued Customer')}\n"
            f"Loyalty Tier: {customer_info.get('loyalty_tier', 'Bronze')}\n"
            f"Customer ID: {customer_info.get('customer_id', 'N/A')}\n"
        )

    # 2. Order Context
    if order_info:
        parts.append(
            "=== ACTIVE ORDER DATA ===\n"
            f"Order ID: {order_info.get('order_id', 'N/A')}\n"
            f"Status: {order_info.get('status', 'N/A')}\n"
            f"Carrier: {order_info.get('tracking_carrier', 'N/A')} ({order_info.get('tracking_number', 'N/A')})\n"
            f"Estimated Delivery: {order_info.get('estimated_delivery', 'N/A')}\n"
            f"Total: ${order_info.get('total_amount', 0.0):.2f}\n"
        )

    # 3. Knowledge Base Context
    parts.append(
        "=== KNOWLEDGE BASE CONTEXT ===\n"
        f"{formatted_context if formatted_context.strip() else 'No relevant articles available.'}\n"
    )

    # 4. Recent Conversation History
    if history_text and history_text.strip():
        parts.append(
            "=== RECENT CONVERSATION HISTORY ===\n"
            f"{history_text}\n"
        )

    # 5. User Query & Task
    parts.append(
        "=== CUSTOMER CURRENT MESSAGE ===\n"
        f"{query}\n\n"
        "INSTRUCTIONS:\n"
        "- Formulate a helpful, grounded response referencing [FAQ-xxx] IDs where applicable.\n"
        "- If the answer cannot be verified from the context above, reply with strictly: [UNKNOWN_OR_ESCALATE]"
    )

    return "\n".join(parts)


def build_onboarding_greeting(customer_name: Optional[str] = None) -> Dict[str, Any]:
    """Generate dynamic onboarding greeting with quick action pills."""
    name_str = f", {customer_name}" if customer_name else ""
    reply = (
        f"Hello{name_str}! 👋 Welcome to Customer Support. I'm your AI shopping assistant.\n\n"
        "I can help you check your order status, assist with returns & refunds, explain our shipping "
        "rates, guide you on warranty coverage, or connect you with a live specialist.\n\n"
        "How can I help you today?"
    )
    return {
        "reply": reply,
        "suggested_actions": DEFAULT_SUGGESTED_ACTIONS
    }


def build_low_confidence_response() -> str:
    """Generate response when RAG retrieval confidence is below threshold."""
    return (
        "I want to make sure I give you accurate information, but I couldn't find a definitive answer "
        "in our store policies regarding your inquiry.\n\n"
        "Would you like me to connect you with a live human support specialist to assist you further?"
    )


def build_escalation_response(ticket_id: str, reason: Optional[str] = None) -> str:
    """Generate response for customer support escalation handoff."""
    reason_str = f" regarding '{reason}'" if reason else ""
    return (
        f"I have created an escalation ticket **#{ticket_id}**{reason_str} for you.\n\n"
        "A live customer support specialist has been notified and will join this session shortly. "
        "Thank you for your patience!"
    )
