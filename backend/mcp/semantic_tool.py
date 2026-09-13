"""
PISTA Phase 3 - Semantic Analytical Tool Execution
Implements the execution boundary for semantic analytical queries.
Takes a validated SemanticQuery IR (or serialized dict), compiles it via DeterministicSQLCompiler,
and safely executes it via ReadOnlyExecutor.
Does NOT perform ad-hoc text-to-SQL or business reasoning inside the tool.
"""

import json
import logging
from typing import Dict, Any, Union
from backend.semantic.query_ir import SemanticQuery
from backend.semantic.compiler import DeterministicSQLCompiler
from backend.semantic.sandbox import ReadOnlyExecutor, SQLSecurityViolation, SQLTimeoutError

logger = logging.getLogger("semantic_tool")


def execute_semantic_query(query_input: Union[SemanticQuery, Dict[str, Any]]) -> str:
    """
    Executes a validated semantic query.
    Returns standard PISTA JSON response string.
    """
    try:
        if isinstance(query_input, dict):
            semantic_query = SemanticQuery(**query_input)
        else:
            semantic_query = query_input

        # 1. Deterministic compilation
        sql, params = DeterministicSQLCompiler.compile_with_params(semantic_query)

        # 2. AST validation & Read-Only Execution (25.0s budget for heavy geospatial queries, 15.0s for analytical window queries)
        timeout = 25.0 if semantic_query.calculate_distance else 15.0
        rows = ReadOnlyExecutor.execute_query(sql, params=params, timeout_seconds=timeout)

        if not rows:
            return json.dumps({
                "success": True,
                "data": [],
                "metadata": {
                    "sql": sql,
                    "row_count": 0,
                    "message": "No matching records were found for those filters."
                }
            })

        return json.dumps({
            "success": True,
            "data": rows,
            "metadata": {
                "sql": sql,
                "row_count": len(rows),
                "dimensions": semantic_query.dimensions,
                "metrics": [m.value for m in semantic_query.metrics]
            }
        })

    except SQLSecurityViolation as e:
        logger.warning(f"Security rejection in semantic query: {e}")
        return json.dumps({
            "success": False,
            "data": None,
            "error": {
                "code": "SECURITY_REJECTION",
                "message": "That analysis isn't supported by PISTA's analytical security rules."
            },
            "metadata": {}
        })
    except SQLTimeoutError as e:
        logger.warning(f"Timeout in semantic query: {e}")
        return json.dumps({
            "success": False,
            "data": None,
            "error": {
                "code": "TIMEOUT",
                "message": "That analysis took too long to complete. Try narrowing the date range or number of entities."
            },
            "metadata": {}
        })
    except Exception as e:
        logger.error(f"Error executing semantic query: {e}")
        return json.dumps({
            "success": False,
            "data": None,
            "error": {
                "code": "GENERATION_FAILURE",
                "message": "I couldn't safely construct that analysis."
            },
            "metadata": {}
        })
