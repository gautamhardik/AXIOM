from typing import Any, Optional

class RootCauseAnalyzer:
    """
    Performs deterministic mathematical decomposition of e-commerce performance shifts.
    Uses exact symmetric Shapley decomposition to separate Revenue changes into:
      Delta Revenue = Volume Effect (Delta Orders) + Price Effect (Delta AOV)
    Attributes variation across categories and merchant tiers without unsupported causal claims.
    """

    @classmethod
    def decompose_periods(
        cls, 
        base_period: dict[str, Any], 
        target_period: dict[str, Any]
    ) -> dict[str, Any]:
        """
        Decomposes revenue change between two periods into exact Volume and Price/AOV components.
        
        Exact discrete symmetric decomposition:
          Volume Effect = Delta Orders * ((AOV_1 + AOV_2) / 2)
          Price Effect  = Delta AOV    * ((Orders_1 + Orders_2) / 2)
          Total Check   = Volume Effect + Price Effect == Delta Revenue
        """
        rev1 = float(base_period.get("total_revenue") or base_period.get("revenue") or 0.0)
        rev2 = float(target_period.get("total_revenue") or target_period.get("revenue") or 0.0)
        
        ord1 = float(base_period.get("total_orders") or base_period.get("order_count") or 0.0)
        ord2 = float(target_period.get("total_orders") or target_period.get("order_count") or 0.0)
        
        aov1 = float(base_period.get("avg_order_value") or (rev1 / ord1 if ord1 > 0 else 0.0))
        aov2 = float(target_period.get("avg_order_value") or (rev2 / ord2 if ord2 > 0 else 0.0))

        delta_rev = rev2 - rev1
        delta_ord = ord2 - ord1
        delta_aov = aov2 - aov1

        pct_rev = (delta_rev / rev1 * 100.0) if rev1 > 0 else 0.0
        pct_ord = (delta_ord / ord1 * 100.0) if ord1 > 0 else 0.0
        pct_aov = (delta_aov / aov1 * 100.0) if aov1 > 0 else 0.0

        mean_aov = (aov1 + aov2) / 2.0
        mean_ord = (ord1 + ord2) / 2.0

        volume_effect = delta_ord * mean_aov
        price_effect = delta_aov * mean_ord

        # Determine relative shares of absolute swing
        total_abs_effect = abs(volume_effect) + abs(price_effect)
        if total_abs_effect > 0:
            volume_share_pct = (abs(volume_effect) / total_abs_effect) * 100.0
            price_share_pct = (abs(price_effect) / total_abs_effect) * 100.0
        else:
            volume_share_pct = 50.0
            price_share_pct = 50.0

        if volume_share_pct >= price_share_pct:
            primary_driver = "ORDER_VOLUME"
            driver_desc = f"Order volume shift accounted for {volume_share_pct:.1f}% of the observed revenue movement."
        else:
            primary_driver = "AVERAGE_ORDER_VALUE"
            driver_desc = f"Average Order Value (AOV) shift accounted for {price_share_pct:.1f}% of the observed revenue movement."

        direction = "declined" if delta_rev < 0 else "grew"
        p1_label = base_period.get("period", "prior period")
        p2_label = target_period.get("period", "target period")

        summary = (
            f"Revenue {direction} by R${abs(delta_rev):,.2f} ({pct_rev:+.1f}%) from {p1_label} to {p2_label}. "
            f"{driver_desc} Orders changed by {pct_ord:+.1f}% ({delta_ord:+,.0f}), while AOV shifted by {pct_aov:+.1f}% (R${delta_aov:+.2f})."
        )

        return {
            "period_base": p1_label,
            "period_target": p2_label,
            "delta_revenue": round(delta_rev, 2),
            "pct_delta_revenue": round(pct_rev, 2),
            "delta_orders": int(delta_ord),
            "pct_delta_orders": round(pct_ord, 2),
            "delta_aov": round(delta_aov, 2),
            "pct_delta_aov": round(pct_aov, 2),
            "volume_effect": round(volume_effect, 2),
            "price_effect": round(price_effect, 2),
            "volume_share_pct": round(volume_share_pct, 1),
            "price_share_pct": round(price_share_pct, 1),
            "primary_driver": primary_driver,
            "summary": summary
        }

    @classmethod
    def attribute_entities(
        cls, 
        entity_data: list[dict[str, Any]], 
        entity_key: str = "category", 
        metric_key: str = "total_revenue", 
        top_n: int = 3
    ) -> dict[str, Any]:
        """
        Calculates Pareto concentration and entity attribution.
        """
        if not entity_data:
            return {"top_entities": [], "concentration_pct": 0.0, "attribution_summary": "No entity breakdown available."}

        total_metric = sum(float(row.get(metric_key) or 0.0) for row in entity_data)
        sorted_entities = sorted(
            entity_data, 
            key=lambda r: float(r.get(metric_key) or 0.0), 
            reverse=True
        )

        top_slice = sorted_entities[:top_n]
        top_metric_sum = sum(float(row.get(metric_key) or 0.0) for row in top_slice)
        concentration_pct = (top_metric_sum / total_metric * 100.0) if total_metric > 0 else 0.0

        top_names = [str(r.get(entity_key, "Unknown")) for r in top_slice]
        top_str = ", ".join(top_names)
        
        summary = (
            f"The top {len(top_slice)} {entity_key}s ({top_str}) represent "
            f"{concentration_pct:.1f}% of total {metric_key.replace('_', ' ')}."
        )

        return {
            "entity_type": entity_key,
            "total_metric": round(total_metric, 2),
            "top_entities": top_slice,
            "concentration_pct": round(concentration_pct, 1),
            "attribution_summary": summary
        }

    @classmethod
    def analyze_investigation(
        cls, 
        trend_data: list[dict[str, Any]], 
        category_data: Optional[list[dict[str, Any]]] = None,
        seller_data: Optional[list[dict[str, Any]]] = None
    ) -> dict[str, Any]:
        """
        Performs holistic root cause decomposition across time, category, and seller tiers.
        """
        decomposition = None
        if trend_data and len(trend_data) >= 2:
            # Analyze between the earliest and latest, or between the two peak/trough periods
            decomposition = cls.decompose_periods(trend_data[0], trend_data[-1])

        cat_attr = None
        if category_data:
            cat_attr = cls.attribute_entities(category_data, entity_key="category", metric_key="total_revenue")

        seller_attr = None
        if seller_data:
            seller_attr = cls.attribute_entities(seller_data, entity_key="seller_id", metric_key="total_revenue")

        # Synthesize non-causal conclusion
        narratives = []
        if decomposition:
            narratives.append(decomposition["summary"])
        if cat_attr:
            narratives.append(cat_attr["attribution_summary"])
        if seller_attr:
            narratives.append(seller_attr["attribution_summary"])

        if not narratives:
            synthesis = "Insufficient comparative data points to decompose performance drivers."
        else:
            synthesis = " ".join(narratives)

        return {
            "decomposition": decomposition,
            "category_attribution": cat_attr,
            "seller_attribution": seller_attr,
            "synthesis": synthesis
        }
