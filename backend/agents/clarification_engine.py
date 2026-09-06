import re
from typing import Any, Optional

class ClarificationEngine:
    """
    Evaluates query specificity and provides calibrated disambiguation.
    - Low Ambiguity: Executed directly.
    - Medium Ambiguity: Executes reasonable default and states assumptions.
    - High Ambiguity: Requests clarification with structured options before executing.
    """

    AMBIGUOUS_PATTERNS = [
        (
            r"^\s*(who is|what('?s| is))?\s*(the\s+)?(best|worst|top|leading)\s+seller(s)?\s*\??\s*$",
            "seller",
            [
                "Total sales revenue (R$)",
                "Total fulfilled order volume",
                "Average customer review rating (1-5)",
                "Average delivery speed (days)"
            ]
        ),
        (
            r"^\s*(who is|what('?s| is))?\s*(the\s+)?(best|worst|top)\s+product(s)?\s*\??\s*$",
            "product",
            [
                "Total sales revenue (R$)",
                "Total units sold / order volume",
                "Customer satisfaction / review score"
            ]
        ),
        (
            r"^\s*(how are we doing|performance overview|business health|overall status)\s*\??\s*$",
            "overview",
            [
                "Monthly revenue and order volume trends",
                "On-time delivery vs delay rates",
                "Customer review sentiment distribution",
                "Payment method value share"
            ]
        )
    ]

    MEDIUM_AMBIGUITY_PATTERNS = [
        (
            r"^\s*(monthly performance|monthly overview|sales trend|monthly sales)\s*\??\s*$",
            "order_trends",
            "Assuming monthly revenue and order volume trend across the entire dataset."
        ),
        (
            r"^\s*(seller performance|merchants)\s*\??\s*$",
            "seller_performance",
            "Assuming top 10 sellers ranked by total sales revenue."
        ),
        (
            r"^\s*(customer satisfaction|reviews)\s*\??\s*$",
            "reviews",
            "Assuming overall customer review score distribution (1 to 5 stars)."
        )
    ]

    @classmethod
    def evaluate(cls, prompt: str) -> dict[str, Any]:
        p = prompt.strip().lower()

        # Check High Ambiguity patterns
        for pattern, entity_type, options in cls.AMBIGUOUS_PATTERNS:
            if re.search(pattern, p):
                opt_str = "\n".join(f"- **{opt}**" for opt in options)
                msg = (
                    f"Evaluating the '{entity_type}' performance depends on your analytical priority. "
                    f"Which dimension would you like to inspect?\n\n{opt_str}\n\n"
                    f"Please reply with your preferred dimension, or specify 'by revenue' / 'by volume' / 'by rating'."
                )
                return {
                    "ambiguity_level": "HIGH",
                    "needs_clarification": True,
                    "entity_type": entity_type,
                    "options": options,
                    "clarification_message": msg,
                    "default_assumption": None
                }

        # Check Medium Ambiguity patterns
        for pattern, tool_hint, assumption in cls.MEDIUM_AMBIGUITY_PATTERNS:
            if re.search(pattern, p):
                return {
                    "ambiguity_level": "MEDIUM",
                    "needs_clarification": False,
                    "entity_type": None,
                    "options": [],
                    "clarification_message": None,
                    "default_assumption": assumption,
                    "suggested_tool": tool_hint
                }

        # Low Ambiguity
        return {
            "ambiguity_level": "LOW",
            "needs_clarification": False,
            "entity_type": None,
            "options": [],
            "clarification_message": None,
            "default_assumption": None
        }
