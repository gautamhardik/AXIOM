import re
from typing import Dict, Any, Tuple
from backend.models.analytical_state import AnalyticalState, TemporalBounds, SpatialBounds, ActiveEntities
from backend.agents.parameter_resolver import ParameterResolver

class AnalyticalStateMachine:
    
    @classmethod
    def extract_constraints(cls, query: str) -> dict:
        """
        Extracts raw constraints from a query string.
        """
        state_match = ParameterResolver.extract_state(query)
        from_d, to_d, _ = ParameterResolver.resolve_dates(query)
        
        # Determine if there's an explicit category
        categories = []
        q_lower = query.lower()
        for cat_key in ParameterResolver.CATEGORY_SYNONYMS.keys():
            if re.search(r"\b" + re.escape(cat_key) + r"\b", q_lower):
                categories = ParameterResolver.resolve_category(cat_key)
                break
            
        limit_match = re.search(r"\b(?:top|first|limit)\s+(\d+)\b", q_lower)
        limit = None
        if limit_match:
            limit = min(max(int(limit_match.group(1)), 1), 100)
            
        sort_order = None
        if "reverse" in q_lower or "ascending" in q_lower:
            sort_order = "asc"
        elif "descending" in q_lower or "highest" in q_lower or "best" in q_lower:
            sort_order = "desc"

        return {
            "state": state_match,
            "from_date": from_d,
            "to_date": to_d,
            "categories": categories,
            "limit": limit,
            "sort_order": sort_order
        }

    @classmethod
    def is_follow_up(cls, current_query: str, extracted: dict) -> bool:
        """
        Determines if the query implies an inheritance of previous state.
        """
        q_lower = current_query.lower().strip()
        follow_up_triggers = [
            r"^(now|what about|only|filter|just|show me|switch to|and)\b",
            r"\b(instead|as well|too|compare|versus|vs)\b",
            r"\b(it|them|those|the same)\b",
            r"^in [a-z]{2}$",
            r"^top \d+$",
            r"^reverse\b"
        ]
        has_trigger = any(re.search(p, q_lower) for p in follow_up_triggers)
        
        has_primary_entity = any(w in q_lower for w in [
            "revenue", "orders", "seller", "product", "category", "categories",
            "payment", "delivery", "review", "rating", "delay"
        ])
        
        # If pronoun or comparative mention exists, treat as follow-up even if entity is mentioned
        if any(re.search(r"\b" + p + r"\b", q_lower) for p in ["it", "them", "those", "compare", "versus", "vs", "instead"]):
            return True
        
        has_filter = (extracted["state"] is not None) or (extracted["from_date"] is not None) or (extracted["limit"] is not None) or "reverse" in q_lower or "ratings" in q_lower
        has_removal = any(re.search(p, q_lower) for p in [
            r"\b(remove|clear|reset|drop|without|delete)\b",
            r"\ball (states|dates|filters|categories)\b",
            r"\bnationwide\b"
        ])
        
        if has_trigger or has_removal or (not has_primary_entity and has_filter):
            return True
        return False

    @classmethod
    def transition_state(cls, current_state: AnalyticalState, new_query: str, current_tool_args: dict = None) -> Tuple[AnalyticalState, bool]:
        """
        Transitions the state machine.
        Returns the new state and a boolean indicating if it was a follow-up.
        """
        if not current_state:
            current_state = AnalyticalState()

        extracted = cls.extract_constraints(new_query)
        is_follow = cls.is_follow_up(new_query, extracted)
        q_lower = new_query.lower().strip()

        # Create a new state based on current
        next_state = current_state.model_copy(deep=True)
        next_state.last_query = new_query

        if is_follow:
            # Check for explicit filter removal requests
            if any(w in q_lower for w in ["clear all", "reset all", "remove all", "reset filters", "clear filters"]):
                next_state.spatial_bounds = SpatialBounds()
                next_state.temporal_bounds = TemporalBounds()
                next_state.active_entities = ActiveEntities()
            else:
                if any(w in q_lower for w in ["remove state", "clear state", "without state", "all states", "nationwide", "drop state"]):
                    next_state.spatial_bounds = SpatialBounds()
                elif extracted["state"]:
                    next_state.spatial_bounds.state = extracted["state"]
                    
                months_map = {
                    "january": "01", "february": "02", "march": "03", "april": "04",
                    "may": "05", "june": "06", "july": "07", "august": "08",
                    "september": "09", "october": "10", "november": "11", "december": "12"
                }
                found_month = None
                for m_name, m_num in months_map.items():
                    if re.search(r"\b" + m_name + r"\b", q_lower):
                        found_month = m_num
                        break

                if any(w in q_lower for w in ["remove date", "clear date", "without date", "all dates", "all time", "drop date"]):
                    next_state.temporal_bounds = TemporalBounds()
                elif found_month:
                    # If month specified, combine with active year or default to 2017
                    active_year = "2017"
                    if next_state.temporal_bounds and next_state.temporal_bounds.from_date:
                        y_match = re.search(r"(\d{4})", next_state.temporal_bounds.from_date)
                        if y_match:
                            active_year = y_match.group(1)
                    import calendar
                    _, last_day = calendar.monthrange(int(active_year), int(found_month))
                    next_state.temporal_bounds.from_date = f"{active_year}-{found_month}-01 00:00:00"
                    next_state.temporal_bounds.to_date = f"{active_year}-{found_month}-{last_day:02d} 23:59:59"
                elif extracted["from_date"]:
                    next_state.temporal_bounds.from_date = extracted["from_date"]
                    next_state.temporal_bounds.to_date = extracted["to_date"]
                    
                if any(w in q_lower for w in ["remove category", "clear category", "all categories", "without category"]):
                    next_state.active_entities.categories = []
                elif extracted["categories"]:
                    next_state.active_entities.categories = extracted["categories"]
        else:
            # If not a follow-up, reset the state machine's bounds to only what is explicitly in the new query
            next_state.spatial_bounds = SpatialBounds(state=extracted["state"])
            next_state.temporal_bounds = TemporalBounds(from_date=extracted["from_date"], to_date=extracted["to_date"])
            next_state.active_entities = ActiveEntities(categories=extracted["categories"])
            next_state.investigation_stage = "HYPOTHESIS_GENERATION"

        # Note: current_tool_args parameter represents what the LLM naturally generated.
        # If the LLM generates a fresh query plan, we rely on the LLM, but we can augment it.
        # This function strictly tracks the conversational STATE.
        
        return next_state, is_follow

    @classmethod
    def build_inherited_args(cls, state: AnalyticalState, base_args: dict) -> dict:
        """
        Constructs the inherited argument payload for a tool based on the current active state.
        """
        args = base_args.copy()
        
        if state.spatial_bounds.state and "state" not in args:
            args["state"] = state.spatial_bounds.state
            
        if state.temporal_bounds.from_date and "from_date" not in args:
            args["from_date"] = state.temporal_bounds.from_date
            args["to_date"] = state.temporal_bounds.to_date
            
        if state.active_entities.categories and "categories" not in args:
            args["categories"] = state.active_entities.categories
            
        return args
