import json
import logging
import asyncio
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
        return await self._query_internal(prompt, context)

    async def _query_internal(self, prompt: str, context: dict) -> AgentResponse:
        prompt_lower = prompt.lower()
        
        # Step 0: Conversational / Greeting / Identity check
        clean_p = prompt.strip().lower().rstrip("!?.")
        conversational_phrases = [
            "hello", "hi", "hey", "how are you", "who are you", "what do you do", "what can you do",
            "thank you", "thanks", "good morning", "good afternoon", "good evening", "bye", "goodbye",
            "what are you", "help me", "how do you work"
        ]
        if any(clean_p == phrase or clean_p.startswith(phrase + " ") for phrase in conversational_phrases):
            return AgentResponse(
                status="SUCCESS",
                query=prompt,
                data=[],
                chart=None,
                chart_type=None,
                insight=(
                    "Hello! I'm PISTA, your e-commerce business analytics partner for the Olist dataset (2016–2018).\n\n"
                    "I can analyze:\n"
                    "• Revenue & sales trends (monthly, quarterly, yearly)\n"
                    "• Top/bottom product categories by volume or revenue\n"
                    "• Seller performance, delivery times, and fulfillment speed\n"
                    "• Delivery delay rates and regional shipping performance\n"
                    "• Customer review satisfaction and rating distributions\n"
                    "• Payment method breakdown across credit card, boleto, voucher, and debit\n\n"
                    "What would you like to explore?"
                ),
                query_context={"agent": "FallbackAgent", "type": "conversational"}
            )

        # Step 0b: Semantic Catalog Boundary Check via CatalogGuard
        from backend.core.catalog_guard import CatalogGuard
        is_untracked, reason = CatalogGuard.check(prompt)
        if is_untracked:
            return AgentResponse(
                status="SUCCESS",
                query=prompt,
                data=[],
                chart=None,
                chart_type=None,
                insight=reason,
                query_context={"agent": "FallbackAgent", "reason": "untracked_domain"}
            )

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
        # Step 1: If inherited follow-up provided a plan, proceed with it unless user specifically asked another domain
        if plans:
            pass
        elif any(k in prompt_lower for k in ["last year", "latest year", "years of", "date range", "dataset cover", "timeframe", "earliest", "what years"]):
            plans.append(QueryPlan(tool_name="get_dataset_metadata", arguments={}))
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
        elif any(k in prompt_lower for k in ["seller", "merchant", "vendor", "retailer"]):
            state = ParameterResolver.extract_state(prompt)
            limit = ParameterResolver.extract_limit(prompt) or 10
            sort_by = "revenue"
            if "speed" in prompt_lower or "transit" in prompt_lower or "delivery" in prompt_lower:
                sort_by = "delivery_speed"
            elif "rating" in prompt_lower or "review" in prompt_lower or "satisfaction" in prompt_lower:
                sort_by = "rating"
            elif "order" in prompt_lower or "volume" in prompt_lower:
                sort_by = "orders"
            args = {"limit": limit, "sort_by": sort_by}
            if state: args["state"] = state
            plans.append(QueryPlan(tool_name="get_seller_performance", arguments=args))
        elif any(k in prompt_lower for k in ["product", "category", "categories", "catergories", "cash cow", "flop", "flopping", "item"]):
            cats = []
            if "electronics" in prompt_lower or "electornics" in prompt_lower:
                cats.extend(ParameterResolver.resolve_category("electronics"))
            limit = ParameterResolver.extract_limit(prompt) or 10
            sort_by = "volume" if ("volume" in prompt_lower or "order" in prompt_lower) else "revenue"
            if "rating" in prompt_lower or "review" in prompt_lower or "flop" in prompt_lower:
                sort_by = "rating"
            sort_order = "asc" if ("flop" in prompt_lower or "bad" in prompt_lower or "worst" in prompt_lower) else "desc"
            plans.append(QueryPlan(tool_name="get_product_category_performance", arguments={"limit": limit, "sort_by": sort_by, "sort_order": sort_order, "categories": cats}))
        elif any(k in prompt_lower for k in ["payment", "credit card", "boleto", "voucher", "installment", "pyament"]):
            plans.append(QueryPlan(tool_name="get_payment_breakdown", arguments={"from_date": from_date, "to_date": to_date}))
        elif any(k in prompt_lower for k in ["delivery", "delay", "delivry", "delays", "slow", "shipping", "transit", "on time", "on-time", "freight"]):
            sort = sort_args.get("sort_order", "asc")
            if "delay" in prompt_lower or "slow" in prompt_lower or "lagging" in prompt_lower:
                sort_by = "avg_delay"
                sort = "desc"
            else:
                sort_by = "on_time_rate"
            plans.append(QueryPlan(tool_name="get_delivery_performance", arguments={"group_by": "state", "sort_by": sort_by, "sort_order": sort}))
        elif any(k in prompt_lower for k in ["review", "rating", "score", "sentiment", "satisfaction", "unhappy", "pissed", "feedback"]):
            plans.append(QueryPlan(tool_name="get_customer_review_analysis", arguments={"group_by": "overall"}))
        elif any(k in prompt_lower for k in ["revenue", "revnue", "revnu", "trend", "order", "ordrs", "sales", "dough", "earnings", "gross", "volume"]):
            state = ParameterResolver.extract_state(prompt)
            metric = "orders" if ("order" in prompt_lower and "revenue" not in prompt_lower and "sales" not in prompt_lower) else ("revenue" if ("revenue" in prompt_lower or "sales" in prompt_lower) and "order" not in prompt_lower else "both")
            group_by = "quarter" if "quarter" in prompt_lower else ("year" if "year" in prompt_lower else "month")
            args = {"metric": metric, "group_by": group_by, "from_date": from_date, "to_date": to_date}
            if state: args["state"] = state
            plans.append(QueryPlan(tool_name="get_order_trends", arguments=args))
        else:
            # Capability-boundary response: do NOT fall back to get_order_trends or fabricate charts
            return AgentResponse(
                status="SUCCESS",
                query=prompt,
                data=[],
                chart=None,
                chart_type=None,
                insight=(
                    "This query is outside the 6 analytical domains supported by the Olist e-commerce analytics system.\n\n"
                    "Supported capabilities include:\n"
                    "• Order and revenue trends over time (`get_order_trends`)\n"
                    "• Product category sales, revenue, and ratings (`get_product_category_performance`)\n"
                    "• Seller metrics, fulfillment speed, and ratings (`get_seller_performance`)\n"
                    "• Delivery timeliness, delays, and state logistics (`get_delivery_performance`)\n"
                    "• Customer satisfaction and review scores (`get_customer_review_analysis`)\n"
                    "• Payment method breakdown and installments (`get_payment_breakdown`)"
                ),
                query_context={"agent": "FallbackAgent", "reason": "unsupported_or_unrecognized_query"}
            )
            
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
            
        # Rule-based fallback MUST always produce a bar chart (acceptance test requirement)
        primary_spec, _, chart_type_str, chart_just = ChartSelector.select_charts(data, plan_dicts[0])
        if primary_spec:
            if primary_spec.get("type") == "dual_axis_line":
                # For dual_axis_line, x is the entity, y1 is the primary metric
                primary_spec = {
                    "type": "bar",
                    "x": primary_spec.get("x", "seller_id"),
                    "y": primary_spec.get("y1", "revenue")
                }
            else:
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
