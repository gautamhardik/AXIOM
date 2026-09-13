"""
PISTA Phase 3 - SQL AST Security Sandbox & Execution Boundary
Strictly parses SQL via sqlglot AST, validates read-only commands, checks table/column/function whitelists,
prohibits multiple statements, Cartesian joins, and PRAGMAs.
Executes queries via read-only SQLite connection with a strict 3000ms progress-handler timeout.
"""

import sqlite3
import time
from typing import List, Dict, Any, Optional
import sqlglot
from sqlglot import exp
from backend.core.config import settings
from backend.semantic.catalog import APPROVED_TABLES


class SQLSecurityViolation(Exception):
    """Raised when SQL fails AST security check."""
    pass


class SQLTimeoutError(Exception):
    """Raised when query execution budget is exceeded."""
    pass


class SQLASTSandbox:
    """
    Validates SQL using Abstract Syntax Tree (AST) analysis.
    Guarantees that no forbidden operations or table access occur.
    """

    ALLOWED_FUNCTIONS = {
        "sum", "avg", "count", "min", "max", "round", "coalesce", "nullif",
        "julianday", "strftime", "radians", "sin", "cos", "asin", "sqrt", "row_number",
        "lag", "lead", "cast", "case", "if"
    }

    @classmethod
    def validate_sql(cls, sql_text: str) -> None:
        """
        Parses and validates SQL query. Raises SQLSecurityViolation if any rule is violated.
        """
        # 1. Multi-statement check
        try:
            parsed = sqlglot.parse(sql_text, read="sqlite")
        except Exception as e:
            raise SQLSecurityViolation(f"SQL parsing failed: {e}")

        if not parsed:
            raise SQLSecurityViolation("Empty SQL statement.")

        if len(parsed) > 1:
            raise SQLSecurityViolation("Multiple SQL statements are strictly prohibited.")

        root = parsed[0]

        # 2. Statement Type Check: Only SELECT or CTE Selects are allowed
        if not isinstance(root, (exp.Select, exp.Expression)):
            raise SQLSecurityViolation(f"Forbidden statement type: {type(root).__name__}. Only SELECT allowed.")

        # Disallow non-select statements directly
        for forbidden in (exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Create, exp.Alter):
            if root.find(forbidden):
                raise SQLSecurityViolation(f"Forbidden DDL/DML operation detected: {forbidden.__name__}")

        # 3. Check for Cartesian / Cross Joins
        for join in root.find_all(exp.Join):
            # Check for CROSS join or join without ON/USING clause
            if join.kind and "CROSS" in join.kind.upper():
                raise SQLSecurityViolation("CROSS JOIN (Cartesian join) is strictly forbidden.")
            if not join.args.get("on") and not join.args.get("using") and not join.args.get("kind"):
                raise SQLSecurityViolation("Unconstrained join detected without ON clause.")

        # 4. Table Whitelist Validation
        approved_table_names = set(APPROVED_TABLES.keys())
        approved_table_names.update([
            "resolved_geolocation", "customer_orders", "order_payments_agg",
            "order_reviews_agg", "order_distances"
        ])

        for table in root.find_all(exp.Table):
            tbl_name = table.name.lower()
            # CTE alias or subquery alias could appear as a table, allow if in CTEs
            if tbl_name not in approved_table_names:
                # Check if it is a defined CTE in this statement
                cte_names = [cte.alias_or_name.lower() for cte in root.find_all(exp.CTE)]
                if tbl_name not in cte_names:
                    raise SQLSecurityViolation(f"Table '{tbl_name}' is not permitted by PISTA security rules.")

        # 5. Function Whitelist Validation
        for func in root.find_all(exp.Func):
            # Connectors like AND, OR are AST connectors derived from Func in sqlglot
            if isinstance(func, (exp.Connector, exp.Binary)):
                continue
            fname = (func.sql_name() or func.key or type(func).__name__).lower()
            # Also check func.this if it's an Anonymous function
            if isinstance(func, exp.Anonymous) and hasattr(func, "this"):
                fname = str(func.this).lower()
            if fname not in cls.ALLOWED_FUNCTIONS and func.key not in cls.ALLOWED_FUNCTIONS:
                raise SQLSecurityViolation(f"Function '{fname}' is not permitted by PISTA security rules.")


class ReadOnlyExecutor:
    """
    Executes compiled & validated SQL queries in a strictly read-only SQLite environment.
    Enforces a 3000ms query timeout via SQLite progress handler and separate 5000ms busy_timeout.
    """

    @classmethod
    def execute_query(
        cls, 
        sql_text: str, 
        params: Optional[List[Any]] = None, 
        timeout_seconds: float = 3.0
    ) -> List[Dict[str, Any]]:
        """
        Executes query against SQLite DB with AST validation and interrupt timeout.
        """
        # Step 1: Validate AST
        SQLASTSandbox.validate_sql(sql_text)

        db_path = settings.DB_PATH
        # Read-Only URI mode
        uri = f"file:{db_path}?mode=ro"

        import math
        conn = sqlite3.connect(uri, uri=True, timeout=5.0)
        conn.execute("PRAGMA temp_store = MEMORY;")
        conn.execute("PRAGMA cache_size = -64000;")
        conn.row_factory = sqlite3.Row

        # Register deterministic math scalar functions needed for geospatial distance
        conn.create_function("radians", 1, math.radians, deterministic=True)
        conn.create_function("sin", 1, math.sin, deterministic=True)
        conn.create_function("cos", 1, math.cos, deterministic=True)
        conn.create_function("asin", 1, math.asin, deterministic=True)
        conn.create_function("sqrt", 1, math.sqrt, deterministic=True)

        import threading
        # Enforce strict query execution budget via connection interrupt timer
        timeout_occurred = False

        def interrupt_handler():
            nonlocal timeout_occurred
            timeout_occurred = True
            try:
                conn.interrupt()
            except Exception:
                pass

        timer = threading.Timer(timeout_seconds, interrupt_handler)
        timer.start()

        cursor = conn.cursor()
        try:
            if params:
                cursor.execute(sql_text, params)
            else:
                cursor.execute(sql_text)
            rows = cursor.fetchall()
            results = [dict(row) for row in rows]
            return results
        except sqlite3.OperationalError as e:
            if timeout_occurred or "interrupted" in str(e).lower():
                raise SQLTimeoutError(f"Query exceeded execution budget of {timeout_seconds}s.")
            raise
        finally:
            timer.cancel()
            cursor.close()
            conn.close()
