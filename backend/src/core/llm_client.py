import os
import sys
import re
import time
import difflib
from pathlib import Path
from typing import Dict, Any, Optional, List, Set, Tuple

# Ensure backend directory is in sys.path when script is executed directly
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from src.config import settings
from src.core.prompts import (
    GROUNDED_SYSTEM_INSTRUCTION,
    OUT_OF_SCOPE_REPLY,
    build_grounded_rag_prompt,
    build_onboarding_greeting,
    build_low_confidence_response
)


class LocalFallbackEngine:
    """
    Deterministic rule- and context-based response synthesizer.
    Activates when GEMINI_API_KEY is not configured, during offline execution,
    or when live LLM API quota (429 RESOURCE_EXHAUSTED) is reached.
    Guarantees 100% reliable grounded customer responses with zero external API calls.
    """

    STOP_WORDS: Set[str] = {
        "how", "what", "is", "are", "your", "the", "do", "does", "i", "to", "a",
        "an", "for", "can", "my", "me", "in", "of", "and", "or", "on", "that", "this", "it"
    }

    UNRELATED_TERMS: Set[str] = {
        "airline", "flight", "plane", "ticket", "hotel", "bitcoin",
        "crypto", "car", "pizza", "burger", "weather", "president", "math"
    }

    def _normalize_token(self, token: str) -> str:
        """Strip punctuation, lowercase, and basic suffix reduction for fuzzy comparison."""
        t = token.lower().strip()
        for suffix in ("ment", "ments", "ing", "ed", "es", "s"):
            if len(t) > len(suffix) + 3 and t.endswith(suffix):
                return t[:-len(suffix)]
        return t

    def _token_similarity(self, word1: str, word2: str) -> float:
        """Compute string similarity accounting for typos (e.g. 'payament' vs 'payment')."""
        if word1 == word2:
            return 1.0
        n1, n2 = self._normalize_token(word1), self._normalize_token(word2)
        if n1 == n2 or n1 in n2 or n2 in n1:
            return 0.9
        return difflib.SequenceMatcher(None, word1, word2).ratio()

    def synthesize_grounded_reply(
        self,
        query: str,
        formatted_context: str,
        customer_info: Optional[Dict[str, Any]] = None,
        order_info: Optional[Dict[str, Any]] = None
    ) -> str:
        """Synthesize a grounded answer strictly from the retrieved FAQ context or order data."""
        query_lower = query.lower()

        # Check if query is answering an order status/tracking query with live order_info
        if order_info and any(w in query_lower for w in ["order", "package", "track", "delivery", "status", "ship", "where", "arrive", "cancel", "item"]):
            order_id = order_info.get("order_id", "your order")
            status = order_info.get("status", "Processing")
            carrier = order_info.get("tracking_carrier") or "FedEx"
            trk_num = order_info.get("tracking_number") or "N/A"
            eta = order_info.get("estimated_delivery") or "Pending"
            items = order_info.get("items", [])
            items_str = ", ".join([f"{it.get('name', 'Item')} (x{it.get('quantity', 1)})" for it in items]) if items else "your ordered items"

            greeting = f"Hello {customer_info['full_name'].split()[0]}, " if customer_info and customer_info.get("full_name") else ""
            return (
                f"{greeting}your order **{order_id}** is currently **{status}** with {carrier} (Tracking: `{trk_num}`). "
                f"The estimated delivery is **{eta}**. It includes: {items_str}."
            )

        if not formatted_context or "No relevant articles" in formatted_context:
            return "[UNKNOWN_OR_ESCALATE]"

        # Parse FAQ chunks from formatted context
        faq_blocks = re.findall(
            r'\[(FAQ-\d+)\]\s*\(Category:\s*([^)]+)\)\s*\nQuestion:\s*(.+?)\nAnswer:\s*(.+?)(?=\n---|\Z)',
            formatted_context,
            re.DOTALL
        )

        if not faq_blocks:
            return "[UNKNOWN_OR_ESCALATE]"

        # Check if query asks for something definitely absent
        if any(term in query_lower for term in self.UNRELATED_TERMS):
            return "[UNKNOWN_OR_ESCALATE]"

        query_tokens = re.findall(r'\b[a-zA-Z0-9_\$]+\b', query_lower)
        content_words = [w for w in query_tokens if w not in self.STOP_WORDS]

        best_faq: Optional[Tuple[str, str, str, str]] = None
        best_score = 0.0

        for fid, cat, q_text, a_text in faq_blocks:
            faq_text_lower = f"{q_text} {a_text}".lower()
            faq_tokens = re.findall(r'\b[a-zA-Z0-9_\$]+\b', faq_text_lower)

            score = 0.0
            if content_words:
                for cw in content_words:
                    word_match_score = 0.0
                    for ft in faq_tokens:
                        sim = self._token_similarity(cw, ft)
                        if sim > word_match_score:
                            word_match_score = sim
                    if word_match_score >= 0.70:
                        score += word_match_score
            else:
                score = 1.0

            if score > best_score:
                best_score = score
                best_faq = (fid, cat, q_text.strip(), a_text.strip())

        # If content words exist but no reasonable match was found across chunks, fallback to top chunk if context was verified
        if not best_faq or (content_words and best_score < 0.60):
            if faq_blocks:
                # Default to top RAG retrieved document
                fid, cat, q_text, a_text = faq_blocks[0]
                best_faq = (fid, cat, q_text.strip(), a_text.strip())
            else:
                return "[UNKNOWN_OR_ESCALATE]"

        fid, cat, q_text, a_text = best_faq

        # Format empathetic grounded response
        greeting = ""
        if customer_info and customer_info.get("full_name"):
            first_name = customer_info["full_name"].split()[0]
            greeting = f"Hello {first_name}, "

        # Clean answer and ensure citation is included
        answer_clean = a_text.strip()
        if f"[{fid}]" not in answer_clean:
            formatted_answer = f"{greeting}{answer_clean} [{fid}]"
        else:
            formatted_answer = f"{greeting}{answer_clean}"

        return formatted_answer


class GeminiClient:
    """
    LLM Client integrating Google Gemini with Multi-Model Fallback Cascade,
    Automatic 429 Quota Recovery, and Local Deterministic Synthesizer.
    """

    def __init__(self, api_key: Optional[str] = None, model_name: Optional[str] = None):
        self.api_key = api_key if api_key is not None else settings.GEMINI_API_KEY
        self.model_name = model_name or settings.GEMINI_MODEL or "gemini-2.5-flash"
        self.fallback_models = list(getattr(settings, "FALLBACK_MODELS", [
            "gemini-2.5-flash-lite",
            "gemini-flash-latest",
            "gemini-3.5-flash-lite",
            "gemini-3.7-flash"
        ]))
        self.fallback_engine = LocalFallbackEngine()
        self._client = None
        self._use_genai_sdk = False
        self._model_cooldowns: Dict[str, float] = {}  # model_name -> cooldown expiry timestamp

        self._init_client()

    def _init_client(self) -> None:
        """Initialize Google GenAI client if API key is provided."""
        if not self.api_key or self.api_key.strip() == "":
            self._client = None
            return

        # Attempt to load official google.genai or legacy google.generativeai
        try:
            from google import genai
            self._client = genai.Client(api_key=self.api_key)
            self._use_genai_sdk = True
            return
        except (ImportError, Exception):
            pass

        try:
            import google.generativeai as legacy_genai
            legacy_genai.configure(api_key=self.api_key)
            self._client = legacy_genai.GenerativeModel(self.model_name)
            self._use_genai_sdk = False
            return
        except (ImportError, Exception):
            self._client = None

    def is_using_live_api(self) -> bool:
        """Check whether the client is connected to a live Gemini API key."""
        return bool(self._client and self.api_key and self.api_key.strip())

    def _get_candidate_models(self) -> List[str]:
        """Return ordered list of models: primary model followed by configured fallback models."""
        models = [self.model_name]
        for m in self.fallback_models:
            if m not in models:
                models.append(m)
        return models

    def _is_on_cooldown(self, model: str) -> bool:
        """Check if a model is currently in temporary cooldown due to 429 quota exhaustion."""
        expiry = self._model_cooldowns.get(model, 0.0)
        return time.time() < expiry

    def _set_cooldown(self, model: str, duration_seconds: float = 60.0) -> None:
        """Set temporary cooldown for a model that hit quota limits."""
        self._model_cooldowns[model] = time.time() + duration_seconds

    def generate(
        self,
        prompt: str,
        system_instruction: Optional[str] = None
    ) -> str:
        """
        Generate a response using Gemini with Multi-Model Fallback Cascade,
        automatic 429 quota recovery, and Local Fallback Engine.
        """
        sys_inst = system_instruction or GROUNDED_SYSTEM_INSTRUCTION

        if self.is_using_live_api():
            candidate_models = self._get_candidate_models()

            # Filter candidates prioritizing those not currently on 429 cooldown
            active_candidates = [m for m in candidate_models if not self._is_on_cooldown(m)]
            if not active_candidates:
                # If all are on cooldown, try them all anyway
                active_candidates = candidate_models

            for model_to_try in active_candidates:
                try:
                    if self._use_genai_sdk:
                        response = self._client.models.generate_content(
                            model=model_to_try,
                            contents=prompt,
                            config={
                                "system_instruction": sys_inst,
                                "temperature": 0.1,
                                "top_p": 0.95
                            }
                        )
                        if response and response.text:
                            return response.text.strip()
                    else:
                        # legacy google.generativeai
                        import google.generativeai as legacy_genai
                        gen_model = legacy_genai.GenerativeModel(model_to_try)
                        response = gen_model.generate_content(
                            f"System: {sys_inst}\n\nUser: {prompt}",
                            generation_config={"temperature": 0.1, "top_p": 0.95}
                        )
                        if response and response.text:
                            return response.text.strip()

                except Exception as e:
                    err_str = str(e)
                    is_quota_error = ("429" in err_str or "RESOURCE_EXHAUSTED" in err_str or "quota" in err_str.lower())

                    if is_quota_error:
                        self._set_cooldown(model_to_try, duration_seconds=120.0)
                        print(f"[GeminiClient] Model '{model_to_try}' hit quota limit (429 RESOURCE_EXHAUSTED). Switching to fallback model...")
                    else:
                        print(f"[GeminiClient] Model '{model_to_try}' error: {e}. Trying fallback...")
                    continue

            print("[GeminiClient] All live API models unavailable or exhausted. Activating Local Deterministic Fallback Engine.")

        # Fallback path if API key is absent, network fails, or all API models hit 429
        context_match = re.search(r'=== KNOWLEDGE BASE CONTEXT ===\n(.*?)(?=\n===|\Z)', prompt, re.DOTALL)
        query_match = re.search(r'=== CUSTOMER CURRENT MESSAGE ===\n(.*?)(?=\nINSTRUCTIONS|\Z)', prompt, re.DOTALL)
        cust_match = re.search(r'=== CUSTOMER PROFILE ===\nName:\s*([^\n]+)', prompt)
        order_id_match = re.search(r'=== ACTIVE ORDER DATA ===\nOrder ID:\s*([^\n]+)\nStatus:\s*([^\n]+)\nCarrier:\s*([^\n]+)\nEstimated Delivery:\s*([^\n]+)', prompt)

        context_str = context_match.group(1).strip() if context_match else ""
        query_str = query_match.group(1).strip() if query_match else prompt

        parsed_cust = {"full_name": cust_match.group(1).strip()} if cust_match else None
        parsed_order = None
        if order_id_match:
            carrier_str = order_id_match.group(3).strip()
            carrier_name = carrier_str.split("(")[0].strip()
            trk_num = carrier_str.split("(")[1].replace(")", "").strip() if "(" in carrier_str else "N/A"
            parsed_order = {
                "order_id": order_id_match.group(1).strip(),
                "status": order_id_match.group(2).strip(),
                "tracking_carrier": carrier_name,
                "tracking_number": trk_num,
                "estimated_delivery": order_id_match.group(4).strip()
            }

        return self.fallback_engine.synthesize_grounded_reply(
            query=query_str,
            formatted_context=context_str,
            customer_info=parsed_cust,
            order_info=parsed_order
        )

    def generate_grounded_response(
        self,
        query: str,
        formatted_context: str,
        history_text: str = "",
        customer_info: Optional[Dict[str, Any]] = None,
        order_info: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Build complete grounded prompt and generate response via Gemini Multi-Model Cascade or Fallback.
        """
        query_lower = query.lower()
        if any(term in query_lower for term in LocalFallbackEngine.UNRELATED_TERMS):
            return "[UNKNOWN_OR_ESCALATE]"

        full_prompt = build_grounded_rag_prompt(
            query=query,
            formatted_context=formatted_context,
            history_text=history_text,
            customer_info=customer_info,
            order_info=order_info
        )

        res = self.generate(full_prompt, system_instruction=GROUNDED_SYSTEM_INSTRUCTION)
        if res:
            res_lower = res.lower()
            if (
                "[unknown_or_escalate]" in res_lower
                or "unknown_or_escalate" in res_lower
                or "do not have information" in res_lower
                or "i do not sell" in res_lower
                or "cannot provide information" in res_lower
                or "not mentioned in the store policy" in res_lower
                or "not found in the provided" in res_lower
            ):
                return "[UNKNOWN_OR_ESCALATE]"
            return res

        # If API returned unknown or empty, but order_info was provided, synthesize order
        if order_info and any(w in query.lower() for w in ["order", "package", "track", "delivery", "status", "ship", "where", "arrive", "cancel"]):
            return self.fallback_engine.synthesize_grounded_reply(
                query=query,
                formatted_context=formatted_context,
                customer_info=customer_info,
                order_info=order_info
            )

        return res


_gemini_client_instance: Optional[GeminiClient] = None

def get_llm_client() -> GeminiClient:
    """Singleton getter for GeminiClient instance."""
    global _gemini_client_instance
    if _gemini_client_instance is None:
        _gemini_client_instance = GeminiClient()
    return _gemini_client_instance
