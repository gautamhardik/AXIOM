# chart_selector.py — Phase 12 enhanced with relationship, anomaly, and multi-entity reasoning
class ChartSelector:
    @staticmethod
    def select_charts(data: list, plan: dict) -> tuple[dict, dict, str, str]:
        """
        8-level precedence tree for determining the optimal chart.
        Returns: (primary_spec, alt_spec, chart_type_str, justification)
        """
        if not data:
            return None, None, "none", "No data to visualize."
            
        args = plan.get("arguments", {})
        tool_name = plan.get("tool_name", "")
        group_by = args.get("group_by", "")
        metric = args.get("metric", "")
        
        # 1. Score Distribution (1-5 stars) -> Stacked Horizontal Bar
        if tool_name == "get_customer_review_analysis" and "review_score" in data[0] and "count" in data[0]:
            return {"type": "stacked_horizontal_bar", "x": "count", "y": "review_score"}, None, "stacked_horizontal_bar", "Score distributions are best represented as stacked horizontal bars."
            
        # 2. Part-to-whole -> Donut chart
        if tool_name == "get_payment_breakdown":
            return {"type": "doughnut", "label": "payment_type", "value": "value_share"}, None, "doughnut", "Payment type share is a part-to-whole relationship best shown as a donut chart."
            
        # 3a. Relationship objective: two continuous variables per entity -> Scatter plot
        # Detects: delivery_speed vs score, AOV vs volume, delay vs rating
        scatter_x, scatter_y = None, None
        continuous_pairs = [
            ("delivery_speed", "average_score"),
            ("average_delay", "average_score"),
            ("delay_rate", "average_score"),
            ("avg_order_value", "total_orders"),
            ("total_revenue", "average_score"),
        ]
        for cx, cy in continuous_pairs:
            if cx in data[0] and cy in data[0] and len(data) >= 6:
                scatter_x, scatter_y = cx, cy
                break
        if scatter_x:
            return (
                {"type": "scatter", "x": scatter_x, "y": scatter_y},
                {"type": "horizontal_bar", "x": scatter_x, "y": "group"},
                "scatter",
                f"Relationship investigation between {scatter_x} and {scatter_y}: scatter plot reveals the empirical distribution. Observational — not causal."
            )

        # 3b. Legacy: explicit delivery_speed vs average_score path
        if "delivery_speed" in data[0] and "average_score" in data[0] and len(data) >= 10:
            return {"type": "scatter", "x": "delivery_speed", "y": "average_score"}, None, "scatter", "Correlation between continuous variables requires a scatter plot."
            
        # 4. Temporal Dimension + Two Continuous Measures -> Dual Axis Line
        if group_by in ["month", "quarter", "year"] and "average_score" in data[0]:
            return {"type": "dual_axis_line", "x": "period", "y1": "orders", "y2": "average_score"}, None, "dual_axis_line", "Dual metrics over time require a dual-axis line chart."
            
        # 5. Temporal Dimension + Single Continuous Measure -> Line Chart
        if group_by in ["month", "quarter", "year"]:
            if metric == "both":
                return {"type": "dual_axis_line", "x": "period", "y1": "revenue", "y2": "orders"}, None, "dual_axis_line", "Dual metrics over time require a dual-axis line chart."
            return {"type": "line", "x": "period", "y": metric}, None, "line", "Temporal data is best visualized with a line chart."
            
        # 6. Mixed-Unit Multi-Measure on Discrete Entities (e.g. Category + Revenue + Rating, or State + Delay + Rating)
        has_score = any(k in data[0] for k in ["average_score", "review_score", "rating"])
        score_key = next((k for k in ["average_score", "review_score", "rating"] if k in data[0]), None)
        has_rev = any(k in data[0] for k in ["revenue", "total_value", "price"])
        rev_key = next((k for k in ["revenue", "total_value", "price"] if k in data[0]), None)
        has_delay = any(k in data[0] for k in ["delivery_speed", "delivery_delay", "delay_days", "average_delay"])
        delay_key = next((k for k in ["delivery_speed", "delivery_delay", "delay_days", "average_delay"] if k in data[0]), None)
        has_orders = any(k in data[0] for k in ["orders", "order_count", "fulfilled_orders"])
        orders_key = next((k for k in ["orders", "order_count", "fulfilled_orders"] if k in data[0]), None)
        entity_key = next((k for k in ["seller_id", "category", "state", "entity", "group"] if k in data[0]), None)

        if entity_key and ((has_score and has_rev) or (has_score and has_delay)):
            # Respect sort_by if explicit
            req_metric = args.get("sort_by")
            if req_metric == "delivery_speed" and has_delay:
                m1 = delay_key
                m2 = score_key if has_score else rev_key
            elif req_metric == "rating" and has_score:
                m1 = score_key
                m2 = delay_key if has_delay else rev_key
            else:
                m1 = rev_key if (has_score and has_rev) else delay_key
                m2 = score_key
            
            # Check for 3+ incompatible continuous measures
            active_measures = [m for m in [rev_key, delay_key, orders_key] if m and m in data[0] and m != m1]
            alt_spec = None
            if active_measures:
                m3 = active_measures[0]
                alt_spec = {"type": "horizontal_bar", "x": m3, "y": entity_key}
                justification = f"3+ incompatible measures detected ({m1}, {m2}, {m3}). Providing dual-axis combo chart for primary measures and dedicated bar chart as alternative visualization to avoid visual overloading."
            else:
                justification = f"Incompatible units ({m1} vs {m2}) across discrete entities require dual independent axes to prevent scale distortion."

            return {
                "type": "dual_axis_line",
                "x": entity_key,
                "y1": m1,
                "y2": m2
            }, alt_spec, "dual_axis_line", justification

        # 7. Ranked Entity List -> Sorted Horizontal Bar (with anomaly marker support)
        if "limit" in args:
            sort = args.get("sort_order", "desc")
            rank_metric = args.get("sort_by", "revenue")
            # Detect anomaly-annotated data and promote to annotated chart
            has_anomaly = any(row.get("is_anomaly") for row in data)
            chart_type_name = "horizontal_bar_annotated" if has_anomaly else "horizontal_bar"
            justification = "Ranked lists use sorted horizontal bars."
            if has_anomaly:
                justification += " Anomalous entities are highlighted with markers."
            rank_key = next((k for k in ["seller_id", "category", "state", "entity", "group"] if k in data[0]), "group")
            return (
                {"type": chart_type_name, "x": rank_metric, "y": rank_key, "sort": sort},
                None,
                chart_type_name,
                justification
            )

        # 8. Multi-entity comparison — promote to sorted horizontal bar for clarity
        if tool_name == "get_product_category_performance":
            metric_key = args.get("sort_by", "total_revenue")
            if metric_key not in data[0]:
                metric_key = next((k for k in ["total_revenue", "revenue", "total_volume"] if k in data[0]), "total_revenue")
            return (
                {"type": "horizontal_bar", "x": metric_key, "y": "category", "sort": "desc"},
                {"type": "vertical_bar", "x": "category", "y": metric_key},
                "horizontal_bar",
                "Multi-entity comparative rankings use sorted horizontal bars for easier label readability."
            )

        # 9. Comparative multi-step investigation output (multiple tools, common grain)
        has_multi_tool_grain = any(k in data[0] for k in ["category", "state"]) and len(data) > 3
        if has_multi_tool_grain and (has_score or has_rev):
            grain_key = next((k for k in ["category", "state"] if k in data[0]), "group")
            bar_metric = rev_key if has_rev else score_key
            return (
                {"type": "horizontal_bar", "x": bar_metric, "y": grain_key, "sort": "desc"},
                {"type": "vertical_bar", "x": grain_key, "y": bar_metric},
                "horizontal_bar",
                "Multi-tool investigation output: sorted horizontal bar for cross-grain comparison."
            )

        # Fallback: Ambiguous shape -> Primary + Alternative
        return {"type": "vertical_bar", "x": "group", "y": "value"}, {"type": "horizontal_bar", "x": "value", "y": "group"}, "ambiguous", "Data shape is ambiguous; providing two chart options."
