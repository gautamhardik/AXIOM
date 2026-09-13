import re

class CatalogGuard:
    """
    Guards against uncomputable or out-of-domain queries before routing.
    Ensures clear, professional refusals across all execution modes.
    """
    UNTRACKED_DOMAINS = [
        (
            r"\b(marketing roi|ad spend|advertising|campaign|cac|customer acquisition cost|ltv|lifetime value)\b",
            "Marketing spend, ad campaigns, CAC, and customer lifetime value are not tracked in the Olist e-commerce dataset."
        ),
        (
            r"\b(cart abandonment|abandon(?:ed|ing)? carts?|checkout drop-?off|bounce rate|page views?|website traffic|click-?through)\b",
            "Website analytics, cart abandonment, and user web traffic events are not available in the Olist e-commerce dataset."
        ),
        (
            r"\b(profit|net margin|operating margin|cogs|cost of goods|ebitda)\b",
            "Product profit margins, supplier costs, and net income cannot be computed; only top-line sales price and freight revenue are recorded."
        ),
        (
            r"\b(forecast|predict|next (?:month|year|quarter)|future (?:revenue|sales)|expected sales)\b",
            "Predictive forecasting is outside the scope of historical descriptive analytics for the Olist dataset (2016-2018)."
        ),
        (
            r"\b(competitors?|amazon|mercadolibre|market share)\b",
            "External competitor pricing, market share benchmarks, and marketplace comparisons are not tracked."
        ),
        (
            r"\b(demographics?|\bage\b|\bgender\b|salary|income level|ethnicity)\b",
            "Customer demographic data (age, gender, income) is not collected in the Olist Brazilian E-Commerce dataset."
        ),
        (
            r"\b(stock prices?|bitcoin|crypto|apple stock)\b",
            "Financial market tickers, equities, and cryptocurrency are outside the domain of this retail e-commerce analytics system."
        ),
        (
            r"\b(why did (?:customers? choose|seller \w+ lose))\b",
            "Customer psychological motivations and competitor churn drivers cannot be inferred from historical transactional tables."
        ),
        (
            r"\b(clickstream|browsing path|pageviews|session recording|heatmap|user journey)\b",
            "Website session analytics, clickstreams, and user browsing paths are not available in the Olist e-commerce database."
        ),
        (
            r"\b(predict when|forecast when|predict.*delay)\b",
            "Predictive operational risk forecasting is outside the scope of historical descriptive analytics for the Olist dataset."
        ),
        (
            r"\b(what('?s| is) the (day|date|time)( today)?|what day is (it|today)|what is today('?s)? date|current (date|time|day))\b",
            "I am an e-commerce sales analytics assistant specialized in analyzing the historical Olist dataset (2016-2018). I do not track real-time calendar dates, current time, or live system clocks."
        ),
        (
            r"\b(weather|temperature|forecast for today|who won|score of the game|tell me a joke|who is the president)\b",
            "General knowledge, current weather, and live events are outside the scope of this historical retail e-commerce analytics system."
        )
    ]

    @staticmethod
    def check(query: str) -> tuple[bool, str | None]:
        q_clean = query.lower().strip()
        for pattern, reason in CatalogGuard.UNTRACKED_DOMAINS:
            if re.search(pattern, q_clean):
                return True, reason
        return False, None
