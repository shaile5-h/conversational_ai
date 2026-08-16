import sys
import os
from pathlib import Path

# Ensure UTF-8 output encoding on Windows consoles
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

# Ensure backend directory is in sys.path
BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

import uvicorn
from src.config import settings

def main():
    """Run FastAPI development server with Uvicorn."""
    host = os.getenv("HOST", settings.HOST or "0.0.0.0")
    port = int(os.getenv("PORT", settings.PORT or 8000))
    debug = settings.DEBUG

    print("\n" + "=" * 60)
    print(" [*] NexusBot - Conversational AI Assistant Server")
    print("=" * 60)
    print(f" - Local URL:        http://127.0.0.1:{port}")
    print(f" - Interactive Docs: http://127.0.0.1:{port}/docs")
    print(f" - ReDoc:            http://127.0.0.1:{port}/redoc")
    print(f" - Health Check:     http://127.0.0.1:{port}/api/health")
    print(f" - LLM Model:        {settings.GEMINI_MODEL}")
    print("=" * 60 + "\n")

    uvicorn.run(
        "src.api.app:app",
        host=host,
        port=port,
        reload=debug
    )

if __name__ == "__main__":
    main()
