from fastapi import APIRouter
from pydantic import BaseModel
from backend.agents.agent_router import agent_router
import logging

router = APIRouter()
logger = logging.getLogger(__name__)

class ChatRequest(BaseModel):
    query: str
    session_id: str | None = None
    context: dict = {}

@router.post("/query")
async def process_query(request: ChatRequest):
    try:
        ctx = request.context.copy()
        if request.session_id:
            ctx["session_id"] = request.session_id
        response = await agent_router.route_query(request.query, ctx)
        return response.model_dump()

    except Exception as e:
        logger.error(f"Error processing query: {e}")
        return {"status": "ERROR", "message": str(e)}
