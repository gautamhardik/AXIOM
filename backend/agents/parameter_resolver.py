import re
from datetime import datetime

class ParameterResolver:
    CATEGORY_SYNONYMS = {
        "electronics": ["computers_accessories", "electronics", "telephony", "computers"],
        "appliances": ["home_appliances", "small_appliances", "home_appliances_2"],
        "furniture": ["furniture_decor", "bed_bath_table", "office_furniture"],
        "fashion": ["fashion_bags_accessories", "fashion_shoes", "fashion_underwear_beach"],
        "beauty": ["health_beauty", "perfumery"],
        "health": ["health_beauty"],
        "sports": ["sports_leisure"],
        "toys": ["toys", "baby"],
        "auto": ["auto"],
        "automotive": ["auto"],
        "books": ["books_general_interest", "books_technical", "books_imported"],
        "food": ["food", "food_drink", "drinks"],
        "pets": ["pet_shop"]
    }
    
    STATE_MAPPINGS = {
        "sao paulo": "SP", "são paulo": "SP", "sp": "SP", "sao paolo": "SP", "san paulo": "SP",
        "rio de janeiro": "RJ", "rio": "RJ", "rj": "RJ", "rio de jenero": "RJ", "rio de janiero": "RJ",
        "minas gerais": "MG", "mg": "MG", "minas": "MG",
        "bahia": "BA", "ba": "BA",
        "parana": "PR", "paraná": "PR", "pr": "PR",
        "rio grande do sul": "RS", "rs": "RS",
        "santa catarina": "SC", "sc": "SC",
        "pernambuco": "PE", "pe": "PE",
        "ceara": "CE", "ceará": "CE", "ce": "CE",
        "para": "PA", "pará": "PA", "pa": "PA",
        "maranhao": "MA", "maranhão": "MA", "ma": "MA",
        "goias": "GO", "goiás": "GO", "go": "GO",
        "paraiba": "PB", "paraíba": "PB", "pb": "PB",
        "espirito santo": "ES", "espírito santo": "ES", "es": "ES",
        "piaui": "PI", "piauí": "PI", "pi": "PI",
        "alagoas": "AL", "al": "AL",
        "distrito federal": "DF", "brasilia": "DF", "brasília": "DF", "df": "DF",
        "mato grosso do sul": "MS", "ms": "MS",
        "mato grosso": "MT", "mt": "MT",
        "sergipe": "SE", "se": "SE",
        "rondonia": "RO", "rondônia": "RO", "ro": "RO",
        "tocantins": "TO", "to": "TO",
        "acre": "AC", "ac": "AC",
        "amapa": "AP", "amapá": "AP", "ap": "AP",
        "roraima": "RR", "rr": "RR",
        "amazonas": "AM", "am": "AM"
    }

    @staticmethod
    def resolve_category(term: str) -> list[str]:
        term_clean = term.lower().strip()
        return ParameterResolver.CATEGORY_SYNONYMS.get(term_clean, [term_clean])
        
    @staticmethod
    def extract_state(prompt: str) -> str | None:
        prompt_clean = prompt.lower()
        # 1. Full state names first (e.g. "sao paulo", "rio de janeiro", "minas gerais")
        for name, code in ParameterResolver.STATE_MAPPINGS.items():
            if len(name) > 2 and re.search(r'\b' + re.escape(name) + r'\b', prompt_clean):
                return code
        # 2. Uppercase 2-letter state codes as whole words in original prompt (e.g. " SP ", " RJ ")
        for name, code in ParameterResolver.STATE_MAPPINGS.items():
            if len(name) == 2 and re.search(r'\b' + code + r'\b', prompt):
                return code
        # 3. Lowercase 2-letter state codes if preceded by "in" or "state" (e.g. "in sp", "state rj")
        for name, code in ParameterResolver.STATE_MAPPINGS.items():
            if len(name) == 2 and re.search(r'\b(?:in|state|estado)\s+' + re.escape(name) + r'\b', prompt_clean):
                return code
        return None

    @staticmethod
    def resolve_state(term: str) -> str:
        term_clean = term.lower().strip()
        if term_clean in ParameterResolver.STATE_MAPPINGS:
            return ParameterResolver.STATE_MAPPINGS[term_clean]
        candidate = term.upper()[:2]
        from backend.core.validator import QueryPlanValidator
        if candidate in QueryPlanValidator.VALID_STATES:
            return candidate
        return None


    @staticmethod
    def resolve_dates(prompt: str) -> tuple[str, str, str]:
        """
        Deterministic date resolver supporting explicit ISO dates, years, and relative timeframes.
        Returns: from_date, to_date, assumption_text
        """
        prompt_lower = prompt.lower()

        # 1. Explicit ISO dates YYYY-MM-DD
        iso_dates = re.findall(r"\b\d{4}-\d{2}-\d{2}\b", prompt)
        if len(iso_dates) >= 2:
            return (f"{iso_dates[0]} 00:00:00", f"{iso_dates[1]} 23:59:59", f"Specified timeframe: {iso_dates[0]} to {iso_dates[1]}")
        elif len(iso_dates) == 1:
            return (f"{iso_dates[0]} 00:00:00", f"{iso_dates[0]} 23:59:59", f"Specified date: {iso_dates[0]}")

        # 2. Relative timeframes
        if "last year" in prompt_lower:
            return ("2017-01-01 00:00:00", "2017-12-31 23:59:59", "Assumed timeframe: 2017 (last full year of dataset)")

        # 3. Year numbers (e.g. 1995, 2016, 2017, 2018)
        years = re.findall(r"\b(19\d{2}|20\d{2})\b", prompt)
        if years:
            target_year = years[0]
            if "first half" in prompt_lower or "h1" in prompt_lower:
                return (f"{target_year}-01-01 00:00:00", f"{target_year}-06-30 23:59:59", f"Assumed timeframe: First half of {target_year}")
            if "second half" in prompt_lower or "h2" in prompt_lower:
                return (f"{target_year}-07-01 00:00:00", f"{target_year}-12-31 23:59:59", f"Assumed timeframe: Second half of {target_year}")
            return (f"{target_year}-01-01 00:00:00", f"{target_year}-12-31 23:59:59", f"Assumed timeframe: {target_year}")

        return (None, None, "No date range specified. Defaulted to full dataset (2016-2018).")


    @staticmethod
    def is_out_of_domain(prompt: str) -> bool:
        prompt_clean = prompt.lower()
        out_of_domain_keywords = [
            r"\bstock prices?\b",
            r"\bdemographics?\b",
            r"\bage\b",
            r"\bgender\b",
            r"\bweather\b",
            r"\btraffic\b",
            r"\bnews\b",
            r"\bbitcoin\b",
            r"\bcrypto\b",
            r"\bapple stock\b"
        ]
        return any(re.search(pattern, prompt_clean) for pattern in out_of_domain_keywords)

    @staticmethod
    def resolve_sorting(prompt: str) -> dict:
        prompt = prompt.lower()
        if "worst rated" in prompt:
            return {"sort_by": "rating", "sort_order": "asc"}
        elif "top" in prompt or "best" in prompt:
            return {"sort_order": "desc"}
        return {}

    @staticmethod
    def extract_dates(prompt: str) -> tuple[str | None, str | None]:
        from_d, to_d, _ = ParameterResolver.resolve_dates(prompt)
        return (from_d, to_d)

    @staticmethod
    def extract_categories(prompt: str) -> list[str]:
        p = prompt.lower()
        found = []
        for cat, syns in ParameterResolver.CATEGORY_SYNONYMS.items():
            if re.search(r'\b' + re.escape(cat) + r'\b', p):
                found.extend(syns)
        return list(set(found))

    @staticmethod
    def extract_limit(prompt: str) -> int | None:
        m = re.search(r'\b(?:top|first|limit|bottom)\s+(\d+)\b', prompt.lower())
        if m:
            return min(max(int(m.group(1)), 1), 100)
        return None

