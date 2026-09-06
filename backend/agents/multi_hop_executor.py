import time
import json
import logging
from typing import Any, Optional
from backend.models.analysis_plan import AnalysisPlan, AnalysisStep, StepResult, PlanExecutionResult
from backend.models.query_plan import QueryPlan
from backend.core.validator import QueryPlanValidator
from backend.mcp.client import mcp_client
from backend.analytics.result_composer import ResultComposer
from backend.models.agent_response import AgentResponse

logger = logging.getLogger(__name__)

class MultiHopExecutor:
    """
    Executes multi-step AnalysisPlans sequentially.
    Handles intermediate result dependencies and dynamically injects derived filters.
    """

    @classmethod
    def _extract_derived_input(cls, directive: str, source_data: list[dict[str, Any]]) -> Any:
        """
        Parses extraction directives, e.g.:
        - 'top_entities:category': extracts top 3 category strings
        - 'all_entities:state': extracts unique state strings
        - 'first_metric:period': extracts the first period string
        """
        if not source_data:
            return []
        
        parts = directive.split(":")
        action = parts[0]
        field = parts[1] if len(parts) > 1 else None

        if action == "top_entities" and field:
            # Extract up to 3 non-empty values
            vals = []
            for row in source_data[:3]:
                if field in row and row[field] is not None:
                    vals.append(str(row[field]))
            return vals
        elif action == "all_entities" and field:
            return list(dict.fromkeys(str(r[field]) for r in source_data if field in r and r[field]))
        elif action == "first_metric" and field:
            return source_data[0].get(field)
        
        return []

    @classmethod
    async def execute_plan(cls, plan: AnalysisPlan, timeout_seconds: float = 10.0) -> PlanExecutionResult:
        start_time = time.time()
        step_results: dict[int, StepResult] = {}
        
        for step in plan.steps:
            if time.time() - start_time > timeout_seconds:
                logger.warning(f"Plan execution timeout after {timeout_seconds}s at step {step.step_id}")
                break

            step_args = dict(step.arguments)

            # Resolve dependent dynamic inputs
            if step.input_from and step.depends_on:
                for target_arg, directive in step.input_from.items():
                    # Pick the primary dependent step
                    source_step_id = step.depends_on[0]
                    if source_step_id in step_results:
                        derived_val = cls._extract_derived_input(directive, step_results[source_step_id].data)
                        if derived_val:
                            step_args[target_arg] = derived_val

            # Validate QueryPlan
            step_start = time.time()
            try:
                qp = QueryPlan(tool_name=step.tool_name, arguments=step_args)
                validated = QueryPlanValidator.validate(qp)
                
                resp = await mcp_client.call_tool(validated.tool_name, validated.arguments)
                tool_data = []
                if resp and hasattr(resp, "content") and len(resp.content) > 0:
                    parsed = json.loads(resp.content[0].text)
                    if isinstance(parsed, dict) and "data" in parsed:
                        tool_data = parsed["data"]
                    elif isinstance(parsed, list):
                        tool_data = parsed

                elapsed_ms = (time.time() - step_start) * 1000.0
                step_results[step.step_id] = StepResult(
                    step_id=step.step_id,
                    tool_name=step.tool_name,
                    arguments=validated.arguments,
                    data=tool_data,
                    success=True,
                    execution_time_ms=round(elapsed_ms, 2)
                )
            except Exception as e:
                elapsed_ms = (time.time() - step_start) * 1000.0
                logger.error(f"Execution error on step {step.step_id} ({step.tool_name}): {e}")
                step_results[step.step_id] = StepResult(
                    step_id=step.step_id,
                    tool_name=step.tool_name,
                    arguments=step_args,
                    data=[],
                    success=False,
                    error=str(e),
                    execution_time_ms=round(elapsed_ms, 2)
                )

        # Compose multi-step results
        composed_data: list[dict[str, Any]] = []
        if len(step_results) == 1:
            first_res = list(step_results.values())[0]
            composed_data = first_res.data
        elif len(step_results) > 1:
            # Use ResultComposer to pair up multi-tool responses
            agent_responses = [
                AgentResponse(
                    status="SUCCESS" if r.success else "ERROR",
                    query="",
                    data=r.data,
                    query_context={"plan": {"tool_name": r.tool_name, "arguments": r.arguments}}
                )
                for r in step_results.values() if r.success and r.data
            ]
            if agent_responses:
                composed_agent_resp = ResultComposer.compose(agent_responses)
                composed_data = composed_agent_resp.data
            else:
                composed_data = []

        total_time_ms = (time.time() - start_time) * 1000.0
        return PlanExecutionResult(
            plan=plan,
            step_results=step_results,
            composed_data=composed_data,
            total_execution_time_ms=round(total_time_ms, 2),
            is_sufficient=len(composed_data) > 0 or len(step_results) > 0
        )
