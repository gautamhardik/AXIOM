from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from backend.dashboard.store import store
import logging
from typing import Any, Dict, List

router = APIRouter()
logger = logging.getLogger(__name__)

class SaveChartRequest(BaseModel):
    title: str
    query: str
    chart_spec: Dict[str, Any]
    raw_data: List[Dict[str, Any]]
    insight: str

@router.post("/charts")
def save_chart(request: SaveChartRequest):
    try:
        chart_id = store.save_chart(request.title, request.query, request.chart_spec, request.raw_data, request.insight)
        return {"status": "SUCCESS", "id": chart_id}
    except Exception as e:
        logger.error(f"Error saving chart: {e}")
        return {"status": "ERROR", "message": str(e)}

@router.delete("/charts")
def delete_all_charts():
    try:
        store.clear_all_charts()
        return {"status": "SUCCESS", "message": "All pinned charts cleared."}
    except Exception as e:
        logger.error(f"Error clearing charts: {e}")
        return {"status": "ERROR", "message": str(e)}

@router.get("/charts")
def get_charts():
    try:
        return {"status": "SUCCESS", "data": store.get_charts()}
    except Exception as e:
        logger.error(f"Error getting charts: {e}")
        return {"status": "ERROR", "message": str(e)}

@router.delete("/charts/{chart_id}")
def delete_chart(chart_id: int):
    try:
        chart = store.get_chart(chart_id)
        if not chart:
            raise HTTPException(status_code=404, detail=f"Chart {chart_id} not found")
        store.delete_chart(chart_id)
        return {"status": "SUCCESS"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting chart: {e}")
        return {"status": "ERROR", "message": str(e)}

@router.post("/charts/{chart_id}/refresh")
async def refresh_chart(chart_id: int):
    try:
        chart = store.get_chart(chart_id)
        if not chart:
            raise HTTPException(status_code=404, detail=f"Chart {chart_id} not found")
            
        from backend.agents.agent_router import agent_router
        from backend.dashboard.diff_engine import DiffEngine
        
        # Re-run query
        response = await agent_router.route_query(chart["query"])
        new_data = response.data
        new_spec = response.chart
        new_insight = response.insight
        
        # Determine entity key and value key for DiffEngine
        old_data = chart["raw_data"] or []
        diff_res = {"changes": []}
        significant = False
        
        if old_data and new_data:
            keys = list(old_data[0].keys())
            entity_key = keys[0] if len(keys) > 0 else None
            val_key = keys[1] if len(keys) > 1 else None
            
            if entity_key and val_key:
                diff_res = DiffEngine.compare(old_data, new_data, entity_key, val_key)
                for change in diff_res.get("changes", []):
                    if change.get("relative_diff", 0) >= 0.05:
                        significant = True
                        break
        
        # Update db
        store.update_chart(chart_id, new_spec, new_data, new_insight)
        
        return {
            "status": "SUCCESS", 
            "data": new_data, 
            "chart": new_spec,
            "insight": new_insight,
            "diff": diff_res,
            "significant": significant
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error refreshing chart: {e}")
        return {"status": "ERROR", "message": str(e)}
