import json
import asyncio
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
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

@router.post("/stream")
async def stream_query(request: ChatRequest):
    """
    Streams analytical execution events over Server-Sent Events (SSE).
    Yields:
      - event: thinking (stage info)
      - event: token (word-by-word streaming narrative)
      - event: artifact (full Chart.js + structured response payload)
      - event: done
    """
    async def event_generator():
        try:
            # 1. Emit Initial Planning Event
            yield f"event: thinking\ndata: {json.dumps({'stage': 'Classifying query intent and formulating execution plan...'})}\n\n"
            await asyncio.sleep(0.05)

            ctx = request.context.copy()
            if request.session_id:
                ctx["session_id"] = request.session_id

            yield f"event: thinking\ndata: {json.dumps({'stage': 'Querying Olist database via MCP analytical tool engine...'})}\n\n"
            
            # Execute backend routing
            response = await agent_router.route_query(request.query, ctx)
            data_dict = response.model_dump()

            # 2. Progressive Token Streaming for AI Narrative
            insight_text = data_dict.get("insight") or "Analysis complete."
            words = insight_text.split(" ")
            
            yield "event: token_start\ndata: {}\n\n"
            for i, word in enumerate(words):
                chunk = word + (" " if i < len(words) - 1 else "")
                yield f"event: token\ndata: {json.dumps({'text': chunk})}\n\n"
                await asyncio.sleep(0.015)

            # 3. Emit Artifact Payload (chart, raw data, metrics, assumptions)
            yield f"event: artifact\ndata: {json.dumps(data_dict)}\n\n"
            yield "event: done\ndata: {}\n\n"

        except Exception as e:
            logger.error(f"Stream error: {e}")
            err_payload = {"status": "ERROR", "message": str(e)}
            yield f"event: error\ndata: {json.dumps(err_payload)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")
