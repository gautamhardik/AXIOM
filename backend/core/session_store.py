import sqlite3
import json
import os
import re
from datetime import datetime, timezone
from backend.agents.parameter_resolver import ParameterResolver
from backend.models.analytical_state import AnalyticalState
from backend.agents.state_machine import AnalyticalStateMachine

class SessionStore:
    def __init__(self, db_path: str = None):
        if db_path is None:
            self.db_path = os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'dashboard.db')
        else:
            self.db_path = db_path
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._init_db()

    def _get_connection(self):
        conn = sqlite3.connect(self.db_path, timeout=5.0)
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        conn.execute("PRAGMA busy_timeout = 5000;")
        return conn

    def _init_db(self):
        conn = self._get_connection()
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
        conn = self._get_connection()
        cur = conn.cursor()
        cur.execute('SELECT COUNT(*) FROM conversation_sessions WHERE session_id = ?', (session_id,))
        turn_index = cur.fetchone()[0] + 1
        
        plan_json = json.dumps(plan) if plan else None
        
        # Serialize AnalyticalState model if provided
        if analytical_state and isinstance(analytical_state, AnalyticalState):
            state_json = analytical_state.model_dump_json()
        elif analytical_state and isinstance(analytical_state, dict):
            state_json = json.dumps(analytical_state)
        else:
            state_json = None
            
        now_iso = datetime.now(timezone.utc).isoformat()
        cur.execute('''
            INSERT INTO conversation_sessions (session_id, turn_index, query, plan, insight, created_at, analytical_state)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (session_id, turn_index, query, plan_json, insight, now_iso, state_json))
        conn.commit()
        conn.close()

    def update_latest_insight(self, session_id: str, insight: str):
        if not session_id or not insight:
            return
        conn = self._get_connection()
        cur = conn.cursor()
        cur.execute('''
            UPDATE conversation_sessions
            SET insight = ?
            WHERE id = (SELECT id FROM conversation_sessions WHERE session_id = ? ORDER BY turn_index DESC LIMIT 1)
        ''', (insight, session_id))
        conn.commit()
        conn.close()

    def get_history(self, session_id: str, limit: int = 5) -> list[dict]:
        if not session_id:
            return []
        conn = self._get_connection()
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
        conn = self._get_connection()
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
            
        parsed_state = None
        if row['analytical_state']:
            try:
                parsed_state = AnalyticalState.model_validate_json(row['analytical_state'])
            except Exception:
                # Fallback for old dictionary format
                parsed_state = AnalyticalState(**json.loads(row['analytical_state']))
                
        return {
            "query": row['query'],
            "plan": json.loads(row['plan']) if row['plan'] else None,
            "insight": row['insight'],
            "analytical_state": parsed_state
        }

    def get_analytical_state(self, session_id: str) -> dict:
        latest = self.get_latest_turn(session_id)
        if latest and latest.get("analytical_state"):
            return latest["analytical_state"]
        return {}


    def clear_session(self, session_id: str):
        if not session_id:
            return
        conn = self._get_connection()
        conn.execute('DELETE FROM conversation_sessions WHERE session_id = ?', (session_id,))
        conn.commit()
        conn.close()

    def resolve_follow_up(self, session_id: str, current_query: str) -> dict:
        """
        Detects if current_query is a conversational follow-up and merges
        inherited constraints from previous turn using the AnalyticalStateMachine.
        """
        if not session_id:
            return {}

        latest = self.get_latest_turn(session_id)
        if not latest or not latest.get("plan"):
            return {}

        prev_plan = latest["plan"]
        prev_tool = prev_plan.get("tool_name")
        prev_args = prev_plan.get("arguments", {}).copy()
        current_state = latest.get("analytical_state") or AnalyticalState()

        # Execute state machine transition
        next_state, is_follow_up = AnalyticalStateMachine.transition_state(current_state, current_query, prev_args)

        # Legacy direct limit / sort overriding that the state machine handles abstractly, 
        # but for explicit tool generation we apply directly to args:
        q_lower = current_query.lower().strip()
        limit_match = re.search(r"\b(?:top|first|limit)\s+(\d+)\b", q_lower)
        if limit_match:
            prev_args["limit"] = min(max(int(limit_match.group(1)), 1), 100)
            
        if "reverse" in q_lower or "ascending" in q_lower:
            prev_args["sort_order"] = "asc"
        elif "descending" in q_lower or "highest" in q_lower or "best" in q_lower:
            prev_args["sort_order"] = "desc"

        if "rating" in q_lower or "score" in q_lower:
            if prev_tool == "get_product_category_performance" or prev_tool == "get_seller_performance":
                prev_args["sort_by"] = "rating"
        if "volume" in q_lower or "orders" in q_lower:
            if prev_tool == "get_product_category_performance":
                prev_args["sort_by"] = "volume"
            elif prev_tool == "get_order_trends":
                prev_args["metric"] = "orders"
        if "revenue" in q_lower and prev_tool == "get_order_trends":
            prev_args["metric"] = "revenue"

        if not is_follow_up:
            return {}

        # Merge new semantic state bounds into inherited args
        merged_args = AnalyticalStateMachine.build_inherited_args(next_state, prev_args)

        # If explicit removal was performed, ensure removed keys are stripped from merged_args
        if next_state.spatial_bounds.state is None and any(w in q_lower for w in ["clear state", "remove state", "without state", "all states", "nationwide", "drop state", "clear all", "reset all", "remove all"]):
            merged_args.pop("state", None)
        if next_state.temporal_bounds.from_date is None and any(w in q_lower for w in ["clear date", "remove date", "without date", "all dates", "all time", "drop date", "clear all", "reset all", "remove all"]):
            merged_args.pop("from_date", None)
            merged_args.pop("to_date", None)
        if not next_state.active_entities.categories and any(w in q_lower for w in ["clear category", "remove category", "all categories", "without category", "clear all", "reset all", "remove all"]):
            merged_args.pop("categories", None)

        return {
            "is_follow_up": True,
            "inherited_tool": prev_tool,
            "inherited_args": merged_args,
            "previous_query": latest["query"],
            "previous_insight": latest["insight"],
            "new_state": next_state
        }

session_store = SessionStore()
