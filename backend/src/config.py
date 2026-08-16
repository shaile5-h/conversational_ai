import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

# Base directory for backend
BASE_DIR = Path(__file__).resolve().parent.parent

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )

    # LLM Settings
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    FALLBACK_MODELS: list[str] = [
        "gemini-2.5-flash-lite",
        "gemini-flash-latest",
        "gemini-3.5-flash-lite",
        "gemini-3.7-flash"
    ]
    
    # Paths
    DATABASE_PATH: str = str(BASE_DIR / "data" / "conversational_ai.db")
    RAW_FAQS_PATH: str = str(BASE_DIR / "data" / "raw" / "faqs.json")
    CLEANED_FAQS_PATH: str = str(BASE_DIR / "data" / "processed" / "faqs_cleaned.json")
    FAISS_INDEX_PATH: str = str(BASE_DIR / "data" / "index" / "faiss_index.bin")
    INDEX_METADATA_PATH: str = str(BASE_DIR / "data" / "index" / "metadata.json")
    
    # RAG Settings
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    SIMILARITY_THRESHOLD: float = 0.62
    TOP_K_RESULTS: int = 3
    
    # Server Settings
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    DEBUG: bool = True

settings = Settings()
