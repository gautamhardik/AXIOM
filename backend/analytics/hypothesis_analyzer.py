import math
from typing import Any, Optional

class HypothesisAnalyzer:
    """
    Evaluates empirical relationships between variables in e-commerce performance data.
    Computes Pearson correlation coefficient (r), group mean distributions, and sample sizes (n).
    Strictly enforces non-causal reporting standards.
    """

    @classmethod
    def compute_pearson_correlation(
        cls, 
        data: list[dict[str, Any]], 
        x_key: str, 
        y_key: str
    ) -> dict[str, Any]:
        """
        Computes sample Pearson correlation coefficient r between two numeric fields.
        """
        pairs = []
        for row in data:
            vx = row.get(x_key)
            vy = row.get(y_key)
            if vx is not None and vy is not None:
                try:
                    pairs.append((float(vx), float(vy)))
                except (ValueError, TypeError):
                    continue

        n = len(pairs)
        if n < 3:
            return {
                "r": 0.0,
                "sample_size": n,
                "strength": "INSUFFICIENT_DATA",
                "summary": f"Insufficient valid pairs (n={n}) to compute correlation between {x_key} and {y_key}."
            }

        mean_x = sum(p[0] for p in pairs) / n
        mean_y = sum(p[1] for p in pairs) / n

        numerator = sum((p[0] - mean_x) * (p[1] - mean_y) for p in pairs)
        var_x = sum((p[0] - mean_x) ** 2 for p in pairs)
        var_y = sum((p[1] - mean_y) ** 2 for p in pairs)

        denominator = math.sqrt(var_x * var_y)
        if denominator == 0:
            r = 0.0
        else:
            r = numerator / denominator

        # Bound r to [-1.0, 1.0] against precision drift
        r = max(-1.0, min(1.0, r))

        if r >= 0.7:
            strength = "STRONG_POSITIVE"
            desc = "strong positive empirical association"
        elif r >= 0.3:
            strength = "MODERATE_POSITIVE"
            desc = "moderate positive empirical association"
        elif r > -0.3:
            strength = "WEAK_OR_NONE"
            desc = "negligible or weak association"
        elif r > -0.7:
            strength = "MODERATE_NEGATIVE"
            desc = "moderate negative empirical association"
        else:
            strength = "STRONG_NEGATIVE"
            desc = "strong negative empirical association"

        x_clean = x_key.replace("_", " ")
        y_clean = y_key.replace("_", " ")

        summary = (
            f"Observed a {desc} between {x_clean} and {y_clean} "
            f"(r = {r:+.2f}, n = {n}). "
            f"Higher {x_clean} coincided with {'higher' if r > 0 else 'lower'} {y_clean}. "
            f"Note: Observational correlation does not establish a causal link."
        )

        return {
            "r": round(r, 3),
            "sample_size": n,
            "strength": strength,
            "x_metric": x_key,
            "y_metric": y_key,
            "summary": summary
        }

    @classmethod
    def group_difference_analysis(
        cls,
        data: list[dict[str, Any]],
        group_key: str,
        metric_key: str
    ) -> dict[str, Any]:
        """
        Computes group-level means and spread across categorical groupings.
        """
        groups: dict[str, list[float]] = {}
        for row in data:
            g = str(row.get(group_key, "Unknown"))
            val = row.get(metric_key)
            if val is not None:
                try:
                    groups.setdefault(g, []).append(float(val))
                except (ValueError, TypeError):
                    continue

        if not groups:
            return {"groups": {}, "summary": f"No data available to group {metric_key} by {group_key}."}

        group_stats = {}
        for g, vals in groups.items():
            mean_val = sum(vals) / len(vals)
            group_stats[g] = {
                "count": len(vals),
                "mean": round(mean_val, 2),
                "min": round(min(vals), 2),
                "max": round(max(vals), 2)
            }

        sorted_groups = sorted(group_stats.items(), key=lambda item: item[1]["mean"], reverse=True)
        highest_g, highest_s = sorted_groups[0]
        lowest_g, lowest_s = sorted_groups[-1]

        summary = (
            f"Across {len(group_stats)} {group_key}s, {highest_g} exhibited the highest average {metric_key.replace('_', ' ')} "
            f"({highest_s['mean']:.2f}, n={highest_s['count']}), while {lowest_g} showed the lowest "
            f"({lowest_s['mean']:.2f}, n={lowest_s['count']})."
        )

        return {
            "group_key": group_key,
            "metric_key": metric_key,
            "groups": group_stats,
            "summary": summary
        }
