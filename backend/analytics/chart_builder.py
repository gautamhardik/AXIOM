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
                        "borderColor": "#3b82f6",
                        "backgroundColor": "rgba(59, 130, 246, 0.1)",
                        "fill": True,
                        "tension": 0.3
                    }]
                },
                "options": {
                    "responsive": True,
                    "maintainAspectRatio": False
                }
            }
            
        if chart_type in ["vertical_bar", "bar"]:
            x_key = find_label_key(chart_spec.get("x", "group"), ["category", "seller_id", "state", "period", "group"])
            y_key = find_val_key(chart_spec.get("y", "value"), ["revenue", "average_score", "rating", "orders", "volume", "items", "on_time_rate", "value"])
            
            return {
                "type": "bar",
                "data": {
                    "labels": [str(row.get(x_key, "")) for row in data],
                    "datasets": [{
                        "label": str(y_key).replace("_", " ").title(),
                        "data": [row.get(y_key, 0) for row in data],
                        "backgroundColor": "#3b82f6",
                        "borderRadius": 4
                    }]
                },
                "options": {
                    "responsive": True,
                    "maintainAspectRatio": False
                }
            }
            
        if chart_type == "horizontal_bar":
            # For horizontal bar: y is the category/entity label, x is the numeric value
            y_key = find_label_key(chart_spec.get("y", "group"), ["category", "seller_id", "state", "period", "group"])
            x_key = find_val_key(chart_spec.get("x", "value"), ["revenue", "rating", "average_score", "fulfilled_orders", "volume", "items", "on_time_rate", "value"])
            
            return {
                "type": "bar",
                "options": {
                    "indexAxis": "y",
                    "responsive": True,
                    "maintainAspectRatio": False
                },
                "data": {
                    "labels": [str(row.get(y_key, "")) for row in data],
                    "datasets": [{
                        "label": str(x_key).replace("_", " ").title(),
                        "data": [row.get(x_key, 0) for row in data],
                        "backgroundColor": "#3b82f6",
                        "borderRadius": 4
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
                    "datasets": [{"label": "Count", "data": [row.get("count", 0) for row in data], "backgroundColor": "#10b981", "borderRadius": 4}]
                }
            }
            
        if chart_type == "doughnut":
            lbl_key = find_label_key(chart_spec.get("label", "payment_type"), ["payment_type", "type", "category"])
            val_key = find_val_key(chart_spec.get("value", "value_share"), ["value_share", "total_value", "value", "count"])
            return {
                "type": "doughnut",
                "options": {
                    "responsive": True,
                    "maintainAspectRatio": False
                },
                "data": {
                    "labels": [str(row.get(lbl_key, "")) for row in data],
                    "datasets": [{"data": [row.get(val_key, 0) for row in data], "backgroundColor": ["#3b82f6", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6"]}]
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
            lbl_key = find_label_key(chart_spec.get("x", "period"), ["period", "month", "state", "category"])
            y1_key = chart_spec.get("y1", "revenue")
            y2_key = chart_spec.get("y2", "orders")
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
                    "labels": [str(row.get(lbl_key, "")) for row in data],
                    "datasets": [
                        {"type": "bar", "label": str(y1_key).replace("_", " ").title(), "data": [row.get(y1_key, 0) for row in data], "yAxisID": "y", "backgroundColor": "#3b82f6", "borderRadius": 4},
                        {"type": "line", "label": str(y2_key).replace("_", " ").title(), "data": [row.get(y2_key, 0) for row in data], "yAxisID": "y1", "borderColor": "#10b981", "tension": 0.3}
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
