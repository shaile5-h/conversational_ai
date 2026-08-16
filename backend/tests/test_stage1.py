import os
import json
import pytest
import numpy as np
from pathlib import Path

from src.config import settings
from src.core.data_cleaner import process_raw_faqs, clean_text, extract_keywords, generate_synthetic_queries
from src.core.embeddings import get_embedder
from src.core.indexer import get_indexer, FAQIndexer
from src.database.db import init_db, get_db_connection
from src.database.seed_data import seed_database, MOCK_CUSTOMERS, MOCK_ORDERS

def test_raw_faqs_structure():
    """Verify data/raw/faqs.json exists and has at least 75 valid items."""
    raw_path = Path(settings.RAW_FAQS_PATH)
    assert raw_path.exists(), f"Raw FAQs file not found at {raw_path}"
    
    with open(raw_path, "r", encoding="utf-8") as f:
        faqs = json.load(f)
        
    assert isinstance(faqs, list)
    assert len(faqs) >= 75, f"Expected at least 75 FAQs, found {len(faqs)}"
    
    categories = set()
    for item in faqs:
        assert "question" in item and len(item["question"].strip()) > 0
        assert "answer" in item and len(item["answer"].strip()) > 0
        assert "category" in item and len(item["category"].strip()) > 0
        categories.add(item["category"])
        
    # Verify core categories are represented
    assert "Shipping & Delivery" in categories
    assert "Returns & Refunds" in categories
    assert "Payments & Billing" in categories
    assert "Product Info & Sizing" in categories
    assert "Account & Security" in categories
    assert "Customer Support & Escalation" in categories

def test_data_cleaner_pipeline(tmp_path):
    """Test data cleaning and enrichment pipeline."""
    cleaned = process_raw_faqs(settings.RAW_FAQS_PATH, settings.CLEANED_FAQS_PATH)
    assert len(cleaned) >= 75
    
    first_item = cleaned[0]
    assert first_item["id"] == "FAQ-001"
    assert "question" in first_item
    assert "answer" in first_item
    assert "keywords" in first_item and isinstance(first_item["keywords"], list)
    assert "synthetic_queries" in first_item and isinstance(first_item["synthetic_queries"], list)
    assert "search_document" in first_item

def test_embeddings_generation():
    """Test dense embedding generation with SentenceTransformer/fallback."""
    embedder = get_embedder()
    test_texts = ["How do I track my order?", "What is your refund policy?"]
    
    vectors = embedder.encode(test_texts, normalize_embeddings=True)
    assert isinstance(vectors, np.ndarray)
    assert vectors.shape[0] == 2
    assert vectors.shape[1] == 384  # all-MiniLM-L6-v2 dimension
    
    # Check normalization (norm ≈ 1.0)
    for i in range(2):
        norm = np.linalg.norm(vectors[i])
        assert np.isclose(norm, 1.0, atol=1e-3)

def test_faiss_and_bm25_indexing():
    """Test building and querying FAISS and BM25 indices."""
    indexer = get_indexer()
    count, dim = indexer.build_indices()
    
    assert count >= 75
    assert dim == 384
    assert Path(settings.FAISS_INDEX_PATH).exists()
    assert Path(settings.INDEX_METADATA_PATH).exists()
    
    # Test Dense Search
    dense_res = indexer.search_dense("How do I return a shirt that does not fit?", top_k=3)
    assert len(dense_res) > 0
    assert any("return" in r["category"].lower() or "size" in r["question"].lower() or "return" in r["question"].lower() for r in dense_res)
    
    # Test BM25 Search
    bm25_res = indexer.search_bm25("Apple Pay payment options", top_k=3)
    assert len(bm25_res) > 0
    assert any("apple pay" in r["answer"].lower() or "apple pay" in r["question"].lower() for r in bm25_res)
    
    # Test Hybrid Search with RRF
    hybrid_res = indexer.search_hybrid("How can I track my package delivery?", top_k=3)
    assert len(hybrid_res) > 0
    top_hit = hybrid_res[0]
    assert "track" in top_hit["question"].lower() or "order" in top_hit["question"].lower()
    assert top_hit["confidence_score"] > 0.62
    assert top_hit["is_confident"] is True

def test_database_init_and_seed(tmp_path):
    """Test SQLite database initialization and seeding."""
    test_db_path = str(tmp_path / "test_conversational_ai.db")
    
    # Seed database
    seed_database(test_db_path)
    
    # Verify Customers
    with get_db_connection(test_db_path) as conn:
        cursor = conn.cursor()
        
        cursor.execute("SELECT COUNT(*) FROM customers")
        customer_count = cursor.fetchone()[0]
        assert customer_count == len(MOCK_CUSTOMERS)
        
        cursor.execute("SELECT * FROM customers WHERE customer_id = 'CUST-1001'")
        alex = cursor.fetchone()
        assert alex is not None
        assert alex["full_name"] == "Alex Johnson"
        assert alex["loyalty_tier"] == "Gold"
        
        # Verify Orders
        cursor.execute("SELECT COUNT(*) FROM orders")
        order_count = cursor.fetchone()[0]
        assert order_count == len(MOCK_ORDERS)
        
        cursor.execute("SELECT * FROM orders WHERE order_id = 'ORD-48201'")
        ord_48201 = cursor.fetchone()
        assert ord_48201 is not None
        assert ord_48201["status"] == "In Transit"
        assert ord_48201["tracking_carrier"] == "FedEx"
        assert ord_48201["customer_id"] == "CUST-1001"
