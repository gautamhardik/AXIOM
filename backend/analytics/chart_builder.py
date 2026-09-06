class ChartBuilder:
    @staticmethod
    def build(chart_spec: dict, data: list) -> dict:
        """
        Translates a ChartSpec into a ready-to-render Chart.js 4.x JSON configuration.
        """
        if not chart_spec or not data:
            return None
            
        chart_type = chart_spec.get("type")
        first = data[0] if data else {}
        
        # Helper to find existing key in data dict
        def find_label_key(spec_key, candidates):
            if spec_key in first:
                return spec_key
            for c in candidates:
                if c in first:
                    return c
            return list(first.keys())[0] if first else "label"

        def find_val_key(spec_key, candidates):
            if spec_key in first and isinstance(first[spec_key], (int, float)):
                return spec_key
            for c in candidates:
                if c in first and isinstance(first[c], (int, float)):
                    return c
            # Return first numeric key
            for k, v in first.items():
                if isinstance(v, (int, float)):
                    return k
            return list(first.keys())[1] if len(first) > 1 else "value"
        
        if chart_type == "forecast_line":
            x_key = find_label_key(chart_spec.get("x", "period"), ["period", "month", "date"])
            y_key = find_val_key(chart_spec.get("y", "revenue"), ["revenue", "orders", "projected_value", "value"])
            
            labels = [str(row.get(x_key, "")) for row in data]
            hist_vals = [row.get(y_key, row.get("revenue", row.get("orders", 0))) if not row.get("is_forecast") else None for row in data]
            fore_vals = [row.get("projected_value", row.get(y_key, 0)) if row.get("is_forecast") else (row.get(y_key, row.get("revenue", row.get("orders", 0))) if idx == sum(1 for r in data if not r.get("is_forecast")) - 1 else None) for idx, row in enumerate(data)]
            
            datasets = [
                {
                    "label": f"Historical {str(y_key).replace('_', ' ').title()}",
                    "data": hist_vals,
                    "borderColor": "#C96442",
                    "backgroundColor": "rgba(201, 100, 66, 0.08)",
                    "fill": True,
                    "tension": 0.35,
                    "pointRadius": 4,
                    "pointBackgroundColor": "#C96442"
                },
                {
                    "label": "Projected (Forecast)",
                    "data": fore_vals,
                    "borderColor": "#16A34A",
                    "borderDash": [5, 5],
                    "backgroundColor": "rgba(22, 163, 74, 0.05)",
                    "fill": True,
                    "tension": 0.35,
                    "pointRadius": 5,
                    "pointBackgroundColor": "#16A34A"
                }
            ]
            
            # If upper and lower confidence intervals are present, add upper band
            if any("upper_95" in r for r in data):
                upper_vals = [r.get("upper_95") if r.get("is_forecast") else None for r in data]
                datasets.append({
                    "label": "Upper 95% Confidence",
                    "data": upper_vals,
                    "borderColor": "rgba(22, 163, 74, 0.25)",
                    "borderDash": [2, 2],
                    "pointRadius": 0,
                    "fill": False
                })

            return {
                "type": "line",
                "data": {
                    "labels": labels,
                    "datasets": datasets
                },
                "options": {
                    "responsive": True,
                    "maintainAspectRatio": False
                }
            }

        if chart_type == "line":
            x_key = find_label_key(chart_spec.get("x", "period"), ["period", "month", "order_date", "date"])
            y_key = find_val_key(chart_spec.get("y", "revenue"), ["revenue", "orders", "value"])
            return {
                "type": "line",
                "data": {
                    "labels": [str(row.get(x_key, "")) for row in data],
                    "datasets": [{
                        "label": str(y_key).replace("_", " ").title(),
                        "data": [row.get(y_key, 0) for row in data],
                        "borderColor": "#C96442",
                        "backgroundColor": "rgba(201, 100, 66, 0.08)",
                        "fill": True,
                        "tension": 0.35,
                        "pointRadius": 4,
                        "pointHoverRadius": 6,
                        "pointBackgroundColor": "#C96442",
                        "pointBorderColor": "#FFFFFF",
                        "pointBorderWidth": 1.5
                    }]
                },
                "options": {
                    "responsive": True,
                    "maintainAspectRatio": False
                }
            }
            
        if chart_type in ["vertical_bar", "bar"]:
            x_key = find_label_key(chart_spec.get("x", "group"), ["seller_id", "category", "state", "period", "group"])
            y_key = find_val_key(chart_spec.get("y", "value"), ["revenue", "average_score", "rating", "orders", "volume", "items", "on_time_rate", "value"])
            
            # Semantic color assignment
            bg_color = "#C96442"
            if "rating" in str(y_key).lower() or "score" in str(y_key).lower():
                bg_color = "#16A34A"
            elif "delay" in str(y_key).lower() or "speed" in str(y_key).lower():
                bg_color = "#D97706"

            def format_bar_label(row):
                val = str(row.get(x_key, ""))
                if x_key == "seller_id" and "state" in row:
                    return f"{val} ({row['state']})"
                return val
                
            return {
                "type": "bar",
                "data": {
                    "labels": [format_bar_label(row) for row in data],
                    "datasets": [{
                        "label": str(y_key).replace("_", " ").title(),
                        "data": [row.get(y_key, 0) for row in data],
                        "backgroundColor": bg_color,
                        "borderRadius": 6,
                        "maxBarThickness": 32
                    }]
                },
                "options": {
                    "responsive": True,
                    "maintainAspectRatio": False
                }
            }
            
        if chart_type == "horizontal_bar":
            # For horizontal bar: y is the category/entity label, x is the numeric value
            y_key = find_label_key(chart_spec.get("y", "group"), ["seller_id", "category", "state", "period", "group"])
            x_key = find_val_key(chart_spec.get("x", "value"), ["revenue", "rating", "average_score", "fulfilled_orders", "volume", "items", "on_time_rate", "value"])
            
            bg_color = "#C96442"
            if "rating" in str(x_key).lower() or "score" in str(x_key).lower():
                bg_color = "#16A34A"
            elif "delay" in str(x_key).lower() or "speed" in str(x_key).lower():
                bg_color = "#D97706"

            def format_h_label(row):
                val = str(row.get(y_key, ""))
                if y_key == "seller_id" and "state" in row:
                    return f"{val} ({row['state']})"
                return val

            return {
                "type": "bar",
                "options": {
                    "indexAxis": "y",
                    "responsive": True,
                    "maintainAspectRatio": False
                },
                "data": {
                    "labels": [format_h_label(row) for row in data],
                    "datasets": [{
                        "label": str(x_key).replace("_", " ").title(),
                        "data": [row.get(x_key, 0) for row in data],
                        "backgroundColor": bg_color,
                        "borderRadius": 6,
                        "maxBarThickness": 24
                    }]
                }
            }
            
        if chart_type == "stacked_horizontal_bar":
            return {
                "type": "bar",
                "options": {
                    "indexAxis": "y",
                    "responsive": True,
                    "maintainAspectRatio": False,
                    "scales": {"x": {"stacked": True}, "y": {"stacked": True}}
                },
                "data": {
                    "labels": [str(row.get("review_score", "")) for row in data],
                    "datasets": [{"label": "Count", "data": [row.get("count", 0) for row in data], "backgroundColor": "#16A34A", "borderRadius": 4}]
                }
            }
            
        if chart_type == "doughnut":
            lbl_key = find_label_key(chart_spec.get("label", "payment_type"), ["payment_type", "type", "category"])
            val_key = find_val_key(chart_spec.get("value", "value_share"), ["value_share", "total_value", "value", "count"])
            warm_palette = ["#C96442", "#8C877D", "#D97706", "#16A34A", "#475569"]
            return {
                "type": "doughnut",
                "options": {
                    "responsive": True,
                    "maintainAspectRatio": False,
                    "plugins": {
                        "legend": {"position": "bottom", "labels": {"boxWidth": 12, "padding": 12}}
                    }
                },
                "data": {
                    "labels": [str(row.get(lbl_key, "")).replace("_", " ").title() for row in data],
                    "datasets": [{"data": [row.get(val_key, 0) for row in data], "backgroundColor": warm_palette[:len(data)], "borderWidth": 2, "borderColor": "#FFFFFF"}]
                }
            }
            
        if chart_type == "scatter":
            x_key = find_val_key(chart_spec.get("x"), ["delivery_speed", "volume", "fulfilled_orders", "revenue"])
            y_key = find_val_key(chart_spec.get("y"), ["average_score", "rating", "delivery_speed", "revenue"])
            scatter_data = [{"x": row.get(x_key, 0), "y": row.get(y_key, 0)} for row in data]
            return {
                "type": "scatter",
                "options": {
                    "responsive": True,
                    "maintainAspectRatio": False
                },
                "data": {
                    "datasets": [{"label": "Correlation", "data": scatter_data, "backgroundColor": "#3b82f6"}]
                }
            }
            
        if chart_type == "dual_axis_line":
            lbl_key = find_label_key(chart_spec.get("x", "period"), ["seller_id", "category", "state", "period", "month"])
            y1_key = chart_spec.get("y1", "revenue")
            y2_key = chart_spec.get("y2", "orders")

            def format_dual_label(row):
                val = str(row.get(lbl_key, ""))
                if lbl_key == "seller_id" and "state" in row:
                    return f"{val} ({row['state']})"
                return val

            return {
                "type": "bar",
                "options": {
                    "responsive": True,
                    "maintainAspectRatio": False,
                    "scales": {
                        "y": {"type": "linear", "position": "left"},
                        "y1": {"type": "linear", "position": "right", "grid": {"drawOnChartArea": False}}
                    }
                },
                "data": {
                    "labels": [format_dual_label(row) for row in data],
                    "datasets": [
                        {"type": "bar", "label": str(y1_key).replace("_", " ").title(), "data": [row.get(y1_key, 0) for row in data], "yAxisID": "y", "backgroundColor": "#C96442", "borderRadius": 4},
                        {"type": "line", "label": str(y2_key).replace("_", " ").title(), "data": [row.get(y2_key, 0) for row in data], "yAxisID": "y1", "borderColor": "#16A34A", "tension": 0.3}
                    ]
                }
            }
            
        # Default fallback bar
        lbl_key = list(first.keys())[0] if first else "label"
        val_key = list(first.keys())[1] if len(first) > 1 else "value"
        return {
            "type": "bar",
            "options": {"responsive": True, "maintainAspectRatio": False},
            "data": {
                "labels": [str(row.get(lbl_key, "")) for row in data],
                "datasets": [{"label": str(val_key).replace("_", " ").title(), "data": [row.get(val_key, 0) for row in data], "backgroundColor": "#3b82f6"}]
            }
        }
