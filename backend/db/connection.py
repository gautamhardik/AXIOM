import os
import shutil
import sqlite3
from backend.core.config import settings

_CACHED_DB_PATH = None

def _get_target_db_path() -> str:
    global _CACHED_DB_PATH
    if _CACHED_DB_PATH is not None:
        return _CACHED_DB_PATH

    source_path = settings.DB_PATH
    # In Docker / Linux containers, Windows volume bind mounts (/app/data) experience severe I/O latency.
    # We cache the read-mostly database to /tmp/olist.db if available for 100x I/O speedup.
    fast_dir = "/tmp"
    if os.path.exists(fast_dir) and os.path.exists(source_path) and not source_path.startswith(fast_dir):
        fast_path = os.path.join(fast_dir, "olist_fast.db")
        try:
            if not os.path.exists(fast_path) or os.path.getmtime(source_path) > os.path.getmtime(fast_path):
                shutil.copyfile(source_path, fast_path)
            _CACHED_DB_PATH = fast_path
            return _CACHED_DB_PATH
        except Exception:
            pass

    _CACHED_DB_PATH = source_path
    return _CACHED_DB_PATH

def get_connection() -> sqlite3.Connection:
    """
    Returns an SQLite connection configured for production concurrency with WAL mode.
    """
    target_path = _get_target_db_path()
    conn = sqlite3.connect(target_path, check_same_thread=False, timeout=5.0)
    
    # Configure production settings for concurrency and performance
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA synchronous = NORMAL;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    conn.execute("PRAGMA temp_store = MEMORY;")
    conn.execute("PRAGMA cache_size = -128000;") # 128MB memory cache
    conn.execute("PRAGMA mmap_size = 268435456;") # 256MB memory map
    
    # Enable foreign keys
    conn.execute("PRAGMA foreign_keys = ON;")
    
    # Return rows as dictionaries
    conn.row_factory = sqlite3.Row
    return conn
