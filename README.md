# NexusBot: Multi-Turn Conversational AI for E-Commerce Automation

An enterprise-grade, deterministic, and grounded **Multi-Turn Conversational AI Assistant** designed for **E-Commerce Customer Service Automation**. 

Built with **Google Gemini 2.5 Flash**, **Hybrid RAG (Dense FAISS + Sparse BM25 with Reciprocal Rank Fusion)**, **FastAPI**, and a **Modern Responsive Web UI**, NexusBot resolves customer queries with zero hallucinations, tracks real-time orders, handles customer sentiment/frustration, and provides seamless escalation to human agents.

---

## 🌟 Core Features

- **🛡️ Strictly Grounded RAG (Zero Hallucinations):** Dual-layer verification with a calibrated similarity threshold ($\tau = 0.62$) and negative constraints ensuring factual answers derived exclusively from the policy knowledge base.
- **⚡ Hybrid Semantic & Keyword Retrieval:** Combines dense semantic vector search (`sentence-transformers/all-MiniLM-L6-v2` with FAISS) and exact term matching (BM25Okapi) using Reciprocal Rank Fusion ($RRF(d) = \sum \frac{1}{60 + rank(d)}$).
- **🧠 Multi-Turn Context Retention:** Sliding window conversation memory ($k=6$ turns) with pronoun coreference resolution and contextual state tracking (`session_id`, `active_order_id`, `customer_id`).
- **📦 Dynamic Operational Tools:** Real-time order tracking (`#ORD-48201`, `#ORD-31102`, etc.), status-based cancellation eligibility checks, and customer loyalty profile resolution (Gold, VIP, Silver, Bronze).
- **❤️ Sentiment & Frustration Detection:** VADER compound scoring, capitalization heuristics, and frustration lexicon analysis with automatic human agent handoff triggers on repeated dissatisfaction or critical threats.
- **🔄 Feedback Loop & Telemetry:** In-chat thumbs up/down rating mechanism recording feedback and disliked responses into SQLite for continuous prompt and knowledge base refinement.
- **🖥️ Responsive Web Frontend UI:** Single-page interface with customer profile switcher, interactive order cards, source citation accordions, feedback modals, and real-time telemetry analytics.
- **🚀 Gemini 2.5 Flash with Fallback:** High-throughput reasoning with built-in offline local fallback synthesizer for offline test execution.

---

## 🏛️ System Architecture

```text
                               +-----------------------------+
                               |   Modern Frontend Web UI    |
                               |    (HTML5, CSS3, JS ES6+)   |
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
│
├── plan/                              # Architecture and design specifications
│   ├── E_commerce.csv                 # 500-row reference dataset
│   ├── understanding.md               # Project understanding & requirements
│   ├── overview_plan_and_guide.md     # Architecture & data schemas
│   ├── stage_1_foundation_and_data.md # Stage 1 Specification (Completed)
│   ├── stage_2_core_rag_and_orchestration.md # Stage 2 Specification (Completed)
│   ├── stage_3_dynamic_tools_and_sentiment.md # Stage 3 Specification (Completed)
│   ├── stage_4_backend_api_and_logging.md # Stage 4 Specification (Completed)
│   └── stage_5_frontend_and_polishing.md # Stage 5 Specification (Completed)
│
├── frontend/                          # Responsive Web Frontend
│   ├── index.html                     # Semantic layout with chat & customer hub
│   ├── css/
│   │   └── style.css                  # Modern CSS tokens, cards & animations
│   └── js/
│       ├── api.js                     # Asynchronous API client wrapper
│       └── app.js                     # Main application controller & state
│
└── backend/                           # Backend Application
    ├── .env                           # Local environment configuration
    ├── .env.example                   # Environment variable template
    ├── requirements.txt               # Python package dependencies
    ├── server.py                      # Uvicorn server launcher (port 8000)
    ├── postman_collection.json        # Preconfigured Postman API collection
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
    │   ├── api/                       # FastAPI Application & Routers
    │   │   ├── app.py                 # Main FastAPI app & static file mounting
    │   │   ├── schemas.py             # Pydantic DTOs & Swagger schemas
    │   │   └── routes/                # Chat, Session, Feedback, Orders, Analytics
    │   ├── core/                      # NLP, Embeddings & Grounded Orchestrator
    │   │   ├── data_cleaner.py        # FAQ normalization & paraphrase generator
    │   │   ├── embeddings.py          # SentenceTransformer vectorizer
    │   │   ├── indexer.py             # FAISS + BM25 hybrid indexer & search
    │   │   ├── rag_engine.py          # High-level RRF retrieval engine
    │   │   ├── memory.py              # Multi-turn sliding memory & coreference
    │   │   ├── prompts.py             # Grounded prompt templates
    │   │   ├── router.py              # 5-Intent classifier & guardrails
    │   │   ├── sentiment.py           # VADER + Frustration tone detector
    │   │   ├── llm_client.py          # Gemini 2.5 Flash & fallback synthesizer
    │   │   └── orchestrator.py        # Unified conversational pipeline
    │   ├── database/                  # Database Layer
    │   │   ├── db.py                  # Connection manager with WAL mode
    │   │   ├── models.py              # SQLite table schemas
    │   │   └── seed_data.py           # Mock customer & order seed script
    │   └── services/                  # Customer, Order, Escalation, Logging, Feedback
    │       ├── customer_service.py    # Customer profile & loyalty tiers
    │       ├── order_service.py       # Live tracking & order cancellation
    │       ├── escalation_service.py  # SQLite escalation ticket generation
    │       ├── logging_service.py     # SQLite turn logging
    │       └── feedback_service.py    # Feedback analysis & telemetry
    │
    └── tests/                         # Automated Pytest Suites (45 Tests Total)
        ├── test_stage1.py             # 5 Tests: FAQs & vector index
        ├── test_stage2.py             # 12 Tests: RAG, memory, intent router, LLM
        ├── test_stage3.py             # 15 Tests: Dynamic tools, sentiment, tickets
        ├── test_stage4_api.py         # 11 Tests: FastAPI endpoints & persistence
        └── test_stage5_e2e.py         # 2 Tests: Frontend assets & full E2E journey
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
- **Python 3.10 or 3.11**
- **Web Browser** (Chrome, Edge, Firefox, Safari)

### 2. Setup Environment

```powershell
# Navigate into backend directory
cd backend

# Create virtual environment
python -m venv venv

# Activate virtual environment (Windows PowerShell)
.\venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt
```

### 3. Configure Environment Variables

```powershell
cp .env.example .env
```

Edit `backend/.env` to configure your optional Gemini API key:
```ini
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.5-flash
SIMILARITY_THRESHOLD=0.62
```
*(Note: If no API key is set, the built-in Local Fallback Engine automatically synthesizes grounded responses with zero hallucinations.)*

### 4. Run the Server

```powershell
cd backend
.\venv\Scripts\python server.py
```

---

## 🌐 Access Points

Once the server is running, open your browser to:

- **🖥️ Web Application:** [http://127.0.0.1:8000/app](http://127.0.0.1:8000/app)
- **📖 Interactive Swagger UI:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **📚 ReDoc Documentation:** [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc)
- **🩺 Health Check:** [http://127.0.0.1:8000/api/health](http://127.0.0.1:8000/api/health)

---

## 🧪 Running Automated Tests

Run the complete test suite across all 5 stages:

```powershell
cd backend
.\venv\Scripts\pytest tests/ -v
```

Expected output:
```text
============================= test session starts =============================
tests/test_stage1.py::test_raw_faqs_structure PASSED                     [  2%]
tests/test_stage1.py::test_data_cleaner_pipeline PASSED                  [  4%]
tests/test_stage1.py::test_embeddings_generation PASSED                  [  6%]
tests/test_stage1.py::test_faiss_and_bm25_indexing PASSED                [  8%]
tests/test_stage1.py::test_database_init_and_seed PASSED                 [ 11%]
tests/test_stage2.py::test_hybrid_rag_retrieval_and_doc_structure PASSED [ 13%]
tests/test_stage2.py::test_hybrid_rag_context_formatting PASSED          [ 15%]
tests/test_stage2.py::test_confidence_gating_on_unrelated_queries PASSED [ 17%]
tests/test_stage2.py::test_session_memory_sliding_window PASSED          [ 20%]
tests/test_stage2.py::test_session_state_order_id_tracking PASSED        [ 22%]
tests/test_stage2.py::test_query_reformulation_pronoun_resolution PASSED [ 24%]
tests/test_stage2.py::test_query_reformulation_order_id_resolution PASSED [ 26%]
tests/test_stage2.py::test_intent_router_classification_all_intents PASSED [ 28%]
tests/test_stage2.py::test_intent_router_suggested_actions PASSED        [ 31%]
tests/test_stage2.py::test_gemini_client_grounded_response_with_fallback PASSED [ 33%]
tests/test_stage2.py::test_zero_hallucination_on_unknown_queries PASSED  [ 35%]
tests/test_stage2.py::test_orchestrator_multi_turn_flow PASSED           [ 37%]
tests/test_stage3.py::test_get_customer_profile PASSED                   [ 40%]
tests/test_stage3.py::test_get_customer_profile_non_existent PASSED      [ 42%]
tests/test_stage3.py::test_get_order_details PASSED                      [ 44%]
tests/test_stage3.py::test_extract_order_id_patterns PASSED              [ 46%]
tests/test_stage3.py::test_check_cancellation_eligibility PASSED         [ 48%]
tests/test_stage3.py::test_cancel_order_execution PASSED                 [ 51%]
tests/test_stage3.py::test_sentiment_positive_detection PASSED           [ 53%]
tests/test_stage3.py::test_sentiment_neutral_detection PASSED            [ 55%]
tests/test_stage3.py::test_sentiment_frustrated_detection PASSED         [ 57%]
tests/test_stage3.py::test_sentiment_critical_angry_detection PASSED     [ 60%]
tests/test_stage3.py::test_escalation_ticket_creation_and_persistence PASSED [ 62%]
tests/test_stage3.py::test_orchestrator_explicit_escalation PASSED       [ 64%]
tests/test_stage3.py::test_orchestrator_consecutive_frustration_escalation PASSED [ 66%]
tests/test_stage3.py::test_orchestrator_critical_anger_immediate_escalation PASSED [ 68%]
tests/test_stage3.py::test_orchestrator_end_to_end_order_flow PASSED     [ 71%]
tests/test_stage4_api.py::test_api_root_endpoint PASSED                  [ 73%]
tests/test_stage4_api.py::test_api_health_check_endpoint PASSED          [ 75%]
tests/test_stage4_api.py::test_chat_endpoint_faq_inquiry PASSED          [ 77%]
tests/test_stage4_api.py::test_chat_endpoint_order_tracking PASSED       [ 80%]
tests/test_stage4_api.py::test_chat_endpoint_escalation_flow PASSED      [ 82%]
tests/test_stage4_api.py::test_chat_endpoint_out_of_scope_rejection PASSED [ 84%]
tests/test_stage4_api.py::test_session_lifecycle PASSED                  [ 86%]
tests/test_stage4_api.py::test_feedback_submission_and_retrieval PASSED  [ 88%]
tests/test_stage4_api.py::test_orders_endpoints PASSED                   [ 91%]
tests/test_stage4_api.py::test_customers_endpoints PASSED                [ 93%]
tests/test_stage4_api.py::test_analytics_metrics_endpoint PASSED         [ 95%]
tests/test_stage5_e2e.py::test_frontend_index_and_static_assets_serving PASSED [ 97%]
tests/test_stage5_e2e.py::test_complete_e2e_customer_journey PASSED      [100%]

======================= 45 passed in 23.25s =======================
```

---

## 🗺️ Project Delivery Roadmap (All 5 Stages Completed)

- [x] **Stage 1: Foundation, 80 FAQ Dataset & Vector Indexing** *(Completed)*
- [x] **Stage 2: Core RAG Engine, Gemini 2.5 Flash & Grounded Orchestrator** *(Completed)*
- [x] **Stage 3: Dynamic Order Tools, Sentiment & Escalation Engine** *(Completed)*
- [x] **Stage 4: FastAPI Backend, Persistence & Feedback Loop** *(Completed)*
- [x] **Stage 5: Modern Web UI, End-to-End Integration & Polish** *(Completed)*

---

## 📄 License
This project is developed under the MIT License.
