# Changelog

All notable changes to the **NexusBot Conversational AI Assistant** project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [0.1.0] - 2026-08-16

### Added
- **Stage 1 Implementation:**
  - **80 Curated E-Commerce FAQs:** Comprehensive knowledge corpus (`backend/data/raw/faqs.json`) covering Shipping & Delivery, Returns & Refunds, Payments & Billing, Product Info & Sizing, Account & Security, and Customer Support.
  - **Automated Data Cleaner (`src/core/data_cleaner.py`):** Text normalization, keyword extraction, and synthetic question paraphrase generator exporting to `backend/data/processed/faqs_cleaned.json`.
  - **SentenceTransformers Embedding Engine (`src/core/embeddings.py`):** Dense vector encoder utilizing `all-MiniLM-L6-v2` with unit L2-normalization.
  - **Hybrid Search Indexer (`src/core/indexer.py`):** FAISS `IndexFlatIP` dense vector index and BM25Okapi sparse keyword index with Reciprocal Rank Fusion (RRF).
  - **SQLite WAL Persistence (`src/database/`):** Database connection manager and table definitions for `customers`, `orders`, `sessions`, `messages`, `feedback`, and `escalation_tickets`.
  - **Mock Data Seeding (`src/database/seed_data.py`):** Initialized 5 customer profiles with loyalty tiers and 10 realistic orders across various fulfillment states.
  - **Automated Verification Suite (`tests/test_stage1.py`):** Comprehensive unit and integration tests passing with 100% success rate.
- **Architectural & Planning Documentation (`plan/`):**
  - Project understanding, high-level decisions, and non-functional requirements (`understanding.md`).
  - Master system architecture with Mermaid sequence and component diagrams (`overview_plan_and_guide.md`).
  - 5-stage incremental development roadmap files (`stage_1_...md` through `stage_5_...md`).
- **Configuration & Setup:**
  - `requirements.txt` with locked dependencies for Python 3.11+.
  - `.env.example` and `.env` template configured with Gemini 2.5 Flash settings.
  - Comprehensive `.gitignore` to prevent committing virtual environments, bytecode, SQLite binaries, and secrets.
  - Root `README.md` with complete architecture breakdown and quickstart instructions.

### Changed
- Elevated RAG similarity threshold `SIMILARITY_THRESHOLD` from `0.55` to `0.62` to ensure stricter hallucination prevention across the retrieval pipeline.
- Added dynamic project root resolution guards across all backend modules to support both script and module executions seamlessly.
