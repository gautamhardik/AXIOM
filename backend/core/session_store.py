import sqlite3
import json
import os
import re
from datetime import datetime, timezone
from backend.agents.parameter_resolver import ParameterResolver

class SessionStore:
    def __init__(self, db_path: str = None):
        if db_path is None:
            self.db_path = os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'dashboard.db')
        else:
            self.db_path = db_path
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._init_db()

    def _init_db(self):
        conn = sqlite3.connect(self.db_path)
        conn.execute('''
            CREATE TABLE IF NOT EXISTS conversation_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                turn_index INTEGER NOT NULL,
                query TEXT NOT NULL,
                plan TEXT,
                insight TEXT,
                created_at TIMESTAMP
            )
        ''')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_sessions_sid ON conversation_sessions (session_id)')
        try:
            conn.execute('ALTER TABLE conversation_sessions ADD COLUMN analytical_state TEXT')
        except sqlite3.OperationalError:
            pass  # Already exists
        conn.commit()
        conn.close()

    def record_turn(self, session_id: str, query: str, plan: dict, insight: str = None, analytical_state: dict = None):
        if not session_id:
            return
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()
        cur.execute('SELECT COUNT(*) FROM conversation_sessions WHERE session_id = ?', (session_id,))
        turn_index = cur.fetchone()[0] + 1
        
        plan_json = json.dumps(plan) if plan else None
        state_json = json.dumps(analytical_state) if analytical_state else None
        now_iso = datetime.now(timezone.utc).isoformat()
        cur.execute('''
            INSERT INTO conversation_sessions (session_id, turn_index, query, plan, insight, created_at, analytical_state)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (session_id, turn_index, query, plan_json, insight, now_iso, state_json))
        conn.commit()
        conn.close()

    def get_history(self, session_id: str, limit: int = 5) -> list[dict]:
        if not session_id:
            return []
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute('''
            SELECT query, plan, insight, created_at
            FROM conversation_sessions
            WHERE session_id = ?
            ORDER BY turn_index ASC
        ''', (session_id,))
        rows = cur.fetchall()
        conn.close()
        
        history = []
        for r in rows[-limit:]:
            plan_obj = json.loads(r['plan']) if r['plan'] else None
            history.append({
                "query": r['query'],
                "plan": plan_obj,
                "insight": r['insight']
            })
        return history

    def get_latest_turn(self, session_id: str) -> dict | None:
        if not session_id:
            return None
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute('''
            SELECT query, plan, insight, analytical_state
            FROM conversation_sessions
            WHERE session_id = ?
            ORDER BY turn_index DESC
            LIMIT 1
        ''', (session_id,))
        row = cur.fetchone()
        conn.close()
        if not row:
            return None
        return {
            "query": row['query'],
            "plan": json.loads(row['plan']) if row['plan'] else None,
            "insight": row['insight'],
            "analytical_state": json.loads(row['analytical_state']) if row['analytical_state'] else {}
        }

    def get_analytical_state(self, session_id: str) -> dict:
        latest = self.get_latest_turn(session_id)
        if latest and latest.get("analytical_state"):
            return latest["analytical_state"]
        return {}


    def clear_session(self, session_id: str):
        if not session_id:
            return
        conn = sqlite3.connect(self.db_path)
        conn.execute('DELETE FROM conversation_sessions WHERE session_id = ?', (session_id,))
        conn.commit()
        conn.close()

    def resolve_follow_up(self, session_id: str, current_query: str) -> dict:
        """
        Detects if current_query is a conversational follow-up and merges
        inherited constraints from previous turn.
        """
        if not session_id:
            return {}

        latest = self.get_latest_turn(session_id)
        if not latest or not latest.get("plan"):
            return {}

        q_lower = current_query.lower().strip()
        prev_plan = latest["plan"]
        prev_tool = prev_plan.get("tool_name")
        prev_args = prev_plan.get("arguments", {}).copy()

        # Follow-up indicators
        is_follow_up = False
        follow_up_triggers = [
            r"^(now|what about|only|filter|just|show me|switch to|and)\b",
            r"\b(instead|as well|too)\b",
            r"^in [a-z]{2}$",
            r"^top \d+$",
            r"^reverse\b"
        ]
        
        has_trigger = any(re.search(p, q_lower) for p in follow_up_triggers)
        
        # Primary entity keywords
        has_primary_entity = any(w in q_lower for w in [
            "revenue", "orders", "seller", "product", "category", "categories",
            "payment", "delivery", "review", "rating", "delay"
        ])

        # If it has a follow-up trigger, or lacks a primary entity but specifies a filter/order/limit
        state_match = ParameterResolver.extract_state(current_query)
        from_d, to_d, date_asm = ParameterResolver.resolve_dates(current_query)
        has_date_spec = (from_d is not None)
        limit_match = re.search(r"\b(?:top|first|limit)\s+(\d+)\b", q_lower)

        if has_trigger or (not has_primary_entity and (state_match or has_date_spec or limit_match or "reverse" in q_lower or "ratings" in q_lower)):
            is_follow_up = True

        if not is_follow_up:
            return {}

        # Merge new parameters into previous arguments
        merged_args = prev_args.copy()
        merged_tool = prev_tool

        if state_match:
            merged_args["state"] = state_match

        if has_date_spec:
            merged_args["from_date"] = from_d
            merged_args["to_date"] = to_d

        if limit_match:
            merged_args["limit"] = min(max(int(limit_match.group(1)), 1), 100)

        if "reverse" in q_lower or "ascending" in q_lower:
            merged_args["sort_order"] = "asc"
        elif "descending" in q_lower or "highest" in q_lower or "best" in q_lower:
            merged_args["sort_order"] = "desc"

        if "rating" in q_lower or "score" in q_lower:
            if merged_tool == "get_product_category_performance":
                merged_args["sort_by"] = "rating"
            elif merged_tool == "get_seller_performance":
                merged_args["sort_by"] = "rating"

        if "volume" in q_lower or "orders" in q_lower:
            if merged_tool == "get_product_category_performance":
                merged_args["sort_by"] = "volume"
            elif merged_tool == "get_order_trends":
                merged_args["metric"] = "orders"

        if "revenue" in q_lower and merged_tool == "get_order_trends":
            merged_args["metric"] = "revenue"

        # Check for category filter follow-up (e.g. "Only electronics")
        if "electronics" in q_lower and merged_tool == "get_product_category_performance":
            merged_args["categories"] = ParameterResolver.resolve_category("electronics")

        return {
            "is_follow_up": True,
            "inherited_tool": merged_tool,
            "inherited_args": merged_args,
            "previous_query": latest["query"],
            "previous_insight": latest["insight"]
        }

session_store = SessionStore()
