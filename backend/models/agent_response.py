from pydantic import BaseModel
from typing import Any, Optional, Dict, List

class AgentResponse(BaseModel):
    status: str
    query: str
    data: list
    chart: Optional[Dict[str, Any]] = None
    chart_type: Optional[str] = None
    chart_justification: Optional[str] = None
    alternative_chart: Optional[Dict[str, Any]] = None
    insight: Optional[str] = None
    assumptions: Optional[List[str]] = None
    query_context: Optional[Dict[str, Any]] = None
    follow_up_suggestions: Optional[List[Dict[str, str]]] = None
