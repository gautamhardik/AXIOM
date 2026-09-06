import logging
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

        # ── 1. Clarification gate (high-ambiguity queries) ──────────────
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
            return AgentResponse(
                status="SUCCESS",
                query=prompt,
                data=[],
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

        # ── 4. Classify objective & decide execution path ───────────────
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
                    analytical_state = {
                        "active_goal": prompt,
                        "objective_type": objective.value,
                        "active_entities": {},
                        "investigation_stage": "CONCLUSION" if eval_result.is_sufficient else "DRIVER_IDENTIFICATION"
                    }
                    session_store.record_turn(session_id, prompt, primary_plan_dict, resp.insight, analytical_state)

                return SelfVerifier.verify(resp)

            except Exception as exc:
                logger.error(f"Analytical pipeline failed for '{prompt}': {exc}", exc_info=True)
                # Fall through to standard agent path

        # ── 5b. Standard Agent Path (DIRECT / TREND / RANKING) ─────────
        if settings.AGENT_MODE.lower() == "fallback" or (context.get("inherited") and context["inherited"].get("is_follow_up")):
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
            session_store.record_turn(session_id, prompt, plan, resp.insight)

        return SelfVerifier.verify(resp)


agent_router = AgentRouter()
