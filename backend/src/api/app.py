import sys
import time
from pathlib import Path
from typing import Dict, Any
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse

# Ensure backend directory is in sys.path when script is executed directly
BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR))

from src.config import settings
from src.core.rag_engine import get_rag_engine
from src.core.llm_client import get_llm_client
from src.database.db import init_db, get_db_connection
from src.api.routes import (
    chat,
    session,
    feedback,
    orders,
    customers,
    analytics
)


def create_app() -> FastAPI:
    """FastAPI Application Factory."""
    app = FastAPI(
        title="NexusBot - Conversational AI Support API",
        description=(
            "Enterprise-Grade E-Commerce Customer Support API powered by "
            "Hybrid RAG (FAISS + BM25), Google Gemini 2.5 Flash grounding, "
            "multi-turn memory, dynamic order tools, and automated escalation."
        ),
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc"
    )

    # 1. Configure CORS Middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 2. Timing Middleware
    @app.middleware("http")
    async def add_process_time_header(request: Request, call_next):
        start_time = time.perf_counter()
        response = await call_next(request)
        process_time_ms = (time.perf_counter() - start_time) * 1000.0
        response.headers["X-Process-Time-Ms"] = f"{process_time_ms:.2f}"
        return response

    # 3. Include API Routers under /api
    app.include_router(chat.router, prefix="/api")
    app.include_router(session.router, prefix="/api")
    app.include_router(feedback.router, prefix="/api")
    app.include_router(orders.router, prefix="/api")
    app.include_router(customers.router, prefix="/api")
    app.include_router(analytics.router, prefix="/api")

    # 4. Mount Frontend & Static Files if directories exist
    frontend_dir = BASE_DIR.parent / "frontend"
    if frontend_dir.exists() and frontend_dir.is_dir():
        app.mount("/app", StaticFiles(directory=str(frontend_dir), html=True), name="app")
        app.mount("/frontend", StaticFiles(directory=str(frontend_dir), html=True), name="frontend")

    static_dirs = [
        BASE_DIR.parent / "static",
        BASE_DIR / "static"
    ]
    for s_dir in static_dirs:
        if s_dir.exists() and s_dir.is_dir():
            app.mount("/static", StaticFiles(directory=str(s_dir)), name="static")
            break

    # 5. Startup Event
    @app.on_event("startup")
    async def startup_event():
        """Ensure database tables and vector index are initialized on server boot."""
        init_db()

    # 6. Root & Health Check Endpoints
    @app.get(
        "/",
        tags=["System"],
        summary="API Root Information"
    )
    async def root() -> Dict[str, Any]:
        return {
            "name": "NexusBot Conversational AI API",
            "version": "1.0.0",
            "status": "online",
            "web_ui": "/app",
            "documentation": {
                "swagger_ui": "/docs",
                "redoc": "/redoc",
                "openapi_json": "/openapi.json"
            },
            "endpoints": {
                "chat": "/api/chat",
                "session": "/api/session",
                "feedback": "/api/feedback",
                "orders": "/api/orders",
                "customers": "/api/customers",
                "analytics": "/api/analytics/metrics",
                "health": "/api/health"
            }
        }

    @app.get(
        "/api/health",
        tags=["System"],
        summary="System Health Check",
        description="Verifies database connectivity, FAISS vector index status, and LLM client configuration."
    )
    async def health_check() -> Dict[str, Any]:
        db_connected = False
        faq_count = 0
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT 1")
                db_connected = True
        except Exception:
            db_connected = False

        try:
            rag = get_rag_engine()
            if not rag.indexer.corpus_metadata:
                rag.indexer.load_indices()
            faq_count = len(rag.indexer.corpus_metadata)
        except Exception:
            faq_count = 0

        llm = get_llm_client()
        using_live_gemini = llm.is_using_live_api()

        return {
            "status": "healthy" if db_connected else "degraded",
            "database_connected": db_connected,
            "indexed_faqs_count": faq_count,
            "llm_model": settings.GEMINI_MODEL,
            "using_live_gemini_api": using_live_gemini,
            "fallback_engine_available": True
        }

    return app


app = create_app()
