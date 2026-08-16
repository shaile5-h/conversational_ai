"""Core NLP, RAG, Memory, Routing, Sentiment, and LLM Orchestration Modules"""

from src.core.embeddings import get_embedder, EmbeddingManager
TextEmbedder = EmbeddingManager

from src.core.indexer import get_indexer, FAQIndexer
from src.core.rag_engine import get_rag_engine, RAGEngine, RetrievedDoc
from src.core.memory import (
    get_session_manager,
    SessionMemoryManager,
    SessionState,
    Turn,
    reformulate_query
)
from src.core.sentiment import (
    get_sentiment_detector,
    SentimentDetector,
    SentimentResult,
    LABEL_POSITIVE,
    LABEL_NEUTRAL,
    LABEL_FRUSTRATED,
    LABEL_CRITICAL_ANGRY
)
from src.core.prompts import (
    GROUNDED_SYSTEM_INSTRUCTION,
    OUT_OF_SCOPE_REPLY,
    DEFAULT_SUGGESTED_ACTIONS,
    build_grounded_rag_prompt,
    build_onboarding_greeting,
    build_low_confidence_response,
    build_escalation_response
)
from src.core.router import (
    get_intent_router,
    IntentRouter,
    INTENT_GREETING,
    INTENT_FAQ_QUERY,
    INTENT_ORDER_TRACKING,
    INTENT_OUT_OF_SCOPE,
    INTENT_HUMAN_ESCALATION,
    ALL_INTENTS
)
from src.core.llm_client import get_llm_client, GeminiClient, LocalFallbackEngine
from src.core.orchestrator import get_orchestrator, GroundedOrchestrator

__all__ = [
    "get_embedder",
    "EmbeddingManager",
    "TextEmbedder",
    "get_indexer",
    "FAQIndexer",
    "get_rag_engine",
    "RAGEngine",
    "RetrievedDoc",
    "get_session_manager",
    "SessionMemoryManager",
    "SessionState",
    "Turn",
    "reformulate_query",
    "get_sentiment_detector",
    "SentimentDetector",
    "SentimentResult",
    "LABEL_POSITIVE",
    "LABEL_NEUTRAL",
    "LABEL_FRUSTRATED",
    "LABEL_CRITICAL_ANGRY",
    "GROUNDED_SYSTEM_INSTRUCTION",
    "OUT_OF_SCOPE_REPLY",
    "DEFAULT_SUGGESTED_ACTIONS",
    "build_grounded_rag_prompt",
    "build_onboarding_greeting",
    "build_low_confidence_response",
    "build_escalation_response",
    "get_intent_router",
    "IntentRouter",
    "INTENT_GREETING",
    "INTENT_FAQ_QUERY",
    "INTENT_ORDER_TRACKING",
    "INTENT_OUT_OF_SCOPE",
    "INTENT_HUMAN_ESCALATION",
    "ALL_INTENTS",
    "get_llm_client",
    "GeminiClient",
    "LocalFallbackEngine",
    "get_orchestrator",
    "GroundedOrchestrator"
]
