import sys
from pathlib import Path
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field

# Ensure backend directory is in sys.path when script is executed directly
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from src.config import settings
from src.core.indexer import get_indexer, FAQIndexer


class RetrievedDoc(BaseModel):
    """Structured representation of a retrieved FAQ document."""
    id: str = Field(..., description="Unique FAQ identifier e.g. FAQ-001")
    category: str = Field(..., description="FAQ Category e.g. Shipping & Delivery")
    question: str = Field(..., description="Original FAQ question")
    answer: str = Field(..., description="Approved FAQ answer text")
    confidence_score: float = Field(..., description="Cosine similarity score from dense index")
    rrf_score: float = Field(..., description="Reciprocal Rank Fusion score")
    is_confident: bool = Field(..., description="Whether confidence exceeds SIMILARITY_THRESHOLD")
    retrieval_type: str = Field(default="hybrid", description="Retrieval source: hybrid, dense, or bm25")


class RAGEngine:
    """
    Hybrid RAG Engine combining Dense Vector Retrieval (FAISS) and Sparse Keyword Search (BM25)
    via Reciprocal Rank Fusion (RRF) with confidence threshold gating.
    """

    def __init__(self, indexer: Optional[FAQIndexer] = None):
        self.indexer = indexer or get_indexer()
        self.default_threshold = settings.SIMILARITY_THRESHOLD
        self.default_top_k = settings.TOP_K_RESULTS

    def retrieve(
        self,
        query: str,
        top_k: Optional[int] = None,
        threshold: Optional[float] = None
    ) -> List[RetrievedDoc]:
        """
        Execute hybrid search over FAQ knowledge base and return ranked RetrievedDoc objects.
        """
        k = top_k if top_k is not None else self.default_top_k
        thresh = threshold if threshold is not None else self.default_threshold

        raw_results = self.indexer.search_hybrid(query=query, top_k=k, threshold=thresh)

        retrieved_docs: List[RetrievedDoc] = []
        for item in raw_results:
            conf_score = float(item.get("confidence_score", 0.0))
            is_conf = bool(conf_score >= thresh)
            doc = RetrievedDoc(
                id=item["id"],
                category=item.get("category", "General"),
                question=item.get("question", ""),
                answer=item.get("answer", ""),
                confidence_score=conf_score,
                rrf_score=float(item.get("rrf_score", 0.0)),
                is_confident=is_conf,
                retrieval_type=item.get("retrieval_type", "hybrid")
            )
            retrieved_docs.append(doc)

        return retrieved_docs

    def retrieve_context(
        self,
        query: str,
        top_k: Optional[int] = None,
        threshold: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Retrieve relevant FAQ documents and construct structured context for prompt injection.
        """
        docs = self.retrieve(query=query, top_k=top_k, threshold=threshold)

        if not docs:
            return {
                "docs": [],
                "formatted_context": "No relevant Knowledge Base articles found.",
                "is_confident": False,
                "top_score": 0.0,
                "sources": []
            }

        top_score = docs[0].confidence_score
        is_confident = docs[0].is_confident

        # Format context for LLM prompt injection
        context_blocks = []
        sources = []
        for doc in docs:
            context_blocks.append(
                f"[{doc.id}] (Category: {doc.category})\n"
                f"Question: {doc.question}\n"
                f"Answer: {doc.answer}\n"
            )
            sources.append({
                "id": doc.id,
                "category": doc.category,
                "question": doc.question,
                "confidence_score": doc.confidence_score,
                "is_confident": doc.is_confident
            })

        formatted_context = "\n---\n".join(context_blocks)

        return {
            "docs": docs,
            "formatted_context": formatted_context,
            "is_confident": is_confident,
            "top_score": top_score,
            "sources": sources
        }


_rag_engine_instance: Optional[RAGEngine] = None

def get_rag_engine() -> RAGEngine:
    """Singleton getter for RAGEngine instance."""
    global _rag_engine_instance
    if _rag_engine_instance is None:
        _rag_engine_instance = RAGEngine()
    return _rag_engine_instance
