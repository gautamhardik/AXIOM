import re
from typing import Any, Optional
from backend.models.analysis_plan import AnalysisPlan, AnalysisStep, AnalysisObjective
from backend.agents.parameter_resolver import ParameterResolver

class AnalyticalPlanner:
    """
    Decomposes user analytical inquiries into structured, executable AnalysisPlans.
    Determines investigation objectives and establishes step dependencies.
    """

    @classmethod
    def classify_objective(cls, prompt: str) -> AnalysisObjective:
        p = prompt.lower()
        if re.search(r"\b(why\b|what (drove|caused|explain)|root cause|reason for)\b", p):
            return AnalysisObjective.ROOT_CAUSE
        if re.search(r"\b(affect|relat(ion|ed|ionship)|correlat|impact of|influence|associate)\b", p):
            return AnalysisObjective.RELATIONSHIP
        if re.search(r"\b(compare|versus|vs\.?|difference between)\b", p):
            return AnalysisObjective.COMPARISON
        if re.search(r"\b(and also|along with|combined with|revenue and (rating|review))\b", p):
            return AnalysisObjective.MULTI_DIMENSIONAL
        if re.search(r"\b(top|bottom|best|worst|highest|lowest|fastest|slowest)\b", p):
            return AnalysisObjective.RANKING
        if re.search(r"\b(trend|over time|growth|monthly|quarterly|yearly|evolution)\b", p):
            return AnalysisObjective.TREND
        return AnalysisObjective.DIRECT

    @classmethod
    def create_plan(cls, prompt: str, context: Optional[dict[str, Any]] = None) -> AnalysisPlan:
        context = context or {}
        objective = cls.classify_objective(prompt)
        p = prompt.lower()
        
        from_date, to_date = ParameterResolver.extract_dates(prompt)
        state = ParameterResolver.extract_state(prompt)
        categories = ParameterResolver.extract_categories(prompt)
        limit = ParameterResolver.extract_limit(prompt) or 10

        # Inherit parameters from context if follow-up
        inherited = context.get("inherited", {})
        if inherited and inherited.get("is_follow_up"):
            inh_args = inherited.get("inherited_args", {})
            if not from_date and "from_date" in inh_args:
                from_date, to_date = inh_args.get("from_date"), inh_args.get("to_date")
            if not state and "state" in inh_args:
                state = inh_args.get("state")
            if not categories and "categories" in inh_args:
                categories = inh_args.get("categories")

        steps: list[AnalysisStep] = []

        # 1. ROOT CAUSE INVESTIGATION
        if objective == AnalysisObjective.ROOT_CAUSE:
            hypothesis = "Performance variation driven by volume/AOV shift, followed by category and seller distribution."
            # Step 1: Temporal metric trend (orders & revenue)
            t1_args = {"metric": "both", "group_by": "month"}
            if from_date and to_date:
                t1_args["from_date"], t1_args["to_date"] = from_date, to_date
            if state:
                t1_args["state"] = state
            steps.append(AnalysisStep(
                step_id=1,
                objective="Analyze baseline revenue and order volume trajectory over time",
                tool_name="get_order_trends",
                arguments=t1_args,
                expected_output="period",
                reason="Decompose top-line movements into order volume and AOV"
            ))

            # Step 2: Category contribution breakdown
            t2_args = {"limit": 10, "sort_by": "revenue", "sort_order": "desc"}
            if categories:
                t2_args["categories"] = categories
            steps.append(AnalysisStep(
                step_id=2,
                objective="Identify which product categories drove the observed variation",
                tool_name="get_product_category_performance",
                arguments=t2_args,
                depends_on=[1],
                expected_output="category",
                reason="Attain categorical attribution for the overall performance change"
            ))

            # Step 3: Seller contribution or review signals
            if "review" in p or "satisfaction" in p or "rating" in p:
                steps.append(AnalysisStep(
                    step_id=3,
                    objective="Inspect customer review scores across categories",
                    tool_name="get_customer_review_analysis",
                    arguments={"group_by": "category"},
                    depends_on=[2],
                    input_from={"category": "top_entities:category"},
                    expected_output="category",
                    reason="Verify whether sentiment or product quality contributed to performance change"
                ))
            else:
                steps.append(AnalysisStep(
                    step_id=3,
                    objective="Identify merchant fulfillment concentration and delivery metrics",
                    tool_name="get_seller_performance",
                    arguments={"limit": 10, "sort_by": "revenue"},
                    depends_on=[1, 2],
                    expected_output="seller_id",
                    reason="Check whether specific top sellers drove the revenue decline"
                ))

            return AnalysisPlan(
                goal=f"Root-cause investigation: {prompt}",
                objective_type=objective,
                steps=steps,
                hypothesis=hypothesis
            )

        # 2. RELATIONSHIP / HYPOTHESIS TESTING
        if objective == AnalysisObjective.RELATIONSHIP:
            if "delivery" in p and ("review" in p or "rating" in p or "score" in p):
                steps.append(AnalysisStep(
                    step_id=1,
                    objective="Retrieve state-level delivery speed and delay rates",
                    tool_name="get_delivery_performance",
                    arguments={"group_by": "state"},
                    expected_output="group",
                    reason="Measure independent variable (delivery timeliness) across regional groups"
                ))
                steps.append(AnalysisStep(
                    step_id=2,
                    objective="Retrieve state-level customer review scores",
                    tool_name="get_customer_review_analysis",
                    arguments={"group_by": "state"},
                    depends_on=[1],
                    expected_output="group",
                    reason="Measure dependent variable (review score) on matching regional groups"
                ))
            elif "seller" in p and ("rating" in p or "revenue" in p or "review" in p):
                s_args = {"limit": limit, "sort_by": "revenue"}
                if state:
                    s_args["state"] = state
                steps.append(AnalysisStep(
                    step_id=1,
                    objective="Retrieve top sellers with revenue, fulfillment volume, delivery speed, and ratings",
                    tool_name="get_seller_performance",
                    arguments=s_args,
                    expected_output="seller_id",
                    reason="Evaluate seller revenue correlation with customer satisfaction ratings"
                ))
            else:
                steps.append(AnalysisStep(
                    step_id=1,
                    objective="Analyze category volume and review satisfaction correlation",
                    tool_name="get_product_category_performance",
                    arguments={"limit": limit, "sort_by": "revenue"},
                    expected_output="category",
                    reason="Measure relationship between category size and product quality"
                ))

            return AnalysisPlan(
                goal=f"Relationship analysis: {prompt}",
                objective_type=objective,
                steps=steps,
                hypothesis="Testing association without assuming causality"
            )

        # 3. MULTI-DIMENSIONAL / COMPARISON
        if objective in (AnalysisObjective.COMPARISON, AnalysisObjective.MULTI_DIMENSIONAL):
            prev_tool = inherited.get("inherited_tool") if inherited else None
            is_cat_context = ("category" in p or "product" in p or bool(categories) or prev_tool == "get_product_category_performance")
            if "review" in p or "rating" in p:
                if is_cat_context:
                    c_args = {"limit": limit, "sort_by": "revenue"}
                    if categories:
                        c_args["categories"] = categories
                    steps.append(AnalysisStep(
                        step_id=1,
                        objective="Retrieve product category sales performance",
                        tool_name="get_product_category_performance",
                        arguments=c_args,
                        expected_output="category"
                    ))
                    steps.append(AnalysisStep(
                        step_id=2,
                        objective="Retrieve customer review ratings by product category",
                        tool_name="get_customer_review_analysis",
                        arguments={"group_by": "category"},
                        depends_on=[1],
                        input_from={"categories": "top_entities:category"},
                        expected_output="category",
                        reason="Multi-dimensional comparison of sales revenue vs customer rating"
                    ))
                elif "month" in p or "orders" in p or "trend" in p:
                    o_args = {"metric": "orders", "group_by": "month"}
                    if from_date and to_date:
                        o_args["from_date"], o_args["to_date"] = from_date, to_date
                    steps.append(AnalysisStep(
                        step_id=1,
                        objective="Retrieve monthly order volume trends",
                        tool_name="get_order_trends",
                        arguments=o_args,
                        expected_output="period"
                    ))
                    steps.append(AnalysisStep(
                        step_id=2,
                        objective="Retrieve monthly customer review sentiment",
                        tool_name="get_customer_review_analysis",
                        arguments={"group_by": "month"},
                        depends_on=[1],
                        expected_output="period",
                        reason="Temporal alignment of fulfillment velocity with customer satisfaction"
                    ))
                else:
                    d_args = {"group_by": "state"}
                    steps.append(AnalysisStep(
                        step_id=1,
                        objective="Retrieve regional delivery performance",
                        tool_name="get_delivery_performance",
                        arguments=d_args,
                        expected_output="group"
                    ))
                    steps.append(AnalysisStep(
                        step_id=2,
                        objective="Retrieve regional review scores",
                        tool_name="get_customer_review_analysis",
                        arguments={"group_by": "state"},
                        depends_on=[1],
                        expected_output="group"
                    ))
            elif "delivery" in p or "delay" in p or "slow" in p or "shipping" in p:
                d_args = {"group_by": "state", "sort_by": "avg_delay", "sort_order": "desc"}
                steps.append(AnalysisStep(
                    step_id=1,
                    objective="Retrieve regional delivery delays for state comparison",
                    tool_name="get_delivery_performance",
                    arguments=d_args,
                    expected_output="state"
                ))
            elif "seller" in p or "merchant" in p or "vendor" in p:
                s_args = {"limit": limit, "sort_by": "revenue"}
                if state: s_args["state"] = state
                steps.append(AnalysisStep(
                    step_id=1,
                    objective="Retrieve merchant sales ranking",
                    tool_name="get_seller_performance",
                    arguments=s_args,
                    expected_output="seller_id"
                ))
            elif any(k in p for k in ["order", "revenue", "sales", "trend", "volume", "month", "quarter", "year", "growth", "dough", "earnings", "gross"]):
                # Direct comparison on orders / revenue
                t_args = {"metric": "both", "group_by": "month"}
                if from_date and to_date:
                    t_args["from_date"], t_args["to_date"] = from_date, to_date
                if state:
                    t_args["state"] = state
                steps.append(AnalysisStep(
                    step_id=1,
                    objective="Compare order and revenue trajectory",
                    tool_name="get_order_trends",
                    arguments=t_args,
                    expected_output="period"
                ))

            return AnalysisPlan(
                goal=f"Multi-dimensional analysis: {prompt}",
                objective_type=objective,
                steps=steps
            )

        # 4. DIRECT, TREND, OR RANKING (Single-Step Targeted Plan)
        # Determine appropriate tool based on entities
        if "seller" in p or "merchant" in p:
            s_args = {"limit": limit, "sort_by": "delivery_speed" if ("delivery" in p or "fast" in p or "slow" in p) else "revenue"}
            if state:
                s_args["state"] = state
            if "worst" in p or "slowest" in p or "poor" in p:
                s_args["sort_order"] = "asc" if "delivery" in p else "asc"
            steps.append(AnalysisStep(
                step_id=1,
                objective="Retrieve seller performance metrics",
                tool_name="get_seller_performance",
                arguments=s_args,
                expected_output="seller_id"
            ))
        elif "payment" in p or "credit card" in p or "boleto" in p or "voucher" in p:
            steps.append(AnalysisStep(
                step_id=1,
                objective="Retrieve payment method value and transaction share",
                tool_name="get_payment_breakdown",
                arguments={},
                expected_output="payment_type"
            ))
        elif "delivery" in p or "shipping" in p or "on-time" in p or "delay" in p:
            d_args = {"group_by": "state" if ("state" in p or state) else "overall"}
            if state:
                d_args["state"] = state
            steps.append(AnalysisStep(
                step_id=1,
                objective="Retrieve delivery timeliness and delay rates",
                tool_name="get_delivery_performance",
                arguments=d_args,
                expected_output="group"
            ))
        elif "category" in p or "categories" in p or "product" in p or categories:
            sort_by = "volume" if ("volume" in p or "orders" in p or "units" in p) else "revenue"
            sort_order = "asc" if ("worst" in p or "lowest" in p) else "desc"
            c_args = {"limit": limit, "sort_by": sort_by, "sort_order": sort_order}
            if categories:
                c_args["categories"] = categories
            steps.append(AnalysisStep(
                step_id=1,
                objective="Retrieve product category performance",
                tool_name="get_product_category_performance",
                arguments=c_args,
                expected_output="category"
            ))
        elif "review" in p or "rating" in p or "score" in p or "satisfaction" in p:
            group_by = "month" if ("month" in p or "trend" in p) else ("state" if state else "overall")
            steps.append(AnalysisStep(
                step_id=1,
                objective="Retrieve customer review analysis",
                tool_name="get_customer_review_analysis",
                arguments={"group_by": group_by},
                expected_output="period" if group_by == "month" else "overall"
            ))
        elif any(k in p for k in ["order", "revenue", "sales", "trend", "volume", "month", "quarter", "year", "growth", "dough", "earnings", "gross", "evolution"]):
            # Order or revenue trends
            metric = "orders" if ("order" in p or "volume" in p) and "revenue" not in p and "sales" not in p else ("revenue" if ("revenue" in p or "sales" in p) and "order" not in p else "both")
            group_by = "quarter" if "quarter" in p else ("year" if "year" in p else "month")
            t_args = {"metric": metric, "group_by": group_by}
            if from_date and to_date:
                t_args["from_date"], t_args["to_date"] = from_date, to_date
            if state:
                t_args["state"] = state
            steps.append(AnalysisStep(
                step_id=1,
                objective=f"Retrieve {group_by} {metric} trends",
                tool_name="get_order_trends",
                arguments=t_args,
                expected_output="period"
            ))

        return AnalysisPlan(
            goal=f"Direct query: {prompt}",
            objective_type=objective,
            steps=steps
        )

    @classmethod
    def replan(cls, prompt: str, plan: AnalysisPlan, step_results: dict[int, Any], missing_evidence: str) -> AnalysisPlan:
        """
        Refines an existing plan when the AnalyticalEvaluator indicates missing evidence.
        Appends bounded follow-up steps.
        """
        new_plan = plan.model_copy(deep=True)
        new_plan.is_replanned = True
        next_step_id = max(s.step_id for s in new_plan.steps) + 1 if new_plan.steps else 1

        if "category" in missing_evidence.lower() and not any(s.tool_name == "get_product_category_performance" for s in new_plan.steps):
            new_plan.steps.append(AnalysisStep(
                step_id=next_step_id,
                objective="Evaluate category-level attribution for observed metric shift",
                tool_name="get_product_category_performance",
                arguments={"limit": 5, "sort_by": "revenue"},
                reason="Evaluator identified category attribution gap"
            ))
        elif "delivery" in missing_evidence.lower() and not any(s.tool_name == "get_delivery_performance" for s in new_plan.steps):
            new_plan.steps.append(AnalysisStep(
                step_id=next_step_id,
                objective="Evaluate regional delivery delays as a contributing factor",
                tool_name="get_delivery_performance",
                arguments={"group_by": "state"},
                reason="Evaluator identified logistics delay gap"
            ))
        elif "review" in missing_evidence.lower() and not any(s.tool_name == "get_customer_review_analysis" for s in new_plan.steps):
            new_plan.steps.append(AnalysisStep(
                step_id=next_step_id,
                objective="Evaluate customer review scores for satisfaction signals",
                tool_name="get_customer_review_analysis",
                arguments={"group_by": "category"},
                reason="Evaluator identified customer sentiment gap"
            ))
        
        return new_plan
