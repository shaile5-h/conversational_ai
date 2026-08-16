import sys
import re
from pathlib import Path
from typing import Tuple, Dict, Any, Optional, List

# Ensure backend directory is in sys.path when script is executed directly
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from src.core.prompts import DEFAULT_SUGGESTED_ACTIONS, OUT_OF_SCOPE_REPLY


# Intent Enum Names
INTENT_GREETING = "GREETING_ONBOARDING"
INTENT_FAQ_QUERY = "FAQ_KNOWLEDGE_QUERY"
INTENT_ORDER_TRACKING = "ORDER_TRACKING"
INTENT_OUT_OF_SCOPE = "OUT_OF_SCOPE"
INTENT_HUMAN_ESCALATION = "HUMAN_ESCALATION"

ALL_INTENTS = [
    INTENT_GREETING,
    INTENT_FAQ_QUERY,
    INTENT_ORDER_TRACKING,
    INTENT_OUT_OF_SCOPE,
    INTENT_HUMAN_ESCALATION,
]


class IntentRouter:
    """
    Intent Router & Guardrails Classifier.
    Routes user inquiries into 5 core intents and extracts relevant entities (such as order IDs).
    """

    def __init__(self):
        # Regex patterns for Out-Of-Scope topics
        self.out_of_scope_patterns = [
            r'\b(write|create|generate|show)\s+(?:me\s+)?(?:a\s+)?(?:python|javascript|c\+\+|java|rust|go|html|css|sql|code|script|function|algorithm|binary search)\b',
            r'\b(python|javascript|typescript|c\+\+|html|css|syntax|regex|binary search|fibonacci|sorting algorithm)\b',
            r'\b(weather|forecast|temperature in|raining in|snowing in)\b',
            r'\b(capital of|president of|prime minister of|who is the king of|who won the (?:world cup|super bowl|election))\b',
            r'\b(calculate|equation|derivative|integral|matrix multiplication|\d+\s*[\+\-\*\/]\s*\d+)\b',
            r'\b(diagnosis|prescribe|medical advice|legal advice|sue|lawsuit advice|who to vote for)\b',
            r'\b(tell me a joke|write a poem|write a song|write an essay|who made you)\b'
        ]

        # Regex patterns for Human Escalation
        self.escalation_patterns = [
            r'\b(talk to (?:a )?human|speak (?:to|with) (?:a )?human|real person|human agent|live agent|human representative|customer service rep|agent please|connect (?:me )?to (?:a )?human|transfer me|supervisor|manager|operator|talk to someone)\b',
            r'\b(i want (?:a )?human|i need (?:a )?human|let me talk to a real person)\b'
        ]

        # Regex patterns for Greetings & Onboarding
        self.greeting_patterns = [
            r'^(hi|hello|hey|howdy|greetings|good morning|good afternoon|good evening|hey there|hi there)\b',
            r'\b(what can you do|what are your capabilities|who are you|how can you help|help me|start|menu|options|how does this work)\b'
        ]

        # Domain policy keywords (if present with a greeting, prioritize FAQ/Order)
        self.policy_keywords = [
            r'\b(return|refund|exchange|shipping|delivery|carrier|tracking|track|order|payment|apple pay|credit card|paypal|coupon|discount|warranty|damaged|cancel)\b'
        ]

        # Order Tracking intention patterns
        self.order_tracking_patterns = [
            r'\b(track (?:my )?order|where is my (?:order|package|delivery|shipment|item)|order status|package status|delivery status|is my order shipped|when will my order arrive|cancel (?:my )?order|order update)\b',
            r'\b(ORD-\d{5})\b'
        ]

    def extract_entities(self, text: str) -> Dict[str, Any]:
        """Extract entities like order IDs, topic keywords from message."""
        entities: Dict[str, Any] = {}
        
        # Order ID Extraction
        match = re.search(r'\bORD-(\d{5})\b|#(\d{5})\b|\border\s+(?:#)?(\d{5})\b', text, re.IGNORECASE)
        if match:
            digits = match.group(1) or match.group(2) or match.group(3)
            if digits:
                entities["order_id"] = f"ORD-{digits}"

        return entities

    def classify(
        self,
        message: str,
        active_order_id: Optional[str] = None
    ) -> Tuple[str, float, Dict[str, Any]]:
        """
        Classify input message into one of the 5 intents.
        Returns: (intent_name, confidence_score, extracted_entities)
        """
        text = message.strip()
        entities = self.extract_entities(text)
        
        if not entities.get("order_id") and active_order_id:
            entities["active_order_id"] = active_order_id

        # 1. Check for Explicit Human Escalation
        for pat in self.escalation_patterns:
            if re.search(pat, text, re.IGNORECASE):
                return INTENT_HUMAN_ESCALATION, 0.98, entities

        # 2. Check for Out-of-Scope non-ecommerce queries
        for pat in self.out_of_scope_patterns:
            if re.search(pat, text, re.IGNORECASE):
                return INTENT_OUT_OF_SCOPE, 0.95, entities

        # 3. Check for Greetings & Onboarding (ensure no specific policy inquiry is attached)
        has_greeting = any(re.search(pat, text, re.IGNORECASE) for pat in self.greeting_patterns)
        has_policy_kw = any(re.search(pat, text, re.IGNORECASE) for pat in self.policy_keywords)

        if has_greeting and not has_policy_kw:
            return INTENT_GREETING, 0.99, entities

        # 4. Check for Order Tracking Intent
        for pat in self.order_tracking_patterns:
            if re.search(pat, text, re.IGNORECASE):
                return INTENT_ORDER_TRACKING, 0.92, entities

        if "order_id" in entities and any(w in text.lower() for w in ["where", "track", "status", "status of", "arrive", "shipped", "delivery", "cancel"]):
            return INTENT_ORDER_TRACKING, 0.95, entities

        # 5. Default to FAQ Domain Knowledge Query
        return INTENT_FAQ_QUERY, 0.85, entities

    def get_suggested_actions(
        self,
        intent: str,
        entities: Optional[Dict[str, Any]] = None
    ) -> List[str]:
        """Provide contextual quick-action suggestion pills."""
        entities = entities or {}
        order_id = entities.get("order_id") or entities.get("active_order_id")

        if intent == INTENT_GREETING:
            return DEFAULT_SUGGESTED_ACTIONS

        if intent == INTENT_ORDER_TRACKING:
            if order_id:
                return [
                    f"📦 Status of {order_id}",
                    f"🚫 Cancel {order_id}",
                    "🚚 Shipping Policies",
                    "👤 Speak with Agent"
                ]
            return [
                "📦 Track Order #ORD-48201",
                "🚚 Shipping Estimates",
                "👤 Speak with Agent"
            ]

        if intent == INTENT_OUT_OF_SCOPE:
            return [
                "📦 Track My Order",
                "🔄 Return an Item",
                "💳 Payment Options",
                "👤 Contact Human Support"
            ]

        if intent == INTENT_HUMAN_ESCALATION:
            return [
                "🎫 View Ticket Status",
                "💬 Continue with AI",
                "📦 Order Inquiries"
            ]

        # Default for FAQ Knowledge Query
        return [
            "🔄 Return Window Policy",
            "💳 Payment Methods",
            "📦 Track Another Order",
            "👤 Speak with Human Agent"
        ]


_router_instance: Optional[IntentRouter] = None

def get_intent_router() -> IntentRouter:
    """Singleton getter for IntentRouter instance."""
    global _router_instance
    if _router_instance is None:
        _router_instance = IntentRouter()
    return _router_instance
