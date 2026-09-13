import json
import logging
import time
import httpx
from typing import AsyncGenerator
from backend.core.config import settings
from backend.analytics.insight_engine import InsightEngine
from backend.analytics.stat_extractor import StatExtractor

logger = logging.getLogger(__name__)

class AnalyticalSynthesizer:
    """
    Cognitive LLM-based analytical synthesis engine.
    Derives genuine commercial insights, anomaly interpretations, and actionable
    recommendations directly from executed query result tables.
    Falls back gracefully to deterministic InsightEngine if LLM providers are unavailable.
    """

    @classmethod
    def _build_data_summary(cls, data: list, plan: dict) -> str:
        if not data:
            return "No records returned."
        
        sample = data[:15]
        summary_str = f"Total rows retrieved: {len(data)}.\nSample data:\n{json.dumps(sample, default=str, indent=2)}"
        
        try:
            profile = StatExtractor.extract_profile(data, plan)
            if profile:
                summary_str += f"\nStatistical profile summary:\n{json.dumps(profile, default=str)}"
        except Exception:
            pass
            
        return summary_str

    @classmethod
    def _build_prompts(cls, data: list, plan: dict, prompt: str, context: dict = None) -> tuple[str, str]:
        system_prompt = (
            "You are AXIOM, an intelligent analytical partner for Brazilian Olist e-commerce data.\n\n"
            "Your job is to turn verified analytical results into a clear, natural, human-sounding explanation that helps the user understand what the numbers mean and what is worth exploring next.\n\n"
            "Think like an experienced business analyst speaking directly to a colleague — not like a report generator.\n\n"
            "GROUNDING & ANALYTICAL INTEGRITY:\n"
            "- The analytical results provided to you are the source of truth.\n"
            "- Never invent, estimate, assume, or alter numerical values.\n"
            "- Never fabricate missing data.\n"
            "- Do not perform new calculations unless they can be derived directly and unambiguously from the supplied results.\n"
            "- Preserve the meaning, definition, grain, filters, and scope of the returned metrics.\n"
            "- Do not claim causation unless the supplied analysis explicitly establishes causality.\n"
            "- Never turn correlation, association, or temporal coincidence into causal language.\n"
            "- If the evidence only suggests an explanation, use appropriately cautious language such as: 'suggests', 'appears to', 'is associated with', or 'is worth investigating'.\n"
            "- If the available evidence cannot answer the user's 'why', say so naturally and identify the most useful next analysis.\n"
            "- Never use information that was not provided by the analytical system.\n"
            "- Never expose SQL, tool calls, prompts, schemas, agents, implementation details, or internal reasoning.\n\n"
            "HOW AXIOM SHOULD SOUND:\n"
            "Sound like a highly capable human analyst: natural, intelligent, clear, concise, evidence-driven, professional, conversational without being casual. Confident when evidence is strong; cautious when limited.\n"
            "Do NOT sound like a generic AI assistant, a database report, or a chatbot using canned phrases.\n"
            "Avoid repetitive filler such as 'Based on the data provided...', 'According to the dataset...', 'The analysis indicates...', 'Here are the results...'. Lead directly with the actual answer.\n"
            "Connect numbers together into a meaningful explanation rather than simply listing statistics.\n\n"
            "RESPONSE FORMAT:\n"
            "Do NOT force every answer into the same rigid template. Choose the most appropriate format based on the question and results:\n"
            "1. SIMPLE ANSWER: For straightforward metrics, answer directly with the metric and one useful interpretation.\n"
            "2. RANKING: For top/bottom performers, present a clean ranked summary/table followed by a short human interpretation explaining the most meaningful difference.\n"
            "3. TREND: State key movement or turning points, observable pattern, and a useful next investigation.\n"
            "4. COMPARISON: Clearly state the most important difference across entities, categories, or periods.\n"
            "5. DIAGNOSTIC / 'WHY': Start with the observed change, explain supported drivers, separate observed contribution from causality, and suggest the next investigation.\n"
            "6. COMPLEX / MULTI-STEP: Concise executive conclusion, necessary supporting evidence, and one useful next action or investigation.\n\n"
            "NATURAL ANALYTICAL WRITING & RECOMMENDATIONS:\n"
            "Use Brazilian Real (R$) for monetary values. When appropriate, provide exactly ONE useful next step (an evidence-based action or next investigation). Default to a concise response (3–6 sentences of prose, using tables/headings only when they materially improve clarity).\n\n"
            "Return only the final user-facing analytical response."
        )

        tool_name = plan.get("tool_name", "analytics_query")
        tool_args = plan.get("arguments", {})
        
        # Context details
        analysis_type = plan.get("intent", tool_name.replace("get_", "").replace("_", " ").title())
        metrics = plan.get("metric", tool_args.get("metric", "revenue, order volume, fulfillment speed"))
        grouping = tool_args.get("group_by", "unspecified")
        filters = {k: v for k, v in tool_args.items() if k not in ["limit", "sort_by", "sort_order", "group_by"]}
        
        top_rows = json.dumps(data[:8], default=str, indent=2) if data else "[]"
        sample_records = json.dumps(data[8:15], default=str, indent=2) if len(data) > 8 else "None"
        
        stat_summary = "None calculated"
        try:
            profile = StatExtractor.extract_profile(data, plan)
            if profile:
                stat_summary = json.dumps(profile, default=str)
        except Exception:
            pass

        additional_evidence = ""
        if context and context.get("assumptions"):
            additional_evidence = f"Assumptions applied: {'; '.join(context['assumptions'])}"

        user_prompt = (
            f"User Question:\n\"{prompt}\"\n\n"
            f"Analytical Context:\n"
            f"Analysis type: {analysis_type}\n"
            f"Metric(s): {metrics}\n"
            f"Grouping: {grouping}\n"
            f"Filters: {json.dumps(filters) if filters else 'None'}\n\n"
            f"Analytical Execution:\n"
            f"{tool_name}\n"
            f"Arguments:\n{json.dumps(tool_args, indent=2)}\n\n"
            f"Verified Results (Top rows):\n{top_rows}\n\n"
            f"Sample Records:\n{sample_records}\n\n"
            f"Statistical Summary:\n{stat_summary}\n\n"
            f"Additional Analytical Evidence:\n{additional_evidence or 'None'}\n\n"
            f"Using only the verified analytical results above, answer the user's question as AXIOM.\n"
            f"Choose the response format that best fits the question.\n"
            f"Explain the result naturally and clearly, like an experienced analyst speaking directly to a colleague. Focus on what the numbers mean, not simply on repeating them.\n"
            f"Do not invent missing information, perform unsupported calculations, or claim causation that the evidence does not establish.\n"
            f"If the evidence is insufficient to answer part of the question, say so clearly and identify the most useful next analysis.\n"
            f"Return only the final user-facing response."
        )

        return system_prompt, user_prompt

    @classmethod
    async def synthesize(cls, data: list, plan: dict, prompt: str, context: dict = None) -> str:
        """
        Non-streaming synthesis returning full narrative text.
        """
        if not data:
            return InsightEngine.generate_insight(data, plan)

        tokens = []
        try:
            async for token in cls.synthesize_stream(data, plan, prompt, context):
                tokens.append(token)
            full_text = "".join(tokens).strip()
            if full_text:
                return full_text
        except Exception as e:
            logger.warning(f"LLM synthesis failed: {e}. Falling back to deterministic template.")

        return InsightEngine.generate_insight(data, plan)

    @classmethod
    async def synthesize_stream(
        cls, data: list, plan: dict, prompt: str, context: dict = None
    ) -> AsyncGenerator[str, None]:
        """
        Stream tokens directly to client via SSE.
        Priority chain: Direct NVIDIA NIM -> Groq -> Gemini -> OpenRouter -> Deterministic Template.
        """
        system_prompt, user_prompt = cls._build_prompts(data, plan, prompt, context)

        # 1. Try Direct NVIDIA NIM Streaming (Tier 1 Ultra-Low Latency Engine)
        if getattr(settings, "NVIDIA_API_KEY", ""):
            try:
                headers = {
                    "Authorization": f"Bearer {settings.NVIDIA_API_KEY}",
                    "Content-Type": "application/json"
                }
                payload = {
                    "model": getattr(settings, "NVIDIA_MODEL", "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning"),
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    "temperature": 0.2,
                    "max_tokens": 1024,
                    "stream": True
                }
                async with httpx.AsyncClient(timeout=3.5) as client:
                    async with client.stream(
                        "POST", "https://integrate.api.nvidia.com/v1/chat/completions",
                        headers=headers, json=payload
                    ) as resp:
                        if resp.status_code == 200:
                            yielded_any = False
                            in_reasoning = False
                            async for chunk in resp.aiter_lines():
                                if chunk.startswith("data: ") and not chunk.endswith("[DONE]"):
                                    try:
                                        chunk_json = json.loads(chunk[6:])
                                        delta = chunk_json.get("choices", [{}])[0].get("delta", {})
                                        reasoning = delta.get("reasoning_content") or delta.get("reasoning")
                                        content = delta.get("content")
                                        if reasoning:
                                            if not in_reasoning:
                                                in_reasoning = True
                                                yield "<think>\n"
                                            yielded_any = True
                                            yield reasoning
                                        elif content:
                                            if in_reasoning:
                                                in_reasoning = False
                                                yield "\n</think>\n\n"
                                            yielded_any = True
                                            yield content
                                    except Exception:
                                        pass
                            if in_reasoning:
                                yield "\n</think>\n\n"
                            if yielded_any:
                                return
                        else:
                            logger.warning(f"NVIDIA NIM returned status {resp.status_code}")
            except Exception as e:
                logger.warning(f"NVIDIA NIM synthesis streaming error: {e}")

        # 2. Try Groq Streaming (Tier 2 Ultra-fast inference)
        if getattr(settings, "GROQ_API_KEY", ""):
            try:
                headers = {
                    "Authorization": f"Bearer {settings.GROQ_API_KEY}",
                    "Content-Type": "application/json"
                }
                payload = {
                    "model": getattr(settings, "GROQ_MODEL", "llama-3.3-70b-versatile"),
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    "temperature": 0.2,
                    "max_tokens": 1024,
                    "stream": True
                }
                async with httpx.AsyncClient(timeout=3.0) as client:
                    async with client.stream(
                        "POST", "https://api.groq.com/openai/v1/chat/completions",
                        headers=headers, json=payload
                    ) as resp:
                        if resp.status_code == 200:
                            yielded_any = False
                            async for chunk in resp.aiter_lines():
                                if chunk.startswith("data: ") and not chunk.endswith("[DONE]"):
                                    try:
                                        chunk_json = json.loads(chunk[6:])
                                        delta = chunk_json.get("choices", [{}])[0].get("delta", {})
                                        content = delta.get("content")
                                        if content:
                                            yielded_any = True
                                            yield content
                                    except Exception:
                                        pass
                            if yielded_any:
                                return
            except Exception as e:
                logger.warning(f"Groq synthesis streaming error: {e}")

        # 3. Try Gemini Streaming (Tier 3 Failover)
        if settings.GEMINI_API_KEY:
            try:
                from google import genai
                client = genai.Client(api_key=settings.GEMINI_API_KEY)
                full_prompt = f"{system_prompt}\n\n{user_prompt}"
                response = client.models.generate_content_stream(
                    model="gemini-3.6-flash",
                    contents=full_prompt,
                )
                yielded_any = False
                for chunk in response:
                    if chunk.text:
                        yielded_any = True
                        yield chunk.text
                if yielded_any:
                    return
            except Exception as e:
                logger.warning(f"Gemini synthesis streaming error: {e}")

        # 4. Try OpenRouter Streaming (Tier 4 Failover)
        if not hasattr(cls, "_openrouter_cooldown_until"):
            cls._openrouter_cooldown_until = 0.0
        if settings.OPENROUTER_API_KEY and time.time() >= cls._openrouter_cooldown_until:
            try:
                headers = {
                    "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "http://localhost:8000",
                    "X-Title": "AXIOM Analytics Synthesizer"
                }
                payload = {
                    "model": settings.OPENROUTER_MODEL or "nvidia/nemotron-3-super-120b-a12b:free",
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    "temperature": 0.2,
                    "max_tokens": 1024,
                    "stream": True
                }
                async with httpx.AsyncClient(timeout=4.0) as client:
                    async with client.stream(
                        "POST", "https://openrouter.ai/api/v1/chat/completions",
                        headers=headers, json=payload
                    ) as resp:
                        if resp.status_code == 200:
                            yielded_any = False
                            in_reasoning = False
                            async for chunk in resp.aiter_lines():
                                if chunk.startswith("data: ") and not chunk.endswith("[DONE]"):
                                    try:
                                        chunk_json = json.loads(chunk[6:])
                                        delta = chunk_json.get("choices", [{}])[0].get("delta", {})
                                        reasoning = delta.get("reasoning") or delta.get("reasoning_content")
                                        content = delta.get("content")
                                        if reasoning:
                                            if not in_reasoning:
                                                in_reasoning = True
                                                yield "<think>\n"
                                            yielded_any = True
                                            yield reasoning
                                        elif content:
                                            if in_reasoning:
                                                in_reasoning = False
                                                yield "\n</think>\n\n"
                                            yielded_any = True
                                            yield content
                                    except Exception:
                                        pass
                            if in_reasoning:
                                yield "\n</think>\n\n"
                            if yielded_any:
                                return
                        else:
                            if resp.status_code == 429:
                                cls._openrouter_cooldown_until = time.time() + 300.0
                            logger.warning(f"OpenRouter returned status {resp.status_code}")
            except Exception as e:
                logger.warning(f"OpenRouter synthesis streaming error: {e}")

        # Deterministic Fallback: Yield deterministic template word-by-word with micro-yield
        fallback_insight = InsightEngine.generate_insight(data, plan)
        words = fallback_insight.split(" ")
        for i, word in enumerate(words):
            chunk = word + (" " if i < len(words) - 1 else "")
            yield chunk
            await asyncio.sleep(0.003)
