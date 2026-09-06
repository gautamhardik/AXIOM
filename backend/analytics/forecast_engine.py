import math
import statistics
from datetime import datetime

class ForecastEngine:
    @staticmethod
    def forecast_linear_trend(historical_data: list[dict], value_key: str = "revenue", periods_ahead: int = 3) -> dict:
        if not historical_data or len(historical_data) < 3:
            return {"forecast": [], "growth_rate": 0.0, "confidence_level": 0.95}

        y_vals = [float(row.get(value_key, 0.0)) for row in historical_data]
        n = len(y_vals)
        x_vals = list(range(n))

        x_mean = statistics.mean(x_vals)
        y_mean = statistics.mean(y_vals)

        # Compute slope (beta) and intercept (alpha)
        numerator = sum((x - x_mean) * (y - y_mean) for x, y in zip(x_vals, y_vals))
        denominator = sum((x - x_mean) ** 2 for x in x_vals)
        slope = (numerator / denominator) if denominator != 0 else 0.0
        intercept = y_mean - (slope * x_mean)

        # Standard error of residuals
        residuals = [y - (intercept + slope * x) for x, y in zip(x_vals, y_vals)]
        stdev_res = statistics.stdev(residuals) if len(residuals) > 2 else (statistics.stdev(y_vals) * 0.2 if len(y_vals) > 1 else 1000.0)

        # Extrapolate next periods
        last_period_str = str(historical_data[-1].get("period", "2018-08"))
        try:
            cur_dt = datetime.strptime(last_period_str, "%Y-%m")
        except Exception:
            cur_dt = datetime(2018, 8, 1)

        forecast_points = []
        for step in range(1, periods_ahead + 1):
            future_x = n - 1 + step
            pred_y = max(intercept + slope * future_x, 0.0)
            
            denom = denominator if denominator != 0 else 1
            margin = 1.96 * stdev_res * math.sqrt(1 + (1 / n) + ((future_x - x_mean) ** 2 / denom))
            upper_bound = max(pred_y + margin, 0.0)
            lower_bound = max(pred_y - margin, 0.0)

            m = cur_dt.month + step
            y_offset = (m - 1) // 12
            month_norm = ((m - 1) % 12) + 1
            future_month_str = f"{cur_dt.year + y_offset}-{month_norm:02d}"

            forecast_points.append({
                "period": future_month_str,
                "projected_value": round(pred_y, 2),
                "upper_95": round(upper_bound, 2),
                "lower_95": round(lower_bound, 2),
                "is_forecast": True
            })

        growth_rate = ((forecast_points[-1]["projected_value"] - y_vals[-1]) / y_vals[-1] * 100.0) if y_vals[-1] > 0 else 0.0
        return {
            "forecast": forecast_points,
            "slope": round(slope, 2),
            "growth_rate": round(growth_rate, 1),
            "confidence_level": 0.95
        }
