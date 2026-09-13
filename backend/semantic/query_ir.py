"""
PISTA Phase 3 - SemanticQuery Intermediate Representation (IR)
Defines the strict typed schema for analytical requests emitted by the planner,
with built-in validation for complexity boundaries.
"""

from enum import Enum
from typing import List, Optional, Any, Tuple, Literal
from pydantic import BaseModel, Field, field_validator, model_validator


class SemanticMetric(str, Enum):
    REVENUE = "revenue"
    GMV = "gmv"
    ORDER_COUNT = "order_count"
    CUSTOMER_COUNT = "customer_count"
    AVERAGE_TICKET = "average_ticket"
    AVERAGE_FREIGHT = "average_freight"
    AVERAGE_REVIEW_SCORE = "average_review_score"
    TOTAL_PAYMENT_VALUE = "total_payment_value"


class FilterOperator(str, Enum):
    EQ = "="
    NEQ = "!="
    GT = ">"
    GTE = ">="
    LT = "<"
    LTE = "<="
    IN = "IN"
    BETWEEN = "BETWEEN"
    LIKE = "LIKE"


class SemanticFilter(BaseModel):
    table: Optional[str] = None
    field: str
    operator: FilterOperator
    value: Any


class OrderDirection(str, Enum):
    ASC = "ASC"
    DESC = "DESC"


class SemanticOrderBy(BaseModel):
    field: str
    direction: OrderDirection = OrderDirection.DESC


class SemanticQuery(BaseModel):
    """
    Intermediate Representation (IR) for analytical questions.
    The LLM outputs strictly this representation.
    """
    dimensions: List[str] = Field(default_factory=list, description="Columns to project and group by, e.g. ['customer_state', 'order_year']")
    metrics: List[SemanticMetric] = Field(default_factory=list, description="Canonical metrics to compute")
    filters: List[SemanticFilter] = Field(default_factory=list, description="Filter criteria")
    group_by: List[str] = Field(default_factory=list, description="Grouping expressions or columns")
    order_by: List[SemanticOrderBy] = Field(default_factory=list, description="Ordering criteria")
    limit: int = Field(default=100, ge=1, le=100, description="Result cardinality limit on final aggregated output")
    
    # Flags for grain and spatial features
    calculate_distance: bool = Field(default=False, description="True if query asks for customer-to-seller distance")
    cohort_period_days: Optional[int] = Field(default=None, description="Days for repeat purchase cohort (e.g. 30, 60, 90)")

    @model_validator(mode="after")
    def validate_complexity_limits(self):
        """Enforces design review complexity limits."""
        if len(self.dimensions) > 5:
            raise ValueError(f"Max dimensions exceeded: {len(self.dimensions)} > 5")
        if len(self.metrics) > 5:
            raise ValueError(f"Max metrics exceeded: {len(self.metrics)} > 5")
        if len(self.filters) > 20:
            raise ValueError(f"Max filters exceeded: {len(self.filters)} > 20")
        if not self.metrics and not self.dimensions and not self.calculate_distance and self.cohort_period_days is None:
            raise ValueError("Query must request at least one metric, dimension, distance calculation, or cohort.")
        return self
