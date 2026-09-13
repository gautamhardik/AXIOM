from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any

class TemporalBounds(BaseModel):
    from_date: Optional[str] = None
    to_date: Optional[str] = None

class SpatialBounds(BaseModel):
    state: Optional[str] = None

class ActiveEntities(BaseModel):
    categories: List[str] = Field(default_factory=list)
    seller_ids: List[str] = Field(default_factory=list)

class AnalyticalState(BaseModel):
    active_objective: Optional[str] = None
    investigation_stage: Optional[str] = None
    temporal_bounds: TemporalBounds = Field(default_factory=TemporalBounds)
    spatial_bounds: SpatialBounds = Field(default_factory=SpatialBounds)
    active_entities: ActiveEntities = Field(default_factory=ActiveEntities)
    
    # Store the last explicit query and tool used for fallback referencing
    last_query: Optional[str] = None
    last_tool: Optional[str] = None
