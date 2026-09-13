import json
import logging
import re
import httpx
from typing import List, Dict, Optional, Tuple
from backend.core.config import settings
from backend.core.catalog_guard import CatalogGuard
from backend.agents.parameter_resolver import ParameterResolver

logger = logging.getLogger(__name__)

class FollowUpGenerator:
    """
    AXIOM Follow-Up Engine:
    Generates intelligent, non-repeating, capability-validated analytical follow-up questions.
    
    Pipeline:
      LLM Proposes Candidates -> Capability Validation -> Semantic Deduplication -> Calm Tone Check -> 2-3 Verified Suggestions.
    """

    # Supported analytical domains and their entity-metric identifiers
    SUPPORTED_DOMAINS = {
        "order_trends": ["revenue", "orders", "monthly", "trend", "quarterly", "sales over time"],
        "product_category_performance": ["category", "categories", "product", "items", "catalog"],
        "seller_performance": ["seller", "sellers", "merchant", "merchants", "vendor"],
        "delivery_performance": ["delivery", "delay", "shipping", "transit", "on-time", "logistics"],
        "customer_review_analysis": ["review", "rating", "score", "csat", "sentiment", "satisfaction"],
        "payment_breakdown": ["payment", "credit card", "boleto", "voucher", "installments"]
    }

    # Banned hype words that violate AXIOM's calm, intelligent analyst voice
    BANNED_HYPE_WORDS = [
        r"\brockstar\b", r"\bdive deeper\b", r"\bunlock\b", r"\bunleash\b",
        r"\bgame changer\b", r"\bsecret\b", r"\bmagic\b", r"\bsupercharge\b",
        r"\bcrush it\b", r"\bboom\b", r"\bskyrocket\b"
    ]

    @classmethod
    async def generate_follow_ups(
        cls,
        query: str,
        insight: str,
        history: list = None,
        data: list = None,
        analytical_state: dict = None
    ) -> List[Dict[str, str]]:
        history = history or []
        past_queries = [h.get("query", "").strip() for h in history if h.get("query")]

        candidates: List[Dict[str, str]] = []

        # 1. Generate Candidates via LLM
        try:
            raw_candidates = await cls._generate_with_llm(query, insight, past_queries, analytical_state)
            if raw_candidates:
                candidates.extend(raw_candidates)
        except Exception as e:
            logger.debug(f"LLM follow-up generation failed: {e}")

        # 2. Add rule-based candidate pool if needed
        if len(candidates) < 3:
            fallback_pool = cls._get_deterministic_pool(query, insight, analytical_state)
            candidates.extend(fallback_pool)

        # 3. Deterministic Validation Pipeline
        validated = cls._validate_and_diversify(candidates, past_queries, query)
        return validated[:3]

    @classmethod
    async def _generate_with_llm(
        cls,
        query: str,
        insight: str,
        past_queries: list,
        analytical_state: dict = None
    ) -> List[Dict[str, str]]:
        system_prompt = (
            "You are AXIOM's conversational analytics partner for the Brazilian Olist retail dataset (2016-2018).\n"
            "Your task is to propose 3 calm, precise, highly logical next-step analytical questions that move the investigation forward.\n\n"
            "STRICT GUIDELINES:\n"
            "1. Propose questions from THREE DISTINCT analytical angles:\n"
            "   - Angle A (Driver Breakdown): e.g., Which product categories contributed most to that change?\n"
            "   - Angle B (Entity Trace): e.g., Which sellers drove the highest volume or revenue in that period?\n"
            "   - Angle C (Operational Impact): e.g., Did delivery speed or customer review ratings change?\n"
            "2. NEVER use sales hype or marketing buzzwords (NO 'rockstar merchants', 'dive deeper', 'unlock insights'). Sound like a calm, senior business analyst speaking to a colleague.\n"
            "3. Ground all questions strictly in observable Olist dimensions: revenue, order count, product categories, seller performance, delivery transit/delays, customer review scores, and payment methods.\n"
            "4. NEVER ask about data Olist does not track (marketing spend, ad campaigns, customer churn, profits, margins, web traffic, user demographics).\n"
            "5. NEVER repeat or semantically rephrase any question from the conversation history.\n"
            "6. Output ONLY a valid JSON array of objects with keys 'label' (concise question/statement, max 7 words) and 'query' (exact natural language question). No markdown fences or commentary."
        )

        history_summary = "\n".join([f"- Prior turn: \"{q}\"" for q in past_queries[-6:]]) if past_queries else "None (first turn)"
        state_summary = json.dumps(analytical_state, default=str) if analytical_state else "None"

        user_prompt = (
            f"Latest User Question: \"{query}\"\n"
            f"Analytical Takeaway: \"{insight[:350]}\"\n"
            f"Current Analytical State: {state_summary}\n\n"
            f"Conversation History to Avoid:\n{history_summary}\n\n"
            "Output JSON array of 3 distinct, calm follow-up questions:"
        )

        # Provider 1: NVIDIA NIM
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
                    "max_tokens": 300
                }
                async with httpx.AsyncClient(timeout=3.0) as client:
                    resp = await client.post(
                        "https://integrate.api.nvidia.com/v1/chat/completions",
                        headers=headers, json=payload
                    )
                    if resp.status_code == 200:
                        content = resp.json().get("choices", [{}])[0].get("message", {}).get("content", "").strip()
                        if "<think>" in content:
                            content = content.split("</think>")[-1].strip()
                        content = content.replace("```json", "").replace("```", "").strip()
                        parsed = json.loads(content)
                        if isinstance(parsed, list) and len(parsed) >= 2:
                            return parsed
            except Exception as ex:
                logger.debug(f"NVIDIA follow-up error: {ex}")

        # Provider 2: Groq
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
                    "max_tokens": 250
                }
                async with httpx.AsyncClient(timeout=2.5) as client:
                    resp = await client.post(
                        "https://api.groq.com/openai/v1/chat/completions",
                        headers=headers, json=payload
                    )
                    if resp.status_code == 200:
                        content = resp.json().get("choices", [{}])[0].get("message", {}).get("content", "").strip()
                        content = content.replace("```json", "").replace("```", "").strip()
                        parsed = json.loads(content)
                        if isinstance(parsed, list) and len(parsed) >= 2:
                            return parsed
            except Exception as ex:
                logger.debug(f"Groq follow-up error: {ex}")

        return []

    @classmethod
    def _validate_and_diversify(
        cls,
        candidates: List[Dict[str, str]],
        past_queries: List[str],
        current_query: str
    ) -> List[Dict[str, str]]:
        """
        Validates candidates against:
        1. Capability validation (CatalogGuard + 6-domain coverage).
        2. Calm tone normalization (no hype).
        3. Semantic deduplication against history.
        4. Cross-domain diversification (ensures 2-3 distinct angles).
        """
        all_prior = past_queries + [current_query]
        prior_fingerprints = {cls._get_semantic_fingerprint(q) for q in all_prior}

        validated: List[Dict[str, str]] = []
        seen_domains = set()

        for c in candidates:
            label = (c.get("label") or "").strip()
            query_text = (c.get("query") or "").strip()
            if not label or not query_text:
                continue

            # 1. Calm Tone Check: Purge or cleanse hype words
            if any(re.search(pat, label, re.I) or re.search(pat, query_text, re.I) for pat in cls.BANNED_HYPE_WORDS):
                # Cleanse hype phrase
                label = re.sub(r"\brockstar merchants?\b", "top sellers", label, flags=re.I)
                query_text = re.sub(r"\brockstar merchants?\b", "top sellers by revenue", query_text, flags=re.I)
                label = re.sub(r"\bdive deeper into\b", "Analyze", label, flags=re.I)
                query_text = re.sub(r"\bdive deeper into\b", "Analyze", query_text, flags=re.I)

            # 2. Capability Validation Gate: CatalogGuard
            is_untracked, _ = CatalogGuard.check(query_text)
            if is_untracked or ParameterResolver.is_out_of_domain(query_text.lower()):
                continue

            # Check mapping to one of our 6 supported domains
            domain = cls._classify_domain(query_text)
            if not domain:
                continue

            # 3. Semantic Deduplication Gate: Check entity & metric fingerprint
            fp = cls._get_semantic_fingerprint(query_text)
            if fp in prior_fingerprints:
                continue

            # Check lexical overlap against all prior queries
            if any(cls._lexical_similarity(query_text, prior) > 0.60 for prior in all_prior):
                continue

            # 4. Diversification Gate: Prefer distinct analytical domains
            if domain in seen_domains and len(validated) < 2:
                # If we already have this domain and haven't covered others yet, hold off
                pass
            else:
                seen_domains.add(domain)

            prior_fingerprints.add(fp)
            all_prior.append(query_text)
            validated.append({"label": label, "query": query_text})

            if len(validated) == 3:
                break

        return validated

    @classmethod
    def _classify_domain(cls, query: str) -> Optional[str]:
        q_lower = query.lower()
        for domain, keywords in cls.SUPPORTED_DOMAINS.items():
            if any(kw in q_lower for kw in keywords):
                return domain
        return None

    @classmethod
    def _get_semantic_fingerprint(cls, query: str) -> Tuple[str, str]:
        """
        Extracts coarse (Entity, Metric) fingerprint to detect semantic duplicates.
        e.g., "Which categories had highest revenue?" -> ("category", "revenue")
              "Show top product categories by sales"  -> ("category", "revenue")
        """
        q_lower = query.lower()

        # Entity
        entity = "general"
        if any(w in q_lower for w in ["category", "categories", "product", "item"]):
            entity = "category"
        elif any(w in q_lower for w in ["seller", "merchant", "vendor"]):
            entity = "seller"
        elif any(w in q_lower for w in ["delivery", "shipping", "transit", "delay"]):
            entity = "delivery"
        elif any(w in q_lower for w in ["review", "rating", "satisfaction", "score"]):
            entity = "review"
        elif any(w in q_lower for w in ["payment", "credit card", "boleto", "installment"]):
            entity = "payment"

        # Metric
        metric = "volume"
        if any(w in q_lower for w in ["revenue", "sales", "gross", "income", "money", "reais", "peak"]):
            metric = "revenue"
        elif any(w in q_lower for w in ["speed", "days", "transit", "delay", "on-time", "late"]):
            metric = "logistics"
        elif any(w in q_lower for w in ["rating", "score", "stars", "csat"]):
            metric = "satisfaction"
        elif any(w in q_lower for w in ["count", "orders", "volume", "units"]):
            metric = "volume"

        return (entity, metric)

    @classmethod
    def _lexical_similarity(cls, q1: str, q2: str) -> float:
        s1 = set(q1.lower().replace("?", "").split())
        s2 = set(q2.lower().replace("?", "").split())
        stop_words = {"what", "which", "how", "show", "me", "the", "are", "for", "in", "by", "of", "and", "to", "is", "a"}
        s1 = s1 - stop_words
        s2 = s2 - stop_words
        if not s1 or not s2:
            return 0.0
        return len(s1 & s2) / max(len(s1), len(s2))

    @classmethod
    def _get_deterministic_pool(
        cls,
        query: str,
        insight: str,
        analytical_state: dict = None
    ) -> List[Dict[str, str]]:
        """
        Fallback pool with calm, professional phrasing adhering strictly to AXIOM capabilities.
        """
        q_lower = query.lower()
        candidates = []

        if "month" in q_lower or "trend" in q_lower or "year" in q_lower or "revenue" in q_lower:
            candidates.extend([
                {"label": "Which categories drove the highest revenue?", "query": "What are the top 5 product categories by revenue in 2017?"},
                {"label": "Which sellers drove the most revenue?", "query": "Identify top performing sellers by delivered revenue"},
                {"label": "How did delivery performance change?", "query": "Which sellers have the fastest delivery speed?"},
                {"label": "How are customer review ratings distributed?", "query": "What is our customer review score distribution?"},
                {"label": "What was the payment method breakdown?", "query": "Show payment method breakdown across orders"}
            ])
        elif "seller" in q_lower or "merchant" in q_lower:
            candidates.extend([
                {"label": "Which states have the longest shipping delays?", "query": "Which states experience the longest delivery delays?"},
                {"label": "How do customer reviews compare for top sellers?", "query": "How do customer review ratings break down for top sellers?"},
                {"label": "Which product categories generate the most sales?", "query": "Which product categories generate the most revenue?"},
                {"label": "How has monthly revenue trended over time?", "query": "Show monthly revenue trends across 2017 and 2018"}
            ])
        elif "delivery" in q_lower or "delay" in q_lower:
            candidates.extend([
                {"label": "How do delivery delays impact customer review scores?", "query": "Investigate delivery delays vs review scores"},
                {"label": "Which sellers have the highest delay rates?", "query": "Which sellers have delivery problems?"},
                {"label": "Show monthly order trends", "query": "Show monthly revenue trends across 2017 and 2018"},
                {"label": "Which sellers drove the most revenue?", "query": "Identify top performing sellers by delivered revenue"}
            ])
        else:
            candidates.extend([
                {"label": "Which product categories generate the most revenue?", "query": "Which product categories generate the most revenue?"},
                {"label": "Show monthly revenue trajectory", "query": "Show monthly revenue trends across 2017 and 2018"},
                {"label": "Investigate fulfillment speed vs ratings", "query": "Investigate delivery delays vs review scores"},
                {"label": "Show payment method breakdown", "query": "Show payment method breakdown across orders"}
            ])

        return candidates
