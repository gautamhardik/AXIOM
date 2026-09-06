import statistics
from typing import Any

class StatExtractor:
    @staticmethod
    def extract_profile(data: list[dict[str, Any]], plan: dict) -> dict[str, Any]:
        """
        Computes deterministic statistical profiles across query results.
        """
        if not data:
            return {}

        args = plan.get("arguments", {})
        tool_name = plan.get("tool_name", "")
        metric = args.get("metric", "")

        profile = {
            "row_count": len(data),
            "tool_name": tool_name
        }

        # 1. Temporal Trend Analytics (Order Trends)
        if tool_name == "get_order_trends" and "period" in data[0]:
            target_metric = "revenue" if ("revenue" in data[0] and metric != "orders") else "orders"
            values = [row.get(target_metric, 0) for row in data if target_metric in row]
            
            if values:
                profile["target_metric"] = target_metric
                profile["total"] = sum(values)
                profile["mean"] = statistics.mean(values)
                profile["median"] = statistics.median(values)
                profile["stdev"] = statistics.stdev(values) if len(values) > 1 else 0.0

                max_idx = values.index(max(values))
                min_idx = values.index(min(values))
                profile["peak_period"] = data[max_idx].get("period")
                profile["peak_value"] = values[max_idx]
                profile["trough_period"] = data[min_idx].get("period")
                profile["trough_value"] = values[min_idx]

                # Period-over-period growth
                if len(values) >= 2 and values[0] > 0:
                    growth_pct = ((values[-1] - values[0]) / values[0]) * 100.0
                    profile["period_growth_pct"] = round(growth_pct, 1)

                # Anomaly detection (Z-score > 1.8)
                if profile["stdev"] > 0:
                    anomalies = []
                    for row in data:
                        val = row.get(target_metric, 0)
                        z = (val - profile["mean"]) / profile["stdev"]
                        if abs(z) > 1.8:
                            anomalies.append({"period": row.get("period"), "value": val, "z_score": round(z, 2)})
                    profile["anomalies"] = anomalies

        # 2. Category Performance
        elif tool_name == "get_product_category_performance":
            target_metric = args.get("sort_by", "revenue")
            if target_metric not in data[0]:
                target_metric = "revenue" if "revenue" in data[0] else "volume"

            values = [r.get(target_metric, 0) for r in data if target_metric in r]
            if values:
                profile["target_metric"] = target_metric
                top_entity = data[0]
                profile["top_entity"] = top_entity.get("category", top_entity.get("group", "Unknown"))
                profile["top_value"] = values[0]

                # Concentration share (Top 3)
                total_val = sum(values)
                if total_val > 0:
                    top3_sum = sum(values[:3])
                    profile["top3_share_pct"] = round((top3_sum / total_val) * 100.0, 1)

                if "rating" in top_entity:
                    profile["top_entity_rating"] = top_entity.get("rating")

        # 3. Seller Performance
        elif tool_name == "get_seller_performance":
            top_seller = data[0]
            profile["top_seller_id"] = top_seller.get("seller_id", "Unknown")
            profile["top_seller_revenue"] = top_seller.get("revenue", 0)
            profile["top_seller_orders"] = top_seller.get("fulfilled_orders", 0)
            profile["top_seller_speed"] = top_seller.get("delivery_speed")
            profile["top_seller_rating"] = top_seller.get("rating")

        # 4. Delivery Performance
        elif tool_name == "get_delivery_performance":
            on_time_rates = [r.get("on_time_rate", 0) for r in data if "on_time_rate" in r]
            delays = [r.get("avg_delivery_days", 0) for r in data if "avg_delivery_days" in r]
            if on_time_rates:
                profile["avg_on_time_rate"] = round(statistics.mean(on_time_rates), 1)
                best_state = max(data, key=lambda x: x.get("on_time_rate", 0))
                worst_state = min(data, key=lambda x: x.get("on_time_rate", 0))
                profile["best_state"] = best_state.get("group", best_state.get("state", "Unknown"))
                profile["best_rate"] = best_state.get("on_time_rate", 0)
                profile["worst_state"] = worst_state.get("group", worst_state.get("state", "Unknown"))
                profile["worst_rate"] = worst_state.get("on_time_rate", 0)
            if delays:
                profile["avg_delivery_days"] = round(statistics.mean(delays), 1)

        # 5. Payment Breakdown
        elif tool_name == "get_payment_breakdown":
            top_pay = data[0]
            profile["primary_method"] = top_pay.get("payment_type", "Credit card").title()
            profile["primary_share"] = top_pay.get("value_share", 0)
            profile["primary_txns"] = top_pay.get("transaction_count", 0)
            if len(data) > 1:
                sec_pay = data[1]
                profile["secondary_method"] = sec_pay.get("payment_type", "").title()
                profile["secondary_share"] = sec_pay.get("value_share", 0)

        return profile
