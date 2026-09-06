import re
from typing import Any
from backend.models.agent_response import AgentResponse
from backend.agents.evaluator import AnalyticalEvaluator

class SelfVerifier:
    """
    Automated pre-response verification gate.
    - Sanitizes text to remove unsupported causal claims.
    - Checks that numbers cited in narrative exist in the empirical result dataset.
    - Ensures chart specifications reference valid data keys to prevent UI render failures.
    """

    @classmethod
    def verify(cls, response: AgentResponse) -> AgentResponse:
        if not response or response.status != "SUCCESS":
            return response

        # 1. Enforce non-causal language on narrative insight
        if response.insight:
            response.insight = AnalyticalEvaluator.enforce_causal_restraint(response.insight)

        verification_notes = []

        # 2. Number verification
        if response.data and response.insight:
            dataset_numbers = set()
            for row in response.data:
                for val in row.values():
                    if isinstance(val, (int, float)):
                        dataset_numbers.add(round(float(val), 2))
                        dataset_numbers.add(int(val))

            # Extract numeric tokens from narrative
            narrative_numbers = re.findall(r"\b\d+(?:,\d+)*(?:\.\d+)?\b", response.insight)
            checked_count = 0
            unmatched = []
            for num_str in narrative_numbers:
                clean_num = num_str.replace(",", "")
                try:
                    num_val = float(clean_num)
                    # Ignore common trivial integers like 1-10 (limits, rankings, months)
                    if num_val in [1, 2, 3, 4, 5, 10, 2016, 2017, 2018]:
                        continue
                    checked_count += 1
                    # Check if close to any dataset number
                    matches = any(abs(num_val - dn) < 0.05 or abs((num_val - dn) / (dn + 1e-9)) < 0.02 for dn in dataset_numbers)
                    if not matches:
                        unmatched.append(clean_num)
                except ValueError:
                    continue

            if unmatched and checked_count > 0:
                verification_notes.append(f"Derived/unmatched numerical tokens in narrative: {unmatched[:3]}")

        # 3. Chart specification validation & auto-repair
        if response.chart and response.data:
            spec = response.chart.get("spec") or {}
            first_row = response.data[0] if len(response.data) > 0 else {}
            data_keys = set(first_row.keys())

            spec_keys_to_check = []
            for k in ["x", "y", "y1", "y2", "label", "value"]:
                if k in spec and spec[k]:
                    spec_keys_to_check.append(spec[k])

            missing_keys = [k for k in spec_keys_to_check if k not in data_keys]
            if missing_keys:
                verification_notes.append(f"Chart spec referenced missing columns {missing_keys}; chart disabled to prevent UI crash.")
                response.chart = None

        # 4. Attach verification metadata
        if response.query_context is None:
            response.query_context = {}
        response.query_context["self_verified"] = True
        if verification_notes:
            response.query_context["verification_notes"] = verification_notes

        return response
