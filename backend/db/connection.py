import sqlite3
from backend.core.config import settings

def get_connection() -> sqlite3.Connection:
    """
    Returns an SQLite connection configured for production concurrency with WAL mode.
    """
    conn = sqlite3.connect(settings.DB_PATH, check_same_thread=False, timeout=5.0)
    
    # Configure production settings for concurrency and performance
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA synchronous = NORMAL;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    conn.execute("PRAGMA cache_size = -64000;") # 64MB memory cache
    
    # Enable foreign keys
    conn.execute("PRAGMA foreign_keys = ON;")
    
    # Return rows as dictionaries
    conn.row_factory = sqlite3.Row
    return conn
