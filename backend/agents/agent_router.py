import logging
import json
from backend.core.config import settings
from backend.agents.llm_agent import LLMAgent
from backend.agents.fallback_agent import FallbackAgent
from backend.agents.planner import AnalyticalPlanner
from backend.agents.multi_hop_executor import MultiHopExecutor
from backend.agents.evaluator import AnalyticalEvaluator
from backend.agents.clarification_engine import ClarificationEngine
from backend.analytics.root_cause_analyzer import RootCauseAnalyzer
from backend.core.self_verifier import SelfVerifier
from backend.core.session_store import session_store
from backend.models.analysis_plan import AnalysisObjective, AnalysisPlan
from backend.models.agent_response import AgentResponse
from backend.models.intent import IntentChannel
from backend.agents.intent_classifier import IntentClassifier
from backend.models.analytical_state import AnalyticalState, TemporalBounds, SpatialBounds, ActiveEntities

logger = logging.getLogger(__name__)


class AgentRouter:
    """
    Central orchestration hub for the Advanced Analytics Copilot.
    Routes queries through:
      1. ClarificationEngine  – ambiguity detection
      2. AnalyticalPlanner    – multi-step plan decomposition
      3. MultiHopExecutor     – sequential MCP tool execution
      4. AnalyticalEvaluator  – evidence sufficiency & bounded replanning
      5. RootCauseAnalyzer    – optional mathematical decomposition
      6. SelfVerifier         – pre-response causal / numeric gate
    Falls back to LLMAgent / FallbackAgent for DIRECT / simple queries.
    """

    def __init__(self):
        self.llm_agent = LLMAgent()
        self.fallback_agent = FallbackAgent()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _build_analytical_insight(
        self,
        execution_result,
        objective_type: AnalysisObjective,
        prompt: str,
    ) -> str:
        """
        Derives a rich, non-causal narrative from a PlanExecutionResult.
        Incorporates root-cause decomposition for ROOT_CAUSE objectives.
        """
        step_results = execution_result.step_results
        composed_data = execution_result.composed_data

        if not step_results:
            return "Analytical investigation completed; no data matches the specified filters."

        parts = []

        if objective_type == AnalysisObjective.ROOT_CAUSE and len(step_results) >= 1:
            # Gather trend and category data for decomposition
            trend_data = []
            cat_data = []
            seller_data = []
            for sr in step_results.values():
                if sr.tool_name == "get_order_trends":
                    trend_data = sr.data
                elif sr.tool_name == "get_product_category_performance":
                    cat_data = sr.data
                elif sr.tool_name == "get_seller_performance":
                    seller_data = sr.data

            if trend_data:
                rca = RootCauseAnalyzer.analyze_investigation(trend_data, cat_data or None, seller_data or None)
                if rca.get("synthesis"):
                    parts.append(rca["synthesis"])

        if not parts:
            # Generic multi-step summary
            successful_steps = [sr for sr in step_results.values() if sr.success and sr.data]
            if successful_steps:
                first = successful_steps[0]
                row_count = len(first.data)
                parts.append(
                    f"Retrieved {row_count} records via {first.tool_name.replace('get_', '').replace('_', ' ').title()}."
                )
                if len(successful_steps) > 1:
                    tools_used = [sr.tool_name.replace("get_", "").replace("_", " ").title() for sr in successful_steps[1:]]
                    parts.append(f"Cross-referenced with {', '.join(tools_used)}.")

        if composed_data and not parts:
            parts.append(f"Analysis complete: {len(composed_data)} combined records available for exploration.")

        return " ".join(parts) if parts else "Analytical pipeline completed. Data is ready for inspection."

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def route_query(self, prompt: str, context: dict = None) -> AgentResponse:
        if context is None:
            context = {}

        session_id = context.get("session_id")

        # ── 0. Intent Classification Layer ───────────────────────────────────────
        classification = await IntentClassifier.classify_intent(prompt, context)
        
        if classification.channel == IntentChannel.CONVERSATIONAL:
            return AgentResponse(
                status="SUCCESS",
                query=prompt,
                data=[],
                chart=None,
                chart_type=None,
                insight="Hello! I'm PISTA, your e-commerce business analytics partner powered by the Olist Brazilian retail dataset.\n\nI can analyze:\n• Revenue & sales trends across 2016–2018\n• Top-performing product categories & volume\n• Seller performance, delivery times & delays\n• Customer review satisfaction & sentiment\n\nWhat would you like to explore today?",
                query_context={
                    "agent": "IntentClassifier",
                    "channel": "CONVERSATIONAL",
                    "options": [
                        "Show monthly revenue trends",
                        "Top 5 product categories by revenue",
                        "Which sellers have the fastest delivery?",
                        "What is our customer review score distribution?"
                    ]
                }
            )

        # Check Semantic Catalog Boundary (explicit dataset boundaries take precedence in fallback mode)
        from backend.core.catalog_guard import CatalogGuard
        is_untracked, reason = CatalogGuard.check(prompt)
        if is_untracked:
            # In LLM mode, if the question is predictive forecasting or future extrapolation, allow LLM to project
            is_predictive = any(w in prompt.lower() for w in ["predict", "forecast", "future", "next year", "next month", "next quarter", "2019", "2020"])
            if settings.current_agent_mode.lower() != "fallback" and is_predictive:
                return await self.llm_agent.query(prompt, context)
            return AgentResponse(
                status="SUCCESS",
                query=prompt,
                data=[],
                chart=None,
                chart_type=None,
                insight=reason,
                query_context={"agent": "CatalogGuard", "reason": "untracked_domain"}
            )

        if classification.channel == IntentChannel.UNSUPPORTED:
            # Let the LLM answer general/out-of-domain questions using its general knowledge (or fallback agent in fallback mode)
            if settings.current_agent_mode.lower() == "fallback":
                return await self.fallback_agent.query(prompt, context)
            return await self.llm_agent.query(prompt, context)

        if classification.channel == IntentChannel.META_EXPLANATION:
            from backend.mcp.tools import metadata as meta_tool
            meta_resp = json.loads(meta_tool.execute())
            meta_data = meta_resp.get("data", [{}])[0]
            
            earliest_d = meta_data.get("earliest_order_date", "2016-09-04").split(" ")[0]
            latest_d = meta_data.get("latest_order_date", "2018-10-17").split(" ")[0]
            latest_yr = meta_data.get("latest_year", "2018")
            years_str = ", ".join(meta_data.get("available_years", ["2016", "2017", "2018"]))
            tot_orders = meta_data.get("total_delivered_orders", 99441)
            cats = meta_data.get("product_categories_count", 73)
            sellers = meta_data.get("total_active_sellers", 3095)
            curr = meta_data.get("currency_symbol", "R$")

            insight_text = (
                f"**Database Metadata & Scope (Queried Live from SQLite)**\n\n"
                f"• **Timeframe**: **{earliest_d}** to **{latest_d}** (the last year of data is **{latest_yr}**; active years: **{years_str}**).\n"
                f"• **Delivered Orders**: **{tot_orders:,}** fulfilled orders across Brazil.\n"
                f"• **Product Catalog**: **{cats}** product categories in the verified database.\n"
                f"• **Active Sellers**: **{sellers:,}** merchants across Brazilian states.\n"
                f"• **Monetary Currency**: **Brazilian Reais ({curr})**.\n\n"
                f"What would you like to explore across these dimensions?"
            )

            return AgentResponse(
                status="SUCCESS",
                query=prompt,
                data=[meta_data],
                chart=None,
                chart_type=None,
                insight=insight_text,
                query_context={
                    "agent": "DatabaseMetadata",
                    "channel": "META_EXPLANATION",
                    "options": [
                        "Show monthly revenue trends",
                        "Top 5 product categories by revenue",
                        "Which sellers have the fastest delivery?",
                        "Show payment method breakdown"
                    ]
                }
            )

        # ── 1. Clarification gate (high-ambiguity analytical queries) ──────────
        clarification = ClarificationEngine.evaluate(prompt)
        if clarification.get("needs_clarification"):
            return AgentResponse(
                status="SUCCESS",
                query=prompt,
                data=[],
                insight=clarification["clarification_message"],
                assumptions=["Clarification requested — no data fetched yet."],
                query_context={
                    "agent": "ClarificationEngine",
                    "ambiguity_level": "HIGH",
                    "options": clarification.get("options", [])
                }
            )

        # Attach medium-ambiguity assumption disclosure
        if clarification.get("default_assumption"):
            context.setdefault("assumptions", [])
            context["assumptions"].append(clarification["default_assumption"])

        # ── 2. Semantic Catalog Boundary Check ─────────────────────────
        from backend.core.catalog_guard import CatalogGuard
        is_untracked, reason = CatalogGuard.check(prompt)
        if is_untracked:
            is_predictive = any(w in prompt.lower() for w in ["predict", "forecast", "future", "next year", "next month", "next quarter", "2019", "2020"])
            if settings.current_agent_mode.lower() != "fallback" and is_predictive:
                return await self.llm_agent.query(prompt, context)
            return AgentResponse(
                status="SUCCESS",
                query=prompt,
                data=[],
                chart=None,
                chart_type=None,
                insight=reason,
                query_context={"agent": "CatalogGuard", "reason": "untracked_domain"}
            )

        # ── 3. Conversational Follow-Up Resolution ──────────────────────
        if session_id:
            follow_up = session_store.resolve_follow_up(session_id, prompt)
            if follow_up.get("is_follow_up"):
                context["inherited"] = follow_up
                if "plans" not in context:
                    context["plans"] = [follow_up.get("inherited_args")]
            
            # Populate conversational dialogue history for cognitive LLM context
            history_rows = session_store.get_history(session_id, limit=4)
            if history_rows:
                formatted_history = []
                for turn in history_rows:
                    formatted_history.append({"role": "user", "content": turn.get("query", "")})
                    if turn.get("insight"):
                        formatted_history.append({"role": "assistant", "content": turn.get("insight", "")})
                context["history"] = formatted_history

        # ── 4. Semantic Analytics & Objective Routing ───────────────
        from backend.semantic.planner import SemanticPlanner
        from backend.mcp.semantic_tool import execute_semantic_query

        # Evaluate if prompt is an ad-hoc / cross-domain semantic query or Tier C refusal
        semantic_decision = SemanticPlanner.plan(prompt)
        if semantic_decision.destination == "refusal":
            if settings.current_agent_mode.lower() != "fallback":
                return await self.llm_agent.query(prompt, context)
            return AgentResponse(
                status="SUCCESS",
                query=prompt,
                data=[],
                chart=None,
                chart_type=None,
                insight=semantic_decision.refusal_reason or "That analysis isn't supported by PISTA's analytical security rules.",
                query_context={"agent": "SemanticPlanner", "reason": "unsupported_capability"}
            )

        if semantic_decision.destination == "semantic_query" and semantic_decision.semantic_query:
            exec_res_str = execute_semantic_query(semantic_decision.semantic_query)
            parsed_res = json.loads(exec_res_str)
            if parsed_res.get("success"):
                data = parsed_res.get("data", [])
                row_count = len(data)
                insight_text = f"Analyzed {row_count} records via PISTA's controlled semantic compiler."
                if semantic_decision.semantic_query.cohort_period_days:
                    rate = data[0].get("retention_rate_pct", 0.0) if data else 0.0
                    insight_text = f"Repeat purchase analysis within {semantic_decision.semantic_query.cohort_period_days} days: Customer retention rate is {rate}%."
                elif semantic_decision.semantic_query.calculate_distance:
                    insight_text = f"Computed representative customer-to-seller geodesic distance across {row_count} regional states."

                chart_data = None
                if data and len(data) > 0:
                    from backend.analytics.chart_selector import ChartSelector
                    from backend.analytics.chart_builder import ChartBuilder
                    plan_dict = {"tool_name": "execute_semantic_analytical_query", "arguments": {}}
                    p_spec, alt_spec, chart_type, justification = ChartSelector.select_charts(data, plan_dict)
                    if p_spec:
                        spec_to_build = p_spec[0] if isinstance(p_spec, list) else p_spec
                        chart_built = ChartBuilder.build(spec_to_build, data)
                        chart_data = {"spec": spec_to_build, "chart_js": chart_built}

                return AgentResponse(
                    status="SUCCESS",
                    query=prompt,
                    data=data,
                    chart=chart_data,
                    chart_type=chart_data["spec"]["type"] if chart_data else None,
                    insight=insight_text,
                    query_context={
                        "agent": "SemanticAnalyticsEngine",
                        "sql": parsed_res.get("metadata", {}).get("sql"),
                        "row_count": row_count
                    }
                )
            elif parsed_res.get("error"):
                err_msg = parsed_res["error"].get("message", "I couldn't safely construct that analysis.")
                return AgentResponse(
                    status="SUCCESS",
                    query=prompt,
                    data=[],
                    chart=None,
                    chart_type=None,
                    insight=err_msg,
                    query_context={"agent": "SemanticAnalyticsEngine", "error": parsed_res["error"]}
                )

        # ── 4b. High-Performance Deterministic Fast-Path ───────────────────
        # If the query is an unambiguous standard query (revenue trends, category rankings, payment breakdown,
        # seller performance, delivery metrics, reviews), route directly to deterministic tool execution (<50ms)
        # without waiting for remote LLM function-calling roundtrips!
        p_lower = prompt.lower()
        is_predictive = any(w in p_lower for w in ["predict", "forecast", "future", "next year", "next month", "2019", "2020"])
        is_why = any(w in p_lower for w in ["why", "what caused", "root cause", "drove the decline"])

        if not is_predictive and not is_why and not context.get("inherited", {}).get("is_follow_up"):
            fast_path_resp = await self.fallback_agent.query(prompt, context)
            if fast_path_resp and fast_path_resp.data and len(fast_path_resp.data) > 0:
                fast_path_resp.query_context["agent"] = "FastPathRouter"
                fast_path_resp.query_context["mode"] = "in_process_fast_path"
                
                # Apply rich ChartSelector hierarchy (preserves Line charts for time-series, Donut for payment, etc.)
                try:
                    from backend.analytics.chart_selector import ChartSelector
                    from backend.analytics.chart_builder import ChartBuilder
                    plan = fast_path_resp.query_context.get("plan") or (
                        fast_path_resp.query_context.get("plans", [{}])[0] if fast_path_resp.query_context.get("plans") else {}
                    )
                    p_spec, alt_spec, chart_type, justification = ChartSelector.select_charts(fast_path_resp.data, plan)
                    if p_spec:
                        spec_to_build = p_spec[0] if isinstance(p_spec, list) else p_spec
                        chart_built = ChartBuilder.build(spec_to_build, fast_path_resp.data)
                        fast_path_resp.chart = {"spec": spec_to_build, "chart_js": chart_built}
                        fast_path_resp.chart_type = spec_to_build.get("type", "bar")
                except Exception as ce:
                    logger.debug(f"Fast path chart selection note: {ce}")

                if session_id:
                    plan = fast_path_resp.query_context.get("plan")
                    if not plan and fast_path_resp.query_context.get("plans"):
                        plan = fast_path_resp.query_context["plans"][0]
                    from backend.models.analytical_state import AnalyticalState
                    session_store.record_turn(session_id, prompt, plan, fast_path_resp.insight, AnalyticalState(last_query=prompt))
                return SelfVerifier.verify(fast_path_resp)

        objective = AnalyticalPlanner.classify_objective(prompt)

        # For DIRECT or simple RANKING with inherited context — use existing agents
        use_analytical_pipeline = objective in {
            AnalysisObjective.ROOT_CAUSE,
            AnalysisObjective.RELATIONSHIP,
            AnalysisObjective.MULTI_DIMENSIONAL,
            AnalysisObjective.COMPARISON,
        }

        # ── 5a. Analytical Multi-Hop Pipeline ───────────────────────────
        if use_analytical_pipeline:
            try:
                plan = AnalyticalPlanner.create_plan(prompt, context)
                if not plan.steps:
                    # Check Phase 3 Semantic Analytics Engine
                    from backend.semantic.planner import SemanticPlanner
                    from backend.mcp.semantic_tool import execute_semantic_query

                    semantic_decision = SemanticPlanner.plan(prompt)
                    if semantic_decision.destination == "semantic_query" and semantic_decision.semantic_query:
                        exec_res_str = execute_semantic_query(semantic_decision.semantic_query)
                        parsed_res = json.loads(exec_res_str)
                        if parsed_res.get("success"):
                            data = parsed_res.get("data", [])
                            row_count = len(data)
                            insight_text = f"Analyzed {row_count} records via PISTA's controlled semantic compiler."
                            if semantic_decision.semantic_query.cohort_period_days:
                                rate = data[0].get("retention_rate_pct", 0.0) if data else 0.0
                                insight_text = f"Repeat purchase analysis within {semantic_decision.semantic_query.cohort_period_days} days: Customer retention rate is {rate}%."
                            elif semantic_decision.semantic_query.calculate_distance:
                                insight_text = f"Computed representative customer-to-seller geodesic distance across {row_count} regional states."

                            chart_data = None
                            if data and len(data) > 0:
                                from backend.analytics.chart_selector import ChartSelector
                                from backend.analytics.chart_builder import ChartBuilder
                                plan_dict = {"tool_name": "execute_semantic_analytical_query", "arguments": {}}
                                p_spec, alt_spec, chart_type, justification = ChartSelector.select_charts(data, plan_dict)
                                if p_spec:
                                    spec_to_build = p_spec[0] if isinstance(p_spec, list) else p_spec
                                    chart_built = ChartBuilder.build(spec_to_build, data)
                                    chart_data = {"spec": spec_to_build, "chart_js": chart_built}

                            return AgentResponse(
                                status="SUCCESS",
                                query=prompt,
                                data=data,
                                chart=chart_data,
                                chart_type=chart_data["spec"]["type"] if chart_data else None,
                                insight=insight_text,
                                query_context={
                                    "agent": "SemanticAnalyticsEngine",
                                    "sql": parsed_res.get("metadata", {}).get("sql"),
                                    "row_count": row_count
                                }
                            )
                        elif parsed_res.get("error"):
                            err_msg = parsed_res["error"].get("message", "I couldn't safely construct that analysis.")
                            return AgentResponse(
                                status="SUCCESS",
                                query=prompt,
                                data=[],
                                chart=None,
                                chart_type=None,
                                insight=err_msg,
                                query_context={"agent": "SemanticAnalyticsEngine", "error": parsed_res["error"]}
                            )

                    if semantic_decision.destination == "refusal":
                        if settings.current_agent_mode.lower() != "fallback":
                            return await self.llm_agent.query(prompt, context)
                        return AgentResponse(
                            status="SUCCESS",
                            query=prompt,
                            data=[],
                            chart=None,
                            chart_type=None,
                            insight=semantic_decision.refusal_reason or "That analysis isn't supported by PISTA's analytical security rules.",
                            query_context={"agent": "SemanticPlanner", "reason": "unsupported_capability"}
                        )

                    # Fallback refusal
                    return AgentResponse(
                        status="SUCCESS",
                        query=prompt,
                        data=[],
                        chart=None,
                        chart_type=None,
                        insight=(
                            "This query cannot be fulfilled because it requires analytical data outside the supported MCP tools and semantic catalog.\n\n"
                            "Supported analytical domains:\n"
                            "• Orders and revenue trends (`get_order_trends`)\n"
                            "• Product category sales, revenue, and ratings (`get_product_category_performance`)\n"
                            "• Merchant and seller fulfillment metrics (`get_seller_performance`)\n"
                            "• Delivery timeliness and delay rates (`get_delivery_performance`)\n"
                            "• Customer reviews and satisfaction ratings (`get_customer_review_analysis`)\n"
                            "• Payment method breakdown (`get_payment_breakdown`)\n"
                            "• Controlled semantic multi-dimensional, cohort, and geospatial queries"
                        ),
                        query_context={"agent": "AgentRouter", "reason": "unsupported_analytical_query"}
                    )

                plan.steps = plan.steps[:plan.max_steps]  # hard bound

                execution_result = await MultiHopExecutor.execute_plan(plan, timeout_seconds=10.0)
                eval_result = AnalyticalEvaluator.evaluate(execution_result, prompt)

                # ── Bounded Replanning (max_replans=1) ──
                if eval_result.needs_replan and not plan.is_replanned and eval_result.suggested_step:
                    plan.steps.append(eval_result.suggested_step)
                    plan.is_replanned = True
                    plan.steps = plan.steps[:plan.max_steps]  # re-enforce bound
                    execution_result = await MultiHopExecutor.execute_plan(plan, timeout_seconds=10.0)
                    eval_result = AnalyticalEvaluator.evaluate(execution_result, prompt)

                # Build response from execution result
                insight = self._build_analytical_insight(execution_result, objective, prompt)
                composed = execution_result.composed_data

                # Fallback to primary step data if composed is empty
                if not composed:
                    for sr in execution_result.step_results.values():
                        if sr.success and sr.data:
                            composed = sr.data
                            break

                # Select chart from primary tool
                primary_step_result = next(
                    (sr for sr in execution_result.step_results.values() if sr.success and sr.data),
                    None
                )
                chart_data = None
                if primary_step_result and composed:
                    from backend.analytics.chart_selector import ChartSelector
                    from backend.analytics.chart_builder import ChartBuilder
                    plan_dict = {"tool_name": primary_step_result.tool_name, "arguments": primary_step_result.arguments}
                    p_spec, alt_spec, chart_type, justification = ChartSelector.select_charts(composed, plan_dict)
                    if p_spec:
                        spec_to_build = p_spec[0] if isinstance(p_spec, list) else p_spec
                        chart_built = ChartBuilder.build(spec_to_build, composed)
                        chart_data = {"spec": spec_to_build, "chart_js": chart_built}

                # Build evidence note for eval confidence
                limitations = eval_result.limitations or ""
                if eval_result.default_assumption if hasattr(eval_result, "default_assumption") else False:
                    limitations += f" {eval_result.default_assumption}"

                resp = AgentResponse(
                    status="SUCCESS",
                    query=prompt,
                    data=composed,
                    chart=chart_data,
                    chart_type=chart_data["spec"]["type"] if chart_data else None,
                    insight=insight,
                    assumptions=context.get("assumptions") or (
                        [f"Observational data; {limitations}"] if limitations else None
                    ),
                    query_context={
                        "agent": "AnalyticalPipeline",
                        "objective": objective.value,
                        "steps_executed": len(execution_result.step_results),
                        "is_sufficient": eval_result.is_sufficient,
                        "confidence": eval_result.confidence,
                        "sample_size": eval_result.sample_size,
                        "replanned": plan.is_replanned,
                        "total_execution_ms": execution_result.total_execution_time_ms,
                    }
                )

                # Record session
                if session_id:
                    primary_plan_dict = None
                    if primary_step_result:
                        primary_plan_dict = {"tool_name": primary_step_result.tool_name, "arguments": primary_step_result.arguments}
                    # ── State Machine Commitment ──
                    next_state = None
                    if context.get("inherited") and context["inherited"].get("new_state"):
                        next_state = context["inherited"]["new_state"]
                    else:
                        next_state = AnalyticalState(
                            active_objective=objective.value,
                            investigation_stage="CONCLUSION" if eval_result.is_sufficient else "DRIVER_IDENTIFICATION"
                        )
                        # We could optionally parse constraints here, but they are fresh
                        from backend.agents.state_machine import AnalyticalStateMachine
                        extracted = AnalyticalStateMachine.extract_constraints(prompt)
                        next_state.spatial_bounds = SpatialBounds(state=extracted["state"])
                        next_state.temporal_bounds = TemporalBounds(from_date=extracted["from_date"], to_date=extracted["to_date"])
                        next_state.active_entities = ActiveEntities(categories=extracted["categories"])
                        
                    next_state.last_query = prompt
                    next_state.last_tool = primary_plan_dict.get("tool_name") if primary_plan_dict else None
                    
                    session_store.record_turn(session_id, prompt, primary_plan_dict, resp.insight, next_state)

                return SelfVerifier.verify(resp)

            except Exception as exc:
                logger.error(f"Analytical pipeline failed for '{prompt}': {exc}", exc_info=True)
                # Fall through to standard agent path

        # ── 5b. Standard Agent Path (DIRECT / TREND / RANKING) ─────────
        if settings.current_agent_mode.lower() == "fallback":
            resp = await self.fallback_agent.query(prompt, context)
        else:
            resp = await self.llm_agent.query(prompt, context)

        # Record session turn
        if session_id and resp and resp.status == "SUCCESS":
            plan = None
            if resp.query_context:
                plan = resp.query_context.get("plan")
                if not plan and resp.query_context.get("plans"):
                    plan = resp.query_context["plans"][0]
                resp.query_context["plan"] = plan

            # Compute next analytical state
            from backend.agents.state_machine import AnalyticalStateMachine
            from backend.models.analytical_state import AnalyticalState, SpatialBounds, TemporalBounds, ActiveEntities
            next_state = None
            if context.get("inherited") and context["inherited"].get("new_state"):
                next_state = context["inherited"]["new_state"]
            else:
                next_state = AnalyticalState()
                extracted = AnalyticalStateMachine.extract_constraints(prompt)
                next_state.spatial_bounds = SpatialBounds(state=extracted["state"])
                next_state.temporal_bounds = TemporalBounds(from_date=extracted["from_date"], to_date=extracted["to_date"])
                next_state.active_entities = ActiveEntities(categories=extracted["categories"])
            next_state.last_query = prompt
            next_state.last_tool = plan.get("tool_name") if plan else None

            session_store.record_turn(session_id, prompt, plan, resp.insight, next_state)

        return SelfVerifier.verify(resp)


agent_router = AgentRouter()
