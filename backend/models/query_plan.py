from pydantic import BaseModel
from typing import Dict, Any

class QueryPlan(BaseModel):
    tool_name: str
    arguments: Dict[str, Any]
