import json
import logging
from backend.agents.interface import ILLMAgent
from backend.models.agent_response import AgentResponse
from backend.models.query_plan import QueryPlan
from backend.core.validator import QueryPlanValidator
from backend.agents.parameter_resolver import ParameterResolver
from backend.mcp.client import mcp_client
from backend.analytics.chart_selector import ChartSelector
from backend.analytics.chart_builder import ChartBuilder
from backend.analytics.insight_engine import InsightEngine
from backend.analytics.result_composer import ResultComposer

logger = logging.getLogger(__name__)

class FallbackAgent(ILLMAgent):
    async def query(self, prompt: str, context: dict) -> AgentResponse:
        prompt_lower = prompt.lower()
        
        # Guardrail: Out of domain
        if ParameterResolver.is_out_of_domain(prompt_lower):
            return AgentResponse(
                status="SUCCESS",
                query=prompt,
                data=[],
                insight="This query is outside the scope of the E-commerce dataset (e.g. stock prices, demographics).",
                query_context={"agent": "FallbackAgent", "reason": "out_of_domain"}
            )
            
        from_date, to_date, assumption = ParameterResolver.resolve_dates(prompt)
        assumptions = [assumption]
        sort_args = ParameterResolver.resolve_sorting(prompt)
        
        # We might generate one or multiple plans
        plans = []
        
        # Check if context provides inherited follow-up plan
        inherited = context.get("inherited") if context else None
        if inherited and inherited.get("is_follow_up"):
            plans.append(QueryPlan(tool_name=inherited["inherited_tool"], arguments=inherited["inherited_args"]))
            if inherited.get("previous_query"):
                assumptions.append(f"Follow-up to previous query: '{inherited['previous_query']}'")
        # Keyword-based deterministic routing
        elif "compare review" in prompt_lower and "volume" in prompt_lower:
            # Multi-tool query 1
            plans.append(QueryPlan(tool_name="get_product_category_performance", arguments={"limit": 5, "sort_by": "volume"}))
            plans.append(QueryPlan(tool_name="get_customer_review_analysis", arguments={"group_by": "category"}))
        elif "monthly orders" in prompt_lower and "review" in prompt_lower:
            # Multi-tool query 2
            plans.append(QueryPlan(tool_name="get_order_trends", arguments={"metric": "orders", "group_by": "month", "from_date": from_date, "to_date": to_date}))
            plans.append(QueryPlan(tool_name="get_customer_review_analysis", arguments={"group_by": "month", "from_date": from_date, "to_date": to_date}))
        elif "faster delivery" in prompt_lower and "review" in prompt_lower:
            # Multi-tool query 3
            plans.append(QueryPlan(tool_name="get_seller_performance", arguments={"limit": 100, "sort_by": "delivery_speed"}))
            plans.append(QueryPlan(tool_name="get_customer_review_analysis", arguments={"group_by": "seller"}))
        elif "delivery delay" in prompt_lower and "review" in prompt_lower and "state" in prompt_lower:
            # Multi-tool query 4
            plans.append(QueryPlan(tool_name="get_delivery_performance", arguments={"group_by": "state", "sort_by": "avg_delay", "sort_order": "desc"}))
            plans.append(QueryPlan(tool_name="get_customer_review_analysis", arguments={"group_by": "state"}))
        elif "seller" in prompt_lower:
            state = ParameterResolver.extract_state(prompt)
            args = {"limit": 10, "sort_by": "revenue"}
            if state: args["state"] = state
            plans.append(QueryPlan(tool_name="get_seller_performance", arguments=args))
        elif "product" in prompt_lower or "category" in prompt_lower or "categories" in prompt_lower:
            cats = []
            if "electronics" in prompt_lower:
                cats.extend(ParameterResolver.resolve_category("electronics"))
            sort_by = "volume" if ("volume" in prompt_lower or "order" in prompt_lower) else "revenue"
            plans.append(QueryPlan(tool_name="get_product_category_performance", arguments={"limit": 10, "sort_by": sort_by, "sort_order": "desc", "categories": cats}))
        elif "payment" in prompt_lower or "credit card" in prompt_lower or "boleto" in prompt_lower:
            plans.append(QueryPlan(tool_name="get_payment_breakdown", arguments={"from_date": from_date, "to_date": to_date}))
        elif "delivery" in prompt_lower or "delay" in prompt_lower or "on time" in prompt_lower or "on-time" in prompt_lower:
            sort = sort_args.get("sort_order", "asc")
            plans.append(QueryPlan(tool_name="get_delivery_performance", arguments={"group_by": "state", "sort_by": "on_time_rate", "sort_order": sort}))
        elif "review" in prompt_lower or "rating" in prompt_lower or "score" in prompt_lower:
            plans.append(QueryPlan(tool_name="get_customer_review_analysis", arguments={"group_by": "overall"}))
        elif "revenue" in prompt_lower or "trend" in prompt_lower or "order" in prompt_lower:
            plans.append(QueryPlan(tool_name="get_order_trends", arguments={"metric": "both", "group_by": "month", "from_date": from_date, "to_date": to_date}))
        else:
            plans.append(QueryPlan(tool_name="get_order_trends", arguments={"metric": "orders", "group_by": "month", "from_date": from_date, "to_date": to_date}))
            
        # Execute tools
        raw_responses = []
        plan_dicts = []
        for plan in plans:
            try:
                validated = QueryPlanValidator.validate(plan)
                plan_dicts.append(validated.model_dump())
                resp = await mcp_client.call_tool(validated.tool_name, validated.arguments)
                data = []
                if resp and hasattr(resp, 'content') and len(resp.content) > 0:
                    parsed = json.loads(resp.content[0].text)
                    if parsed.get("success"):
                        data = parsed.get("data", [])
                
                raw_responses.append(AgentResponse(
                    status="SUCCESS",
                    query=prompt,
                    data=data,
                    query_context={"plan": validated.model_dump()}
                ))
            except Exception as e:
                logger.error(f"Error executing plan {plan}: {e}")
                
        # Compose results
        composed = ResultComposer.compose(raw_responses)
        data = composed.data if composed else []
        
        # Guardrail: Empty results
        if not data:
            return AgentResponse(
                status="SUCCESS",
                query=prompt,
                data=[],
                insight="The query produced empty results after filtering.",
                assumptions=assumptions,
                query_context={"agent": "FallbackAgent"}
            )
            
        # Rule-based fallback MUST always produce a bar chart
        # So we override ChartSelector's type to a bar type.
        # We can still use ChartSelector to get the X and Y keys.
        primary_spec, _, chart_type_str, chart_just = ChartSelector.select_charts(data, plan_dicts[0])
        if primary_spec:
            primary_spec["type"] = "bar" # FORCE BAR CHART
            
        chart_config = ChartBuilder.build(primary_spec, data) if primary_spec else None
        insight = InsightEngine.generate_insight(data, plan_dicts[0])
        
        return AgentResponse(
            status="SUCCESS",
            query=prompt,
            data=data,
            chart=chart_config,
            chart_type="bar",
            chart_justification="Fallback agent always produces a bar chart.",
            insight=insight,
            assumptions=assumptions,
            query_context={"agent": "FallbackAgent", "plans": plan_dicts}
        )
