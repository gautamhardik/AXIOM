import logging
import json
import asyncio
import httpx
import time
from typing import Optional
from backend.core.config import settings
from backend.models.intent import IntentChannel, IntentClassification

logger = logging.getLogger(__name__)

class IntentClassifier:
    
    @classmethod
    async def classify_intent(cls, prompt: str, context: dict = None) -> IntentClassification:
        clean_p = prompt.strip().lower().rstrip("!?.")
        
        # 1. Deterministic Heuristics
        # Out of Domain / Unsupported Check
        from backend.agents.parameter_resolver import ParameterResolver
        if ParameterResolver.is_out_of_domain(clean_p):
            return IntentClassification(
                channel=IntentChannel.UNSUPPORTED,
                confidence=1.0,
                reason="Matched out-of-domain heuristics."
            )

        # Conversational Heuristics (Strict greetings only)
        greeting_words = {"hi", "hello", "hey", "good morning", "good afternoon", "good evening", "howdy", "sup", "thanks", "thank you", "bye", "goodbye"}
        is_greeting = clean_p in greeting_words or any(clean_p == w or clean_p.startswith(w + " ") for w in ["hello", "hi there", "hey there", "good morning", "good afternoon", "how are you"])
        identity_phrases = ["who are you", "what do you do", "what are you", "what can you do", "help me", "what kind of analytics", "how do you work"]
        is_identity = any(clean_p == p or clean_p.startswith(p + " ") or clean_p.endswith(" " + p) for p in identity_phrases)
        
        if is_greeting or is_identity:
            return IntentClassification(
                channel=IntentChannel.CONVERSATIONAL,
                confidence=1.0,
                reason="Matched conversational heuristics."
            )
            
        # Meta Heuristics (dataset scope, time horizon, metadata, methodology)
        is_meta = any(k in clean_p for k in [
            "overview of the dataset", "about the dataset", "what dataset", "what is this dataset", 
            "explain the dataset", "describe the dataset", "tell me about the dataset", "dataset overview",
            "summary of the dataset", "what data do you have", "explain the methodology",
            "how is revenue calculated", "why did you choose this chart",
            "last year of", "what years", "which years", "date range", "what time period",
            "years of data", "years of which we have", "data range", "timeframe of the data",
            "earliest and latest", "dataset cover", "years do you have", "years covered"
        ])
        
        if is_meta:
            return IntentClassification(
                channel=IntentChannel.META_EXPLANATION,
                confidence=1.0,
                reason="Matched meta explanation heuristics."
            )
            
        # Structured Analytics Heuristics (Basic checks for strong analytical keywords & conversational follow-ups)
        analytics_keywords = [
            "revenue", "orders", "sales", "delivery", "sellers", "performance", "payment", "payments",
            "credit card", "boleto", "voucher", "installment", "installments", "breakdown",
            "top", "bottom", "compare", "average", "rating", "ratings", "category", "categories", "trend", "trends", "month", "quarter", "year",
            "distance", "customer", "customers", "repeat", "repurchase", "cohort", "review", "reviews", "words",
            "delay", "delays", "shipping", "freight", "transit", "on time", "fastest", "slowest",
            "filter", "filters", "clear", "reset", "only", "instead", "show me", "now show",
            "january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"
        ]
        
        # If it has strong analytical words, we route to STRUCTURED_ANALYTICS. 
        # ClarificationEngine will catch ambiguous ones like "Show me performance".
        has_analytics = any(kw in clean_p for kw in analytics_keywords)
        if has_analytics:
            return IntentClassification(
                channel=IntentChannel.STRUCTURED_ANALYTICS,
                confidence=0.8,
                reason="Matched analytical keyword heuristics."
            )
            
        # 2. LLM Fallback for uncertain cases
        try:
            return await cls._llm_classify(prompt)
        except Exception as e:
            logger.error(f"LLM Classification failed: {e}")
            return IntentClassification(
                channel=IntentChannel.UNSUPPORTED,
                confidence=0.5,
                reason="Fallback to general query handling.",
                context={"fallback": True}
            )

    @classmethod
    async def _llm_classify(cls, prompt: str) -> IntentClassification:
        sys_prompt = (
            "You are an intent classification engine for an analytics system. "
            "Classify the user's prompt into exactly one of the following channels: "
            "CONVERSATIONAL (greetings, asking who you are), "
            "META_EXPLANATION (asking about the dataset metadata or methodology), "
            "STRUCTURED_ANALYTICS (analytical queries like 'revenue by month', 'top categories', 'compare sellers'), "
            "UNSUPPORTED (general knowledge, coding questions, world facts, or anything not analyzing the dataset). "
            "Respond ONLY with valid JSON in this exact schema: "
            "{\"channel\": \"<CHANNEL_NAME>\", \"confidence\": <float 0.0-1.0>, \"reason\": \"<brief reason>\", \"context\": {}}"
        )
        
        # Try Groq (Fastest)
        groq_api_key = getattr(settings, "GROQ_API_KEY", "")
        if groq_api_key:
            try:
                headers = {
                    "Authorization": f"Bearer {groq_api_key}",
                    "Content-Type": "application/json",
                }
                payload = {
                    "model": getattr(settings, "GROQ_MODEL", "llama-3.3-70b-versatile"),
                    "messages": [
                        {"role": "system", "content": sys_prompt},
                        {"role": "user", "content": prompt}
                    ],
                    "response_format": {"type": "json_object"}
                }
                async with httpx.AsyncClient(timeout=5.0) as client:
                    resp = await client.post("https://api.groq.com/openai/v1/chat/completions", headers=headers, json=payload)
                    if resp.status_code == 200:
                        content = resp.json()["choices"][0]["message"]["content"]
                        parsed = json.loads(content)
                        return IntentClassification(
                            channel=IntentChannel(parsed["channel"]),
                            confidence=float(parsed["confidence"]),
                            reason=parsed["reason"],
                            context=parsed.get("context", {})
                        )
            except Exception as e:
                logger.warning(f"Groq classification failed: {e}")

        # Try NVIDIA NIM (Configured primary model)
        nvidia_api_key = getattr(settings, "NVIDIA_API_KEY", "")
        if nvidia_api_key:
            try:
                headers = {
                    "Authorization": f"Bearer {nvidia_api_key}",
                    "Content-Type": "application/json",
                }
                payload = {
                    "model": getattr(settings, "NVIDIA_MODEL", "deepseek-ai/deepseek-v4-flash-0731"),
                    "messages": [
                        {"role": "system", "content": sys_prompt},
                        {"role": "user", "content": prompt}
                    ],
                    "response_format": {"type": "json_object"}
                }
                async with httpx.AsyncClient(timeout=8.0) as client:
                    resp = await client.post("https://integrate.api.nvidia.com/v1/chat/completions", headers=headers, json=payload)
                    if resp.status_code == 200:
                        content = resp.json()["choices"][0]["message"]["content"]
                        import re
                        m = re.search(r"\{.*\}", content, re.DOTALL)
                        if m:
                            parsed = json.loads(m.group(0))
                            return IntentClassification(
                                channel=IntentChannel(parsed["channel"]),
                                confidence=float(parsed.get("confidence", 0.9)),
                                reason=parsed.get("reason", "NVIDIA NIM classification"),
                                context=parsed.get("context", {})
                            )
            except Exception as e:
                logger.warning(f"NVIDIA NIM classification failed: {e}")

        # Try OpenRouter if available
        openrouter_api_key = getattr(settings, "OPENROUTER_API_KEY", "")
        if openrouter_api_key:
            try:
                headers = {
                    "Authorization": f"Bearer {openrouter_api_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "http://localhost:8000",
                    "X-Title": "PISTA Analytics Engine"
                }
                payload = {
                    "model": getattr(settings, "OPENROUTER_MODEL", "nvidia/nemotron-3-super-120b-a12b:free"),
                    "messages": [
                        {"role": "system", "content": sys_prompt},
                        {"role": "user", "content": prompt}
                    ]
                }
                async with httpx.AsyncClient(timeout=15.0) as client:
                    resp = await client.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=payload)
                    if resp.status_code == 200:
                        content = resp.json()["choices"][0]["message"]["content"]
                        import re
                        m = re.search(r"\{.*\}", content, re.DOTALL)
                        if m:
                            parsed = json.loads(m.group(0))
                            return IntentClassification(
                                channel=IntentChannel(parsed["channel"]),
                                confidence=float(parsed.get("confidence", 0.8)),
                                reason=parsed.get("reason", "OpenRouter classification"),
                                context=parsed.get("context", {})
                            )
            except Exception as e:
                logger.warning(f"OpenRouter classification failed: {e}")

        # Try Gemini
        gemini_api_key = getattr(settings, "GEMINI_API_KEY", "")
        if gemini_api_key:
            try:
                from google import genai
                client = genai.Client(api_key=gemini_api_key)
                def _call_gemini():
                    return client.models.generate_content(
                        model="gemini-3.6-flash",
                        contents=f"{sys_prompt}\n\nUser Prompt: {prompt}",
                    )
                resp = await asyncio.wait_for(asyncio.to_thread(_call_gemini), timeout=10.0)
                if resp.text:
                    import re
                    m = re.search(r"\{.*\}", resp.text, re.DOTALL)
                    if m:
                        parsed = json.loads(m.group(0))
                        return IntentClassification(
                            channel=IntentChannel(parsed["channel"]),
                            confidence=float(parsed.get("confidence", 0.9)),
                            reason=parsed.get("reason", "Gemini classification"),
                            context=parsed.get("context", {})
                        )
            except Exception as e:
                logger.warning(f"Gemini classification failed: {e}")

        # Fallback if all LLMs failed, trigger safe_fallback
        raise Exception("No LLM provider succeeded or was available for classification.")
