import sys
import json
import re
import os
from pathlib import Path

# Ensure backend directory is in sys.path when script is executed directly
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from typing import List, Dict, Any, Tuple, Optional
import numpy as np
from src.config import settings
from src.core.embeddings import get_embedder

try:
    import faiss
except ImportError:
    faiss = None

try:
    from rank_bm25 import BM25Okapi
except ImportError:
    BM25Okapi = None

class FAQIndexer:
    def __init__(self):
        self.faiss_index = None
        self.bm25_index = None
        self.corpus_metadata: List[Dict[str, Any]] = []
        self.tokenized_corpus: List[List[str]] = []
        self.embedder = get_embedder()

    def tokenize(self, text: str) -> List[str]:
        """Simple alphanumeric tokenizer for BM25."""
        return re.findall(r'\b[a-zA-Z0-9_\-\$]+\b', text.lower())

    def build_indices(
        self,
        cleaned_faqs_path: Optional[str] = None,
        faiss_out_path: Optional[str] = None,
        metadata_out_path: Optional[str] = None
    ) -> Tuple[int, int]:
        """Build FAISS dense vector index and BM25 index from cleaned FAQs."""
        cleaned_path = cleaned_faqs_path or settings.CLEANED_FAQS_PATH
        faiss_path = faiss_out_path or settings.FAISS_INDEX_PATH
        meta_path = metadata_out_path or settings.INDEX_METADATA_PATH

        if not Path(cleaned_path).exists():
            raise FileNotFoundError(f"Cleaned FAQs file not found: {cleaned_path}")

        with open(cleaned_path, "r", encoding="utf-8") as f:
            faqs = json.load(f)

        self.corpus_metadata = faqs

        # Prepare text passages for dense and sparse indexing
        # Combine question, synthetic queries and answer for rich semantic matching
        passages = []
        tokenized_docs = []
        for faq in faqs:
            combined_text = f"{faq['question']}. {' '.join(faq.get('synthetic_queries', []))}. {faq['answer']}"
            passages.append(combined_text)
            tokenized_docs.append(self.tokenize(combined_text))

        self.tokenized_corpus = tokenized_docs

        # 1. Build Dense FAISS Index
        embeddings = self.embedder.encode(passages, normalize_embeddings=True)
        dimension = embeddings.shape[1]

        if faiss is not None:
            self.faiss_index = faiss.IndexFlatIP(dimension)
            self.faiss_index.add(embeddings)
            
            # Save FAISS index
            Path(faiss_path).parent.mkdir(parents=True, exist_ok=True)
            faiss.write_index(self.faiss_index, faiss_path)
        else:
            print("Warning: FAISS not installed. Running in memory-only mode.")
            self.faiss_index = None

        # 2. Build BM25 Index
        if BM25Okapi is not None:
            self.bm25_index = BM25Okapi(self.tokenized_corpus)
        else:
            print("Warning: rank_bm25 not installed.")
            self.bm25_index = None

        # 3. Save Metadata
        Path(meta_path).parent.mkdir(parents=True, exist_ok=True)
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump({
                "count": len(self.corpus_metadata),
                "dimension": dimension,
                "items": self.corpus_metadata
            }, f, indent=2, ensure_ascii=False)

        print(f"Successfully indexed {len(faqs)} FAQs into FAISS and BM25.")
        return len(faqs), dimension

    def load_indices(
        self,
        faiss_path: Optional[str] = None,
        metadata_path: Optional[str] = None
    ) -> bool:
        """Load pre-built indices from disk."""
        faiss_file = faiss_path or settings.FAISS_INDEX_PATH
        meta_file = metadata_path or settings.INDEX_METADATA_PATH

        if not Path(meta_file).exists():
            return False

        with open(meta_file, "r", encoding="utf-8") as f:
            meta_data = json.load(f)
            self.corpus_metadata = meta_data.get("items", [])

        # Reconstruct tokenized corpus for BM25
        tokenized_docs = []
        for faq in self.corpus_metadata:
            combined_text = f"{faq['question']}. {' '.join(faq.get('synthetic_queries', []))}. {faq['answer']}"
            tokenized_docs.append(self.tokenize(combined_text))
        self.tokenized_corpus = tokenized_docs

        if BM25Okapi is not None:
            self.bm25_index = BM25Okapi(self.tokenized_corpus)

        if faiss is not None and Path(faiss_file).exists():
            self.faiss_index = faiss.read_index(faiss_file)
            return True
            
        return False

    def search_dense(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """Dense semantic search using FAISS."""
        if self.faiss_index is None:
            return []
            
        query_vec = self.embedder.encode_query(query).reshape(1, -1)
        distances, indices = self.faiss_index.search(query_vec, min(top_k, len(self.corpus_metadata)))
        
        results = []
        for dist, idx in zip(distances[0], indices[0]):
            if idx >= 0 and idx < len(self.corpus_metadata):
                item = dict(self.corpus_metadata[idx])
                item["score"] = float(dist)
                item["retrieval_type"] = "dense"
                results.append(item)
        return results

    def search_bm25(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """Sparse keyword search using BM25."""
        if self.bm25_index is None:
            return []
            
        tokenized_query = self.tokenize(query)
        if not tokenized_query:
            return []
            
        scores = self.bm25_index.get_scores(tokenized_query)
        top_indices = np.argsort(scores)[::-1][:top_k]
        
        results = []
        max_score = max(scores) if len(scores) > 0 and max(scores) > 0 else 1.0
        for idx in top_indices:
            raw_score = scores[idx]
            if raw_score > 0:
                item = dict(self.corpus_metadata[idx])
                item["score"] = float(raw_score / max_score)
                item["retrieval_type"] = "bm25"
                results.append(item)
        return results

    def search_hybrid(
        self,
        query: str,
        top_k: int = 3,
        threshold: Optional[float] = None
    ) -> List[Dict[str, Any]]:
        """
        Hybrid search combining Dense FAISS + Sparse BM25 via Reciprocal Rank Fusion (RRF).
        """
        sim_threshold = threshold if threshold is not None else settings.SIMILARITY_THRESHOLD
        
        # If indices not loaded, attempt load or build
        if not self.corpus_metadata:
            if not self.load_indices():
                self.build_indices()

        dense_results = self.search_dense(query, top_k=10)
        bm25_results = self.search_bm25(query, top_k=10)

        # RRF Scoring: RRF(d) = sum(1 / (60 + rank))
        rrf_scores: Dict[str, float] = {}
        faq_by_id: Dict[str, Dict[str, Any]] = {}
        dense_scores: Dict[str, float] = {}
        bm25_scores: Dict[str, float] = {}

        for rank, item in enumerate(dense_results, start=1):
            fid = item["id"]
            rrf_scores[fid] = rrf_scores.get(fid, 0.0) + (1.0 / (60.0 + rank))
            faq_by_id[fid] = item
            dense_scores[fid] = item["score"]

        for rank, item in enumerate(bm25_results, start=1):
            fid = item["id"]
            rrf_scores[fid] = rrf_scores.get(fid, 0.0) + (1.0 / (60.0 + rank))
            bm25_scores[fid] = item.get("score", 0.0)
            if fid not in faq_by_id:
                faq_by_id[fid] = item

        # Sort by combined RRF score
        sorted_fids = sorted(rrf_scores.keys(), key=lambda x: rrf_scores[x], reverse=True)
        
        ranked_results = []
        for fid in sorted_fids[:top_k]:
            item = dict(faq_by_id[fid])
            d_score = dense_scores.get(fid, 0.0)
            b_score = bm25_scores.get(fid, 0.0)
            rrf_val = rrf_scores[fid]

            # High confidence if:
            # 1. Direct dense cosine similarity >= sim_threshold
            # 2. Both dense and BM25 agree (rrf_val >= 0.025 and d_score >= 0.45)
            # 3. Dense score >= 0.50 and strong BM25 match (b_score >= 0.60)
            is_conf = (
                d_score >= sim_threshold or
                (rrf_val >= 0.025 and d_score >= 0.45) or
                (d_score >= 0.50 and b_score >= 0.60)
            )
            final_conf = max(d_score, 0.70 if (is_conf and d_score < sim_threshold) else d_score)
            
            item["confidence_score"] = float(final_conf)
            item["rrf_score"] = float(rrf_val)
            item["is_confident"] = bool(is_conf)
            ranked_results.append(item)

        return ranked_results

_indexer_instance = None

def get_indexer() -> FAQIndexer:
    global _indexer_instance
    if _indexer_instance is None:
        _indexer_instance = FAQIndexer()
    return _indexer_instance
