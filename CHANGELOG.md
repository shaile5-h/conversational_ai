# Changelog

All notable changes to the **NexusBot Conversational AI Assistant** project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [1.0.0] - 2026-08-16

### Added
- **Stage 5 Implementation — Modern Frontend Web UI, End-to-End Integration & Polish:**
  - **Responsive Single-Page Interface (`frontend/index.html`):** Semantic, accessible interface with real-time chat, customer switcher, and interactive order hub.
  - **Modern CSS Design System (`frontend/css/style.css`):** Fluid styling, Google Fonts (`Inter` + `JetBrains Mono`), tailored HSL color tokens, micro-animations, glassmorphic cards, and order tracking progress steppers.
  - **Modular Client Controller (`frontend/js/api.js`, `frontend/js/app.js`):** Asynchronous API wrapper, state management, lightweight markdown renderer, suggested action chips, source citation accordions, interactive order cards, and customer profile synchronization.
  - **User Feedback & Rating System:** Thumbs up / down buttons with categorized modal reviews for dissatisfied turns.
  - **Human Escalation Experience:** Urgent ticket banner with simulated live agent queue positioning and real-time handoff state.
  - **Telemetry & Metrics Dashboard:** Interactive analytics modal displaying total sessions, message counts, escalation rates, sentiment polarity, and feedback ratios.
  - **End-to-End Verification Suite (`backend/tests/test_stage5_e2e.py`):** 2 integration tests verifying static asset delivery and complete multi-turn user journeys.

## [0.4.0] - 2026-08-16

### Added
- **Stage 4 Implementation — FastAPI REST API, Persistence & Feedback Loop:**
  - **FastAPI REST Application (`src/api/app.py`):** Configured application factory with CORS middleware, request latency headers (`X-Process-Time-Ms`), static file mounting, and interactive Swagger UI at `/docs` and ReDoc at `/redoc`.
  - **Typed Pydantic DTOs (`src/api/schemas.py`):** Typed models for `ChatRequest`, `ChatResponse`, `SessionResponse`, `FeedbackSubmitRequest`, `DislikedFeedbackItem`, and `AnalyticsMetricsResponse`.
  - **Chat Conversational Route (`src/api/routes/chat.py`):** `POST /api/chat` orchestrating intent routing, RAG retrieval, order tools, sentiment analysis, response grounding, and dual database turn persistence.
  - **Session Management Route (`src/api/routes/session.py`):** `POST /api/session`, `GET /api/session/{session_id}`, and `DELETE /api/session/{session_id}` for session creation, history resumption, and lifecycle control.
  - **Feedback Loop & Retraining Route (`src/api/routes/feedback.py`):** `POST /api/feedback` recording thumbs up/down with review comments, `GET /api/feedback/disliked` retrieving weak responses, and `GET /api/feedback/export` saving negative feedback to JSON.
  - **Order & Customer Endpoints (`src/api/routes/orders.py`, `src/api/routes/customers.py`):** `GET /api/orders/{order_id}`, `POST /api/orders/{order_id}/cancel`, `GET /api/customers`, and `GET /api/customers/{customer_id}`.
  - **Analytics & Telemetry Route (`src/api/routes/analytics.py`):** `GET /api/analytics/metrics` and `GET /api/analytics/escalations` summarizing session totals, escalation rates, sentiment averages, and intent distributions.
  - **Server Launcher & Postman (`backend/server.py`, `backend/postman_collection.json`):** Dedicated server script for port 8000 and comprehensive Postman API test collection.
  - **Automated API Verification Suite (`tests/test_stage4_api.py`):** 11 integration tests verifying all REST endpoints with `fastapi.testclient.TestClient`.

## [0.3.0] - 2026-08-16

### Added
- **Stage 3 Implementation — Dynamic Order Tools, Sentiment Detection & Escalation Engine:**
  - **Customer Profile Service (`src/services/customer_service.py`):** Fetches customer account records, loyalty tier (Gold/VIP/Silver/Bronze), address, order history, and active orders.
  - **Order Tracking & Modification Service (`src/services/order_service.py`):** Real-time order status lookups, items breakdown, carrier tracking URLs, multi-syntax order ID parsing, cancellation eligibility engine (`Processing` allowed; `In Transit`/`Delivered` rejected), and atomic cancellation status updates.
  - **Multidimensional Sentiment & Frustration Detector (`src/core/sentiment.py`):** Combines VADER compound scoring ($S \in [-1.0, 1.0]$) with a curated frustration/critical threat lexicon, capitalization ratio heuristics, and aggressive punctuation counters into 4 labels (`POSITIVE`, `NEUTRAL`, `FRUSTRATED`, `CRITICAL_ANGRY`).
  - **Human Escalation Service (`src/services/escalation_service.py`):** SQLite persistence for `escalation_tickets` table, generating human-readable ticket IDs (`TICK-YYYYMMDD-XXXX`), assigning priorities (`LOW`, `MEDIUM`, `HIGH`, `URGENT`), and transitioning session states to `ESCALATED`.
  - **Integrated Conversational Pipeline (`src/core/orchestrator.py`):** Automated escalation triggers on explicit requests, 2 consecutive frustrated turns, 1 critical threat turn, or 2 consecutive unresolved queries, seamlessly fused with dynamic order tool synthesis.
  - **Stage 3 Automated Verification Suite (`tests/test_stage3.py`):** 15 unit and integration tests passing with 100% success rate across order tracking, sentiment analysis, cancellation rules, ticket generation, and multi-turn workflows.

## [0.2.0] - 2026-08-16

### Added
- **Stage 2 Implementation — Core RAG Engine, Gemini 2.5 Flash & Grounded Orchestrator:**
  - **Hybrid RAG Engine (`src/core/rag_engine.py`):** High-level retrieval pipeline querying 80 curated FAQs via FAISS (dense) + BM25 (sparse) with Reciprocal Rank Fusion (RRF), confidence score gating ($\tau = 0.62$), and structured `RetrievedDoc` return types.
  - **Multi-Turn Session Memory (`src/core/memory.py`):** `SessionMemoryManager` with sliding context window ($k=6$), contextual state tracking (`active_order_id`, `escalation_status`, `unresolved_count`), and contextual query reformulation / pronoun coreference resolution.
  - **Grounded Prompt Engineering (`src/core/prompts.py`):** Strict grounding system instructions, context builders, anti-hallucination guardrails (`[UNKNOWN_OR_ESCALATE]`), FAQ citation formatting (`[FAQ-xxx]`), and dynamic onboarding suggestions.
  - **Intent Router & Guardrails (`src/core/router.py`):** Fast regex and semantic pattern classifier routing across 5 distinct intents: `GREETING_ONBOARDING`, `FAQ_KNOWLEDGE_QUERY`, `ORDER_TRACKING`, `OUT_OF_SCOPE`, and `HUMAN_ESCALATION`.
  - **LLM Client & Local Fallback Engine (`src/core/llm_client.py`):** Google Gemini 2.5 Flash integration with temperature $T=0.1$, Top-P $0.95$, and deterministic context-grounded fallback synthesizer for offline/keyless testing.
  - **Grounded Conversational Orchestrator (`src/core/orchestrator.py`):** End-to-end multi-turn pipeline orchestrating session state, query reformulation, intent classification, RAG retrieval, LLM synthesis, and response assembly.
  - **Automated Stage 2 Test Suite (`tests/test_stage2.py`):** 12 comprehensive unit and integration tests verifying RAG retrieval precision, sliding window memory, pronoun coreference, intent classification, out-of-scope polite rejection, zero-hallucination gating, and end-to-end multi-turn conversation flow.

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
