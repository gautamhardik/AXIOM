from typing import Optional, Any
from pydantic import BaseModel, Field

class Evidence(BaseModel):
    """
    Formal analytical evidence record accompanying copilot conclusions.
    Enforces empirical traceability, calculation clarity, and limitation disclosures.
    """
    claim: str = Field(..., description="The factual or analytical assertion being made")
    calculation: Optional[str] = Field(None, description="Exact formula or arithmetic derivation backing the claim")
    sample_size: int = Field(default=0, description="Total sample rows or order count evaluated")
    confidence: str = Field(default="HIGH", description="Confidence classification: HIGH, MEDIUM, or LOW")
    limitations: Optional[str] = Field(
        default="Based on delivered orders in the Brazilian Olist dataset; reflects observational associations.",
        description="Explicit methodological boundaries and scope limitations"
    )
    metrics_evaluated: list[str] = Field(default_factory=list, description="Primary metrics used in the evaluation")
    grain: Optional[str] = Field(None, description="Analytical unit of observation (period, category, seller, state)")
