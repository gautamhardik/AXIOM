import math
from typing import Any, Optional


class AnomalyDetector:
    """
    Statistical outlier detection using Z-score and IQR methods.
    Detects sudden volume drops, seller rating deviations, or delivery delay spikes.
    Generates non-causal diagnostic narratives for detected anomalies.
    Threshold: |Z| > 2.5 (≈ 98.8th percentile) or > 2×IQR.
    """

    Z_THRESHOLD = 2.5
    IQR_MULTIPLIER = 2.0

    @classmethod
    def _compute_stats(cls, values: list[float]) -> dict[str, float]:
        n = len(values)
        if n == 0:
            return {}
        mean = sum(values) / n
        variance = sum((v - mean) ** 2 for v in values) / n
        std = math.sqrt(variance)
        sorted_vals = sorted(values)
        q1 = sorted_vals[n // 4]
        q3 = sorted_vals[(3 * n) // 4]
        iqr = q3 - q1
        return {
            "mean": mean,
            "std": std,
            "min": sorted_vals[0],
            "max": sorted_vals[-1],
            "q1": q1,
            "q3": q3,
            "iqr": iqr,
            "n": n
        }

    @classmethod
    def detect(
        cls,
        data: list[dict[str, Any]],
        metric_key: str,
        label_key: str,
        context_label: str = "data"
    ) -> dict[str, Any]:
        """
        Scans a ranked/time-series dataset for statistical outliers in metric_key.

        Args:
            data: List of row dicts containing metric_key and label_key
            metric_key: Numeric column to evaluate (e.g. 'revenue', 'delivery_speed', 'average_score')
            label_key: Column identifying the entity (e.g. 'period', 'seller_id', 'state')
            context_label: Human-readable description for narrative generation

        Returns:
            dict with 'anomalies' list, 'stats', and 'narrative' string
        """
        if not data:
            return {"anomalies": [], "stats": {}, "narrative": "No data provided for anomaly detection."}

        values: list[float] = []
        valid_rows: list[tuple[Any, float]] = []
        for row in data:
            val = row.get(metric_key)
            label = row.get(label_key)
            if val is not None and label is not None:
                try:
                    fval = float(val)
                    values.append(fval)
                    valid_rows.append((label, fval))
                except (ValueError, TypeError):
                    continue

        if len(values) < 4:
            return {
                "anomalies": [],
                "stats": {"n": len(values)},
                "narrative": f"Insufficient data points (n={len(values)}) for statistical anomaly detection."
            }

        stats = cls._compute_stats(values)
        mean = stats["mean"]
        std = stats["std"]
        iqr = stats["iqr"]
        q1 = stats["q1"]
        q3 = stats["q3"]

        anomalies: list[dict[str, Any]] = []
        for label, val in valid_rows:
            z = (val - mean) / std if std > 0 else 0.0
            iqr_bound_low = q1 - cls.IQR_MULTIPLIER * iqr
            iqr_bound_high = q3 + cls.IQR_MULTIPLIER * iqr
            is_z_outlier = abs(z) > cls.Z_THRESHOLD
            is_iqr_outlier = val < iqr_bound_low or val > iqr_bound_high

            if is_z_outlier or is_iqr_outlier:
                direction = "unusually high" if val > mean else "unusually low"
                anomalies.append({
                    "label": label,
                    "value": round(val, 2),
                    "z_score": round(z, 2),
                    "direction": direction,
                    "detection_method": ("Z-score" if is_z_outlier else "IQR"),
                    "diagnostic": (
                        f"{label_key.replace('_', ' ').title()} '{label}' recorded "
                        f"an {direction} {metric_key.replace('_', ' ')} of {val:,.2f} "
                        f"(Z = {z:+.2f} vs mean {mean:,.2f}). This pattern is "
                        f"associated with deviations in the underlying distribution "
                        f"and warrants further investigation."
                    )
                })

        # Narrative summary
        if not anomalies:
            narrative = (
                f"No statistical anomalies detected in {context_label} {metric_key.replace('_', ' ')} "
                f"(n={stats['n']}, mean={mean:.2f}, σ={std:.2f})."
            )
        else:
            labels_str = ", ".join(str(a["label"]) for a in anomalies[:3])
            narrative = (
                f"Detected {len(anomalies)} statistical outlier(s) in {context_label} "
                f"{metric_key.replace('_', ' ')}: {labels_str}. "
                f"These entities exhibit patterns deviating more than {cls.Z_THRESHOLD}σ from the mean "
                f"({mean:.2f} ± {std:.2f}). Observational data does not confirm causation."
            )

        return {
            "anomalies": anomalies,
            "stats": stats,
            "narrative": narrative,
            "metric_key": metric_key,
            "label_key": label_key
        }

    @classmethod
    def annotate_data(
        cls,
        data: list[dict[str, Any]],
        metric_key: str,
        label_key: str
    ) -> list[dict[str, Any]]:
        """
        Returns data rows with anomaly annotations (is_anomaly, z_score) appended.
        """
        if not data:
            return data

        result = cls.detect(data, metric_key, label_key)
        anomaly_labels = {a["label"]: a for a in result.get("anomalies", [])}

        annotated = []
        for row in data:
            r = dict(row)
            label = row.get(label_key)
            if label in anomaly_labels:
                r["is_anomaly"] = True
                r["z_score"] = anomaly_labels[label]["z_score"]
                r["anomaly_direction"] = anomaly_labels[label]["direction"]
            else:
                r["is_anomaly"] = False
                r["z_score"] = None
            annotated.append(r)
        return annotated
