import logging
import asyncio
import json
import time
import httpx
from backend.core.config import settings
from backend.agents.interface import ILLMAgent
from backend.models.agent_response import AgentResponse
from backend.models.query_plan import QueryPlan
from backend.core.validator import QueryPlanValidator
from backend.agents.fallback_agent import FallbackAgent
from backend.mcp.client import mcp_client
from backend.analytics.chart_selector import ChartSelector
from backend.analytics.chart_builder import ChartBuilder
from backend.analytics.insight_engine import InsightEngine
from backend.analytics.result_composer import ResultComposer

logger = logging.getLogger(__name__)

class LLMAgent(ILLMAgent):
    def __init__(self):
        self.fallback = FallbackAgent()
        self.openrouter_api_key = settings.OPENROUTER_API_KEY
        self.openrouter_model = settings.OPENROUTER_MODEL or "nvidia/nemotron-3-super-120b-a12b:free"
        self._openrouter_cooldown_until = 0.0
        self._gemini_cooldown_until = 0.0
        
        # Gemini legacy client support
        self.gemini_client = None
        if settings.GEMINI_API_KEY:
            try:
                from google import genai
                from google.genai import types
                self.gemini_client = genai.Client(api_key=settings.GEMINI_API_KEY)
                self.types = types
            except Exception as e:
                logger.error(f"Failed to init Gemini Client: {e}")

    def _get_tools(self):
        """OpenAI-compatible tools schema used by OpenRouter."""
        return [
            {
                "type": "function",
                "function": {
                    "name": "get_order_trends",
                    "description": "Get order trends over time (revenue, orders, delivery)",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "metric": {"type": "string", "enum": ["revenue", "orders", "both"], "description": "revenue, orders, or both"},
                            "group_by": {"type": "string", "enum": ["month", "quarter", "year"], "description": "month, quarter, year"},
                            "from_date": {"type": "string", "description": "Start date YYYY-MM-DD"},
                            "to_date": {"type": "string", "description": "End date YYYY-MM-DD"},
                            "state": {"type": "string", "description": "2-letter customer state code"}
                        },
                        "required": ["metric", "group_by"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "get_product_category_performance",
                    "description": "Get product category performance metrics",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "limit": {"type": "integer", "description": "Number of categories to return"},
                            "sort_by": {"type": "string", "description": "revenue, order_count, avg_review_score, avg_delivery_days"},
                            "sort_order": {"type": "string", "enum": ["asc", "desc"]},
                            "categories": {"type": "array", "items": {"type": "string"}, "description": "Filter by category names"}
                        }
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "get_seller_performance",
                    "description": "Get seller performance metrics",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "limit": {"type": "integer"},
                            "state": {"type": "string", "description": "2-letter seller state code"},
                            "sort_by": {"type": "string"},
                            "sort_order": {"type": "string", "enum": ["asc", "desc"]}
                        }
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "get_customer_review_analysis",
                    "description": "Get review score distributions and times",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "group_by": {"type": "string"},
                            "categories": {"type": "array", "items": {"type": "string"}},
                            "seller_ids": {"type": "array", "items": {"type": "string"}},
                            "state": {"type": "string"},
                            "from_date": {"type": "string"},
                            "to_date": {"type": "string"}
                        }
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "get_payment_breakdown",
                    "description": "Get payment types and value share",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "from_date": {"type": "string"},
                            "to_date": {"type": "string"}
                        }
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "get_delivery_performance",
                    "description": "Get delivery estimated vs actual on-time rates",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "group_by": {"type": "string"},
                            "state": {"type": "string"},
                            "sort_by": {"type": "string"},
                            "sort_order": {"type": "string", "enum": ["asc", "desc"]}
                        }
                    }
                }
            }
        ]

    async def _execute_with_timeout(self, prompt: str, context: dict) -> AgentResponse:
        # Intercept out-of-domain queries immediately
        from backend.agents.parameter_resolver import ParameterResolver
        if ParameterResolver.is_out_of_domain(prompt):
            return AgentResponse(
                status="SUCCESS",
                query=prompt,
                data=[],
                insight="This query is outside the scope of the E-commerce dataset (e.g. stock prices, demographics).",
                query_context={"agent": "LLMAgent", "reason": "out_of_domain"}
            )

        plans = []

        # Strategy 1: OpenRouter (Primary)
        if self.openrouter_api_key and time.time() >= self._openrouter_cooldown_until:
            try:
                headers = {
                    "Authorization": f"Bearer {self.openrouter_api_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "http://localhost:8000",
                    "X-Title": "E-Commerce Analytics Engine"
                }
                sys_content = (
                    "You are an expert Brazilian E-commerce analytics assistant (Olist dataset). "
                    "Translate the user's analytical query into one or more function calls using the available tools. "
                    "If previous query context or plans are provided, retain existing constraints (like timeframes or categories) unless the user explicitly modifies or replaces them. "
                    "Only respond in conversational text if the user asks a general greeting or non-analytical question."
                )
                messages = [{"role": "system", "content": sys_content}]
                if context:
                    if "history" in context and isinstance(context["history"], list):
                        messages.extend(context["history"])
                    elif "plans" in context and isinstance(context["plans"], list):
                        messages.append({
                            "role": "system",
                            "content": f"Previous conversation query plan: {json.dumps(context['plans'])}"
                        })
                messages.append({"role": "user", "content": prompt})

                payload = {
                    "model": self.openrouter_model,
                    "messages": messages,
                    "tools": self._get_tools(),
                    "tool_choice": "auto"
                }


                async with httpx.AsyncClient(timeout=3.5) as client:
                    resp = await client.post(
                        "https://openrouter.ai/api/v1/chat/completions",
                        headers=headers,
                        json=payload
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        choice = data["choices"][0]["message"]
                        tool_calls = choice.get("tool_calls")
                        if tool_calls:
                            for tc in tool_calls:
                                fn = tc.get("function", {})
                                fn_name = fn.get("name")
                                fn_args = fn.get("arguments", "{}")
                                if isinstance(fn_args, str):
                                    try:
                                        fn_args = json.loads(fn_args)
                                    except Exception:
                                        fn_args = {}
                                plans.append(QueryPlan(tool_name=fn_name, arguments=fn_args))
                        elif choice.get("content"):
                            return AgentResponse(
                                status="SUCCESS",
                                query=prompt,
                                data=[],
                                insight=choice.get("content"),
                                query_context={"agent": "LLMAgent", "provider": "openrouter"}
                            )
                    elif resp.status_code == 429:
                        self._openrouter_cooldown_until = time.time() + 60.0
                        logger.warning("OpenRouter rate-limited (429). Circuit breaker enabled for 60s.")
                    else:
                        logger.warning(f"OpenRouter API returned {resp.status_code}: {resp.text}")
            except Exception as e:
                logger.error(f"OpenRouter call failed: {e}")

        # Strategy 2: Gemini SDK fallback if OpenRouter failed or produced no plans
        if not plans and self.gemini_client and time.time() >= self._gemini_cooldown_until:
            try:
                gemini_tools = [{
                    "function_declarations": [t["function"] for t in self._get_tools()]
                }]
                sys_instruct = "You are an e-commerce analytics assistant. Translate the user query into tool calls."
                def _call_gemini():
                    return self.gemini_client.models.generate_content(
                        model="gemini-3.6-flash",
                        contents=prompt,
                        config=self.types.GenerateContentConfig(
                            tools=gemini_tools,
                            system_instruction=sys_instruct
                        )
                    )
                response = await asyncio.wait_for(asyncio.to_thread(_call_gemini), timeout=3.0)
                if response.function_calls:
                    for fc in response.function_calls:
                        plans.append(QueryPlan(tool_name=fc.name, arguments=fc.args))
            except Exception as e:
                err_msg = str(e)
                if "429" in err_msg or "RESOURCE_EXHAUSTED" in err_msg:
                    self._gemini_cooldown_until = time.time() + 60.0
                    logger.warning("Gemini quota exhausted (429). Circuit breaker enabled for 60s.")
                else:
                    logger.warning(f"Gemini backup failed: {e}")


        if not plans:
            # Delegate to FallbackAgent deterministic rules
            logger.info("No tool plans generated by LLM, delegating to FallbackAgent")
            return await self.fallback.query(prompt, context)

        # Execute plans via MCP Client
        raw_responses = []
        plan_dicts = []
        for plan in plans:
            try:
                validated = QueryPlanValidator.validate(plan)
                plan_dicts.append(validated.model_dump())
                resp = await mcp_client.call_tool(validated.tool_name, validated.arguments)
                tool_data = []
                if resp and hasattr(resp, 'content') and len(resp.content) > 0:
                    parsed = json.loads(resp.content[0].text)
                    if parsed.get("success"):
                        tool_data = parsed.get("data", [])
                
                raw_responses.append(AgentResponse(
                    status="SUCCESS",
                    query=prompt,
                    data=tool_data,
                    query_context={"plan": validated.model_dump()}
                ))
            except Exception as e:
                logger.error(f"Error executing LLM plan {plan}: {e}")

        # Compose multi-query results if needed
        composed = ResultComposer.compose(raw_responses)
        data = composed.data if composed else []

        assumptions = []
        _, _, date_asm = ParameterResolver.resolve_dates(prompt)
        if date_asm:
            assumptions.append(date_asm)

        if not data:
            return AgentResponse(
                status="SUCCESS",
                query=prompt,
                data=[],
                insight="The query produced empty results after filtering.",
                assumptions=assumptions,
                query_context={"agent": "LLMAgent"}
            )

        # 8-Level Chart Selection Precedence Engine & Insight Generation
        primary_spec, alt_spec, chart_type_str, chart_just = ChartSelector.select_charts(data, plan_dicts[0])
        chart_config = ChartBuilder.build(primary_spec, data) if primary_spec else None
        alt_chart_config = ChartBuilder.build(alt_spec, data) if alt_spec else None
        insight = InsightEngine.generate_insight(data, plan_dicts[0])

        return AgentResponse(
            status="SUCCESS",
            query=prompt,
            data=data,
            chart=chart_config,
            chart_type=chart_type_str,
            chart_justification=chart_just,
            alternative_chart=alt_chart_config,
            insight=insight,
            assumptions=assumptions,
            query_context={"agent": "LLMAgent", "plans": plan_dicts, "provider": "openrouter"}
        )


    async def query(self, prompt: str, context: dict) -> AgentResponse:
        if not self.openrouter_api_key and not self.gemini_client:
            logger.info("No API keys found, failing over to FallbackAgent")
            return await self.fallback.query(prompt, context)

        try:
            return await asyncio.wait_for(self._execute_with_timeout(prompt, context), timeout=8.0)
        except asyncio.TimeoutError:
            logger.error("LLMAgent timeout! Failing over to FallbackAgent.")
            return await self.fallback.query(prompt, context)
        except Exception as e:
            logger.error(f"LLMAgent error: {e}. Failing over to FallbackAgent.")
            return await self.fallback.query(prompt, context)
