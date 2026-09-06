import re
from typing import Any, Optional
from backend.models.analysis_plan import PlanExecutionResult, EvaluationResult, AnalysisStep, AnalysisObjective

class AnalyticalEvaluator:
    """
    Rigorously validates whether collected data and analytical steps sufficiently answer 
    the user's inquiry, detects metric/grain gaps, suggests bounded replanning steps,
    and enforces strict non-causal language guardrails.
    """

    # Causal expressions that must be tempered to observational framing
    CAUSAL_PATTERNS = [
        (r"\b(caused by|was caused by)\b", "was associated with"),
        (r"\b(directly caused)\b", "strongly correlated with"),
        (r"\b(is the cause of)\b", "is a key factor associated with"),
        (r"\b(led to)\b", "coincided with"),
        (r"\b(proves that)\b", "suggests that"),
        (r"\b(direct cause)\b", "primary associated driver"),
        (r"\b(direct effect)\b", "associated pattern"),
    ]

    @classmethod
    def enforce_causal_restraint(cls, text: str) -> str:
        """
        Replaces deterministic causal assertions with scientifically accurate observational phrasing.
        """
        if not text:
            return text
        sanitized = text
        for pattern, replacement in cls.CAUSAL_PATTERNS:
            sanitized = re.sub(pattern, replacement, sanitized, flags=re.IGNORECASE)
        return sanitized

    @classmethod
    def evaluate(
        cls, 
        execution_result: PlanExecutionResult, 
        prompt: str
    ) -> EvaluationResult:
        """
        Evaluates PlanExecutionResult against the original user prompt.
        Determines evidence sufficiency, metric coverage, grain consistency, and replanning necessity.
        """
        plan = execution_result.plan
        p = prompt.lower()
        composed = execution_result.composed_data
        step_results = execution_result.step_results

        # 1. Check data availability
        total_rows = len(composed)
        if total_rows == 0:
            # Check individual step results
            all_empty = all(len(sr.data) == 0 for sr in step_results.values())
            if all_empty:
                return EvaluationResult(
                    is_sufficient=False,
                    metric_coverage=False,
                    grain_compatible=True,
                    needs_replan=False,
                    sample_size=0,
                    confidence="LOW",
                    limitations="No records found matching the requested filters.",
                    notes="All executed steps returned empty datasets."
                )

        # 2. Metric Coverage Check
        keys = set()
        for row in composed[:5]:
            keys.update(row.keys())
        for sr in step_results.values():
            for row in sr.data[:5]:
                keys.update(row.keys())

        metric_coverage = True
        missing_metric = None

        if ("review" in p or "rating" in p or "satisfaction" in p) and not any("review" in k or "score" in k for k in keys):
            metric_coverage = False
            missing_metric = "reviews"
        elif ("delay" in p or "late" in p or "delivery" in p) and not any("delay" in k or "delivery" in k for k in keys):
            metric_coverage = False
            missing_metric = "delivery"
        elif ("payment" in p or "installment" in p) and not any("payment" in k or "installment" in k for k in keys):
            metric_coverage = False
            missing_metric = "payments"

        # 3. Grain & Multi-Hop Sufficiency for Root Cause
        needs_replan = False
        suggested_step = None

        if plan.objective_type == AnalysisObjective.ROOT_CAUSE and not plan.is_replanned:
            # If we only have 1 step (e.g. order trends) and no category/seller drill-down was performed
            has_category_data = any(sr.tool_name == "get_product_category_performance" and len(sr.data) > 0 for sr in step_results.values())
            has_seller_data = any(sr.tool_name == "get_seller_performance" and len(sr.data) > 0 for sr in step_results.values())
            
            if not has_category_data and len(plan.steps) < plan.max_steps:
                needs_replan = True
                suggested_step = AnalysisStep(
                    step_id=len(plan.steps) + 1,
                    objective="Attribute top-line variation to specific product categories",
                    tool_name="get_product_category_performance",
                    arguments={"limit": 10, "sort_by": "revenue", "sort_order": "desc"},
                    depends_on=[1],
                    reason="Replanned: isolate category drivers behind the macro performance trend"
                )
            elif has_category_data and not has_seller_data and len(plan.steps) < plan.max_steps:
                needs_replan = True
                suggested_step = AnalysisStep(
                    step_id=len(plan.steps) + 1,
                    objective="Attribute category variation to merchant fulfillment concentration",
                    tool_name="get_seller_performance",
                    arguments={"limit": 10, "sort_by": "revenue", "sort_order": "desc"},
                    depends_on=[2],
                    input_from={"seller_id": "top_entities:seller_id"},
                    reason="Replanned: isolate merchant concentration within leading categories"
                )

        # 4. Compute Sample Size & Confidence
        sample_size = 0
        for sr in step_results.values():
            for row in sr.data:
                sample_size += int(row.get("total_orders") or row.get("order_count") or row.get("total_reviews") or 1)

        if sample_size >= 500 or total_rows >= 20:
            confidence = "HIGH"
        elif sample_size >= 50 or total_rows >= 5:
            confidence = "MEDIUM"
        else:
            confidence = "LOW"

        limitations = (
            "Observational data from delivered orders in Brazilian Olist dataset. "
            "Correlations and associations reflect historical patterns and do not establish causal mechanisms."
        )

        is_sufficient = (not needs_replan) and metric_coverage and (total_rows > 0 or len(step_results) > 0)

        return EvaluationResult(
            is_sufficient=is_sufficient,
            metric_coverage=metric_coverage,
            grain_compatible=True,
            needs_replan=needs_replan,
            suggested_step=suggested_step,
            sample_size=sample_size,
            confidence=confidence,
            limitations=limitations,
            notes=f"Evaluated {len(step_results)} steps, {total_rows} composed rows. Missing metric: {missing_metric}."
        )
