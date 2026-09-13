import sqlite3
import json
import os
from datetime import datetime, timezone
from backend.core.config import settings

class DashboardStore:
    def __init__(self, db_path: str = None):
        self.db_path = db_path or settings.DASHBOARD_DB_PATH
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._init_db()
        
    def _get_connection(self):
        conn = sqlite3.connect(self.db_path, timeout=5.0)
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        conn.execute("PRAGMA busy_timeout = 5000;")
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def _init_db(self):
        conn = self._get_connection()
        conn.execute('''
            CREATE TABLE IF NOT EXISTS pinned_charts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT,
                query TEXT,
                chart_spec TEXT,
                raw_data TEXT,
                insight TEXT,
                created_at TIMESTAMP
            )
        ''')
        conn.commit()
        conn.close()
        
    def save_chart(self, title: str, query: str, chart_spec: dict, raw_data: list, insight: str):
        conn = self._get_connection()
        # Deduplication check: Do not re-pin if an identical query or title is already pinned
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM pinned_charts WHERE query = ? OR title = ?", (query.strip(), title.strip()))
        existing = cursor.fetchone()
        if existing:
            conn.close()
            return existing[0]

        cursor.execute('''
            INSERT INTO pinned_charts (title, query, chart_spec, raw_data, insight, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (title, query, json.dumps(chart_spec) if chart_spec else None, 
              json.dumps(raw_data) if raw_data else None, insight, datetime.now(timezone.utc).isoformat()))
        inserted_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return inserted_id

    def clear_all_charts(self):
        conn = self._get_connection()
        conn.execute("DELETE FROM pinned_charts")
        conn.commit()
        conn.close()
        
    def get_charts(self):
        conn = self._get_connection()
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM pinned_charts ORDER BY created_at DESC")
        rows = cursor.fetchall()
        conn.close()
        
        result = []
        for row in rows:
            d = dict(row)
            d['chart_spec'] = json.loads(d['chart_spec']) if d['chart_spec'] else None
            d['raw_data'] = json.loads(d['raw_data']) if d['raw_data'] else None
            result.append(d)
        return result

    def get_chart(self, chart_id: int):
        conn = self._get_connection()
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM pinned_charts WHERE id = ?", (chart_id,))
        row = cursor.fetchone()
        conn.close()
        if not row: return None
        d = dict(row)
        d['chart_spec'] = json.loads(d['chart_spec']) if d['chart_spec'] else None
        d['raw_data'] = json.loads(d['raw_data']) if d['raw_data'] else None
        return d

    def delete_chart(self, chart_id: int):
        conn = self._get_connection()
        conn.execute("DELETE FROM pinned_charts WHERE id = ?", (chart_id,))
        conn.commit()
        conn.close()

    def update_chart(self, chart_id: int, chart_spec: dict, raw_data: list, insight: str):
        conn = self._get_connection()
        conn.execute('''
            UPDATE pinned_charts 
            SET chart_spec = ?, raw_data = ?, insight = ?
            WHERE id = ?
        ''', (json.dumps(chart_spec) if chart_spec else None, json.dumps(raw_data) if raw_data else None, insight, chart_id))
        conn.commit()
        conn.close()

store = DashboardStore()
