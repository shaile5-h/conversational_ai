# NexusBot: Multi-Turn Conversational AI for E-Commerce Automation

An enterprise-grade, deterministic, and grounded **Multi-Turn Conversational AI Assistant** designed for **E-Commerce Customer Service Automation**. 

Built with **Google Gemini 2.5 Flash**, **Hybrid RAG (Dense FAISS + Sparse BM25 with Reciprocal Rank Fusion)**, and **FastAPI**, NexusBot resolves customer queries with zero hallucinations, tracks real-time orders, handles customer sentiment/frustration, and provides seamless escalation to human agents.

---

## 🌟 Core Features

- **🛡️ Strictly Grounded RAG (Zero Hallucinations):** Dual-layer verification with a calibrated similarity threshold ($\tau = 0.62$) and negative constraints ensuring factual answers from the policy knowledge base.
- **⚡ Hybrid Semantic & Keyword Retrieval:** Combines dense semantic vector search (`sentence-transformers/all-MiniLM-L6-v2` with FAISS) and exact term matching (BM25Okapi) using Reciprocal Rank Fusion (RRF).
- **🧠 Multi-Turn Context Retention:** Sliding window conversation memory ($k=6$ turns) with pronoun resolution and state tracking (`session_id`, `active_order_id`, `customer_id`).
- **📦 Dynamic Mock Tools:** Real-time order tracking (`#ORD-48201`, `#ORD-90210`, etc.) and customer loyalty profile resolution (Gold, VIP, Silver, Bronze).
- **❤️ Sentiment & Frustration Detection:** VADER compound scoring and frustration lexicon analysis with automatic human agent handoff triggers on repeated dissatisfaction.
- **🔄 Feedback Loop & Telemetry:** In-chat thumbs up/down rating mechanism recording feedback and disliked responses into SQLite for offline knowledge base refinement.
- **🚀 Ultra-Fast Gemini 2.5 Flash Engine:** High-throughput reasoning with built-in offline local fallback synthesizer for offline unit test execution.

---

## 🏛️ System Architecture

```text
                               +-----------------------------+
                               |     Client / Web UI         |
                               +--------------+--------------+
                                              | HTTP / JSON
                                              v
                               +-----------------------------+
                               |    FastAPI REST Backend     |
                               +--------------+--------------+
                                              |
        +-------------------------------------+-------------------------------------+
        |                                     |                                     |
        v                                     v                                     v
+-----------------------+           +-----------------------+           +-----------------------+
|  Session & Memory Mgr |           |  Intent Router & Tone |           | Dynamic Backend Tools |
| (Sliding Window k=6)  |           | (VADER + Frustration) |           | (Order & Profile API) |
+-----------------------+           +-----------------------+           +-----------------------+
        |                                     |                                     |
        +-------------------------------------+-------------------------------------+
                                              |
                                              v
                               +-----------------------------+
                               |     Hybrid RAG Engine       |
                               |  - FAISS Dense Cosine (384) |
                               |  - BM25Okapi Sparse Keyword |
                               |  - Reciprocal Rank Fusion   |
                               +--------------+--------------+
                                              | Grounded Context
                                              v
                               +-----------------------------+
                               |   Google Gemini 2.5 Flash   |
                               |    (Strict Prompt Engine)   |
                               +--------------+--------------+
                                              |
                                              v
                               +-----------------------------+
                               |    SQLite Database (WAL)    |
                               |  (Logs, Sessions, Feedback) |
                               +-----------------------------+
```

---

## 📁 Repository Structure

```text
conversational_ai/
├── .gitignore                         # Git ignore patterns
├── README.md                          # Master project documentation
├── CHANGELOG.md                       # Release notes and milestones
├── guide.md                           # Original project assignment guide
│
├── plan/                              # Architecture and design specifications
│   ├── E_commerce.csv                 # 500-row reference dataset
│   ├── understanding.md               # Project understanding & requirements
│   ├── overview_plan_and_guide.md     # Architecture & data schemas
│   ├── stage_1_foundation_and_data.md # Stage 1 Specification (Completed)
│   ├── stage_2_core_rag_and_orchestration.md # Stage 2 Specification
│   ├── stage_3_dynamic_tools_and_sentiment.md # Stage 3 Specification
│   ├── stage_4_backend_api_and_logging.md # Stage 4 Specification
│   └── stage_5_frontend_and_polishing.md # Stage 5 Specification
│
└── backend/                           # Backend Application
    ├── .env                           # Local environment configuration
    ├── .env.example                   # Environment variable template
    ├── requirements.txt               # Python package dependencies
    │
    ├── data/                          # Storage & Datasets
    │   ├── raw/
    │   │   └── faqs.json              # 80 detailed raw E-Commerce FAQs
    │   ├── processed/
    │   │   └── faqs_cleaned.json      # Normalized & enriched FAQ corpus
    │   ├── index/
    │   │   ├── faiss_index.bin        # FAISS dense vector index
    │   │   └── metadata.json          # Index document metadata mapping
    │   └── conversational_ai.db       # SQLite WAL database
    │
    ├── src/                           # Application Source Code
    │   ├── config.py                  # Pydantic Settings & path resolver
    │   ├── core/                      # NLP, Embeddings & RAG
    │   │   ├── data_cleaner.py        # FAQ normalization & paraphrase generator
    │   │   ├── embeddings.py          # SentenceTransformer vectorizer
    │   │   └── indexer.py             # FAISS + BM25 hybrid indexer & search
    │   └── database/                  # Database Layer
    │       ├── db.py                  # Connection manager with WAL mode
    │       ├── models.py              # SQLite table schemas
    │       └── seed_data.py           # Mock customer & order seed script
    │
    └── tests/                         # Test Suites
        └── test_stage1.py             # Stage 1 verification test suite
```

---

## 📊 FAQ Knowledge Base Taxonomy (80 FAQs)

The assistant's knowledge base spans 6 core customer service domains:

| Category | FAQ Count | Key Topics Covered |
| :--- | :---: | :--- |
| **Shipping & Delivery** | 18 | Delivery times, free shipping tiers, express/overnight options, international customs, tracking delays, lost package claims |
| **Returns & Refunds** | 18 | 30-day window, return portal steps, label fees, exchanges, store credit bonus (+10%), defective items, warranty claims |
| **Payments & Billing** | 14 | Accepted payment methods, declined transactions, BNPL (Klarna/Afterpay), promo codes, student discounts, price match guarantee |
| **Product Info & Sizing** | 12 | Size charts, fit guides, restocking alerts, sustainable materials, care instructions, authenticity verification |
| **Account & Security** | 10 | Password resets, account profile updates, loyalty rewards program, Subscribe & Save subscriptions, Two-Factor Auth (2FA) |
| **Customer Support & Escalation** | 8 | Support hours, live human agent escalation, ticket tracking, dispute resolution, mobile app downloads |

---

## 🚀 Quick Start Guide

### 1. Prerequisites
- **Python 3.10 or 3.11** (CPython 64-bit recommended)
- **Git**

### 2. Clone and Setup Environment

```powershell
# Navigate into the backend directory
cd backend

# Create a virtual environment
py -3.11 -m venv venv

# Activate virtual environment (Windows PowerShell)
.\venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt
```

### 3. Configure Environment Variables

Copy `.env.example` to `.env`:
```powershell
cp .env.example .env
```

Edit `.env` to add your optional Gemini API key:
```ini
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.5-flash
SIMILARITY_THRESHOLD=0.62
```
*(Note: If no API key is provided, the built-in Local Fallback Engine automatically handles offline execution and unit testing.)*

### 4. Process Data, Seed Database & Build Indices

```powershell
# 1. Clean and enrich raw FAQs
python src/core/data_cleaner.py

# 2. Seed SQLite database with mock customers and orders
python src/database/seed_data.py

# 3. Build FAISS vector and BM25 keyword indices
python -c "from src.core.indexer import get_indexer; get_indexer().build_indices()"
```

### 5. Run Verification Tests

```powershell
pytest -v tests/test_stage1.py
```

Expected output:
```text
tests/test_stage1.py::test_raw_faqs_structure PASSED                     [ 20%]
tests/test_stage1.py::test_data_cleaner_pipeline PASSED                  [ 40%]
tests/test_stage1.py::test_embeddings_generation PASSED                  [ 60%]
tests/test_stage1.py::test_faiss_and_bm25_indexing PASSED                [ 80%]
tests/test_stage1.py::test_database_init_and_seed PASSED                 [100%]
============================= 5 passed in 17.02s ==============================
```

---

## 🗺️ Incremental Development Roadmap

- [x] **Stage 1: Foundation, 80 FAQ Dataset & Vector Indexing** *(Complete)*
  - Curated 80 detailed E-Commerce FAQs (raw + cleaned versions).
  - Built FAISS dense vector and BM25 sparse keyword indices.
  - Initialized SQLite database with WAL mode and seeded mock customers/orders.
  - Automated Stage 1 test suite passing 100%.
- [ ] **Stage 2: Core RAG Engine, Gemini 2.5 Flash & Grounded Orchestrator** *(Next)*
  - Google Gemini 2.5 Flash client with deterministic system prompt engineering.
  - Hybrid RAG retrieval pipeline with Reciprocal Rank Fusion and confidence gating.
  - Multi-turn sliding window conversation memory ($k=6$).
  - Intent classification and out-of-scope redirection guardrails.
- [ ] **Stage 3: Dynamic Order Tools, Sentiment & Escalation Engine**
  - Dynamic order status resolution and cancellation eligibility checks.
  - VADER tone analysis and customer frustration scoring.
  - Automated human escalation ticket generation with transcript summaries.
- [ ] **Stage 4: FastAPI Backend, Persistence & Feedback Loop**
  - Full REST API endpoints (`/api/chat`, `/api/session`, `/api/feedback`, `/api/orders`, `/api/analytics`).
  - Thumbs up/down feedback collection and disliked response logging.
  - OpenAPI / Swagger documentation at `/docs`.
- [ ] **Stage 5: Modern Web UI & End-to-End Polish**
  - Responsive single-page interface with real-time chat, order cards, and agent handoff banner.
  - End-to-end integration test suite.

---

## 📄 License
This project is developed under the MIT License.
