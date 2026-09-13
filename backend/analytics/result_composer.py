from backend.models.agent_response import AgentResponse

class ResultComposer:
    GRAIN_ALIASES = {
        "group": ["state", "category", "period"],
        "state": ["group"],
        "category": ["group"],
        "period": ["group"]
    }

    @staticmethod
    def _find_common_grain(row1: dict, row2: dict) -> tuple[str, str] | None:
        """
        Finds matching grain keys between two entity dictionaries.
        Returns: (key_in_row1, key_in_row2) or None
        """
        # 1. Exact match on standard analytical grains
        standard_grains = ["category", "period", "seller_id", "state", "payment_type"]
        for g in standard_grains:
            if g in row1 and g in row2:
                return g, g

        # 2. Aliased match (e.g. 'group' in delivery vs 'state' in seller)
        for k1 in row1:
            if k1 in ResultComposer.GRAIN_ALIASES:
                for k2 in ResultComposer.GRAIN_ALIASES[k1]:
                    if k2 in row2:
                        return k1, k2

        for k2 in row2:
            if k2 in ResultComposer.GRAIN_ALIASES:
                for k1 in ResultComposer.GRAIN_ALIASES[k2]:
                    if k1 in row1:
                        return k1, k2

        return None

    @staticmethod
    def compose(responses: list[AgentResponse]) -> AgentResponse:
        """
        Generic, bounded in-memory join engine adhering to ADR-009 & ADR-010.
        Supports pairwise composition across all 6 MCP tools without row explosion.
        """
        if not responses:
            return None
        if len(responses) == 1:
            return responses[0]

        tools = [r.query_context.get("plan", {}).get("tool_name", "") for r in responses if r.query_context]
        data1 = responses[0].data
        data2 = responses[1].data if len(responses) > 1 else []
        tool2_success = len(responses) > 1 and responses[1].status == "SUCCESS" and bool(data2)

        # Non-fabrication guard: If secondary tool failed or produced no data, preserve primary data
        if not tool2_success:
            if responses[0].query_context is None:
                responses[0].query_context = {}
            responses[0].query_context["partial_failure"] = True
            responses[0].query_context["unavailable_tool"] = tools[1] if len(tools) > 1 else "secondary_tool"
            if responses[0].assumptions is None:
                responses[0].assumptions = []
            responses[0].assumptions.append("Secondary tool data was unavailable; showing primary metrics without fabricating missing values.")
            return responses[0]

        if not data1 or not data2:
            return responses[0]

        grain = ResultComposer._find_common_grain(data1[0], data2[0])
        if not grain:
            # If no common grain, preserve primary dataset safely
            return responses[0]

        k1, k2 = grain
        map2 = {str(r.get(k2, "")): r for r in data2 if r.get(k2) is not None}

        # Safe in-memory outer join: Enrich data1 rows with secondary metrics
        total_pool_rev = sum(float(r.get("revenue", 0.0) or 0.0) for r in data1)
        merged = []
        for row in data1:
            key_val = str(row.get(k1, ""))
            matched = map2.get(key_val)
            if matched:
                for attr, val in matched.items():
                    if attr not in row and attr != k2:
                        row[attr] = val
                    elif attr == "average_score" and "average_score" not in row:
                        row["average_score"] = val
            
            # Compute compound derived business metrics safely
            if "revenue" in row and "orders" in row and row.get("orders"):
                row["avg_order_value"] = round(float(row["revenue"]) / max(float(row["orders"]), 1.0), 2)
            if "revenue" in row and total_pool_rev > 0:
                row["revenue_share_pct"] = round((float(row["revenue"]) / total_pool_rev) * 100.0, 2)
            
            merged.append(row)

        responses[0].data = merged
        return responses[0]
