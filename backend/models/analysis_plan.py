from enum import Enum
from typing import Any, Optional
from pydantic import BaseModel, Field

class AnalysisObjective(str, Enum):
    DIRECT = "DIRECT"
    TREND = "TREND"
    RANKING = "RANKING"
    COMPARISON = "COMPARISON"
    RELATIONSHIP = "RELATIONSHIP"
    ROOT_CAUSE = "ROOT_CAUSE"
    MULTI_DIMENSIONAL = "MULTI_DIMENSIONAL"
    ANOMALY = "ANOMALY"

class AnalysisStep(BaseModel):
    step_id: int = Field(..., description="1-based unique identifier for the step")
    objective: str = Field(..., description="Specific investigative objective for this step")
    tool_name: str = Field(..., description="Target MCP analytical tool name")
    arguments: dict[str, Any] = Field(default_factory=dict, description="Validated tool arguments")
    depends_on: list[int] = Field(default_factory=list, description="List of step_ids this step depends on")
    input_from: Optional[dict[str, str]] = Field(
        default=None, 
        description="Mapping of argument name to extraction directive from prior step, e.g. {'categories': 'top_entities:category'}"
    )
    expected_output: Optional[str] = Field(default=None, description="Expected grain or metric from output")
    reason: Optional[str] = Field(default=None, description="Analytical justification for including this step")

class AnalysisPlan(BaseModel):
    goal: str = Field(..., description="High-level analytical goal extracted from user query")
    objective_type: AnalysisObjective = Field(..., description="Analytical classification")
    steps: list[AnalysisStep] = Field(default_factory=list, description="Ordered execution steps")
    max_steps: int = Field(default=4, description="Hard bound on execution steps")
    hypothesis: Optional[str] = Field(default=None, description="Working analytical hypothesis if root-cause query")
    is_replanned: bool = Field(default=False, description="Flag indicating if plan was refined after evaluation")

class StepResult(BaseModel):
    step_id: int
    tool_name: str
    arguments: dict[str, Any]
    data: list[dict[str, Any]] = Field(default_factory=list)
    success: bool = True
    error: Optional[str] = None
    execution_time_ms: float = 0.0

class PlanExecutionResult(BaseModel):
    plan: AnalysisPlan
    step_results: dict[int, StepResult] = Field(default_factory=dict)
    composed_data: list[dict[str, Any]] = Field(default_factory=list)
    primary_grain: Optional[str] = None
    total_execution_time_ms: float = 0.0
    is_sufficient: bool = True
    evaluator_notes: Optional[str] = None

class EvaluationResult(BaseModel):
    is_sufficient: bool = Field(..., description="Whether evidence is adequate to answer the query")
    metric_coverage: bool = Field(default=True, description="Whether all requested metrics are covered")
    grain_compatible: bool = Field(default=True, description="Whether grains of composed steps are aligned")
    needs_replan: bool = Field(default=False, description="Whether an additional step should be added")
    suggested_step: Optional[AnalysisStep] = Field(default=None, description="Candidate follow-up step if replanning")
    sample_size: int = Field(default=0, description="Total sample rows or order count evaluated")
    confidence: str = Field(default="HIGH", description="Confidence level: HIGH, MEDIUM, or LOW")
    limitations: Optional[str] = Field(default=None, description="Analytical limitations or boundary disclosures")
    notes: Optional[str] = Field(default=None, description="Diagnostic evaluator notes")

