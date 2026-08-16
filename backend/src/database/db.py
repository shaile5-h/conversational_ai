import sys
import sqlite3
import os
from pathlib import Path

# Ensure backend directory is in sys.path when script is executed directly
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from typing import Optional
from contextlib import contextmanager
from src.config import settings
from src.database.models import ALL_TABLES

def get_db_path(custom_path: Optional[str] = None) -> str:
    path_str = custom_path or settings.DATABASE_PATH
    Path(path_str).parent.mkdir(parents=True, exist_ok=True)
    return path_str

@contextmanager
def get_db_connection(custom_path: Optional[str] = None):
    """Context manager for SQLite connection with WAL mode enabled and Row factory."""
    db_file = get_db_path(custom_path)
    conn = sqlite3.connect(db_file, timeout=30.0)
    conn.row_factory = sqlite3.Row
    
    # Configure SQLite for high concurrency performance
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    conn.execute("PRAGMA busy_timeout=5000;")
    
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def init_db(custom_path: Optional[str] = None) -> None:
    """Initialize database tables."""
    db_file = get_db_path(custom_path)
    with get_db_connection(db_file) as conn:
        cursor = conn.cursor()
        for create_table_sql in ALL_TABLES:
            cursor.execute(create_table_sql)
    print(f"Database initialized successfully at: {db_file}")

if __name__ == "__main__":
    init_db()
