import json
import asyncio
import logging
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from backend.agents.agent_router import agent_router
from backend.analytics.synthesizer import AnalyticalSynthesizer
from backend.core.session_store import session_store

router = APIRouter()
logger = logging.getLogger(__name__)

class ChatRequest(BaseModel):
    query: str = Field(..., max_length=2000)
    session_id: str | None = None
    context: dict = {}

@router.post("/query")
async def process_query(request: ChatRequest):
    try:
        ctx = request.context.copy()
        if request.session_id:
            ctx["session_id"] = request.session_id
        response = await agent_router.route_query(request.query, ctx)
        data_dict = response.model_dump()
        if not data_dict.get("follow_up_suggestions") and response.data:
            try:
                from backend.analytics.follow_up_generator import FollowUpGenerator
                history = []
                state_dict = None
                if request.session_id:
                    history = session_store.get_history(request.session_id, limit=6)
                    state_obj = session_store.get_analytical_state(request.session_id)
                    state_dict = state_obj.model_dump() if hasattr(state_obj, "model_dump") else state_obj
                follow_ups = await FollowUpGenerator.generate_follow_ups(
                    request.query,
                    response.insight or "",
                    history=history,
                    data=response.data,
                    analytical_state=state_dict
                )
                if follow_ups:
                    data_dict["follow_up_suggestions"] = follow_ups
            except Exception:
                pass
        return data_dict

    except Exception as e:
        logger.error(f"Error processing query: {e}")
        return {"status": "ERROR", "message": str(e)}

@router.post("/stream")
async def stream_query(request: ChatRequest):
    """
    Streams analytical execution events over Server-Sent Events (SSE).
    Yields:
      - event: thinking (stage info)
      - event: token_start
      - event: token (live token-by-token streaming narrative)
      - event: artifact (full Chart.js + structured response payload)
      - event: done
    """
    async def event_generator():
        try:
            # 1. Emit Initial Planning Event
            yield f"event: thinking\ndata: {json.dumps({'stage': 'Formulating analytical execution plan...'})}\n\n"
            await asyncio.sleep(0.01)

            ctx = request.context.copy()
            if request.session_id:
                ctx["session_id"] = request.session_id
            ctx["stream_tokens"] = True

            yield f"event: thinking\ndata: {json.dumps({'stage': 'Executing queries & compiling data artifacts...'})}\n\n"
            
            # Execute backend routing
            response = await agent_router.route_query(request.query, ctx)
            data_dict = response.model_dump()

            data = response.data or []
            plan_dict = {}
            if response.query_context:
                plan_dict = response.query_context.get("plan") or (
                    response.query_context.get("plans", [{}])[0] if response.query_context.get("plans") else {}
                )

            # 2. Live Token Streaming for AI Narrative
            yield "event: token_start\ndata: {}\n\n"
            streamed_tokens = []

            if data and plan_dict:
                # Stream cognitive LLM synthesis directly
                async for token in AnalyticalSynthesizer.synthesize_stream(data, plan_dict, request.query, ctx):
                    streamed_tokens.append(token)
                    yield f"event: token\ndata: {json.dumps({'text': token})}\n\n"
            else:
                # Conversational response, refusal, or clarification
                insight_text = data_dict.get("insight") or "Analysis complete."
                words = insight_text.split(" ")
                for i, word in enumerate(words):
                    chunk = word + (" " if i < len(words) - 1 else "")
                    streamed_tokens.append(chunk)
                    yield f"event: token\ndata: {json.dumps({'text': chunk})}\n\n"
                    await asyncio.sleep(0.005)

            full_insight = "".join(streamed_tokens).strip()
            if full_insight:
                # Retain clean insight in artifact payload and session store
                data_dict["insight"] = full_insight
                if request.session_id:
                    try:
                        session_store.update_latest_insight(request.session_id, full_insight)
                    except Exception as ex:
                        logger.debug(f"Could not update latest insight in session: {ex}")

            # Generate dynamic LLM conversational follow-up questions
            try:
                from backend.analytics.follow_up_generator import FollowUpGenerator
                history = []
                state_dict = None
                if request.session_id:
                    history = session_store.get_history(request.session_id, limit=6)
                    state_obj = session_store.get_analytical_state(request.session_id)
                    state_dict = state_obj.model_dump() if hasattr(state_obj, "model_dump") else state_obj
                follow_ups = await FollowUpGenerator.generate_follow_ups(
                    request.query,
                    full_insight or data_dict.get("insight", ""),
                    history=history,
                    data=data,
                    analytical_state=state_dict
                )
                if follow_ups:
                    data_dict["follow_up_suggestions"] = follow_ups
            except Exception as fe:
                logger.debug(f"Follow up generation error: {fe}")

            # 3. Emit Artifact Payload (chart, raw data, metrics, follow-up suggestions)
            yield f"event: artifact\ndata: {json.dumps(data_dict)}\n\n"
            yield "event: done\ndata: {}\n\n"

        except Exception as e:
            logger.error(f"Stream error: {e}")
            err_payload = {"status": "ERROR", "message": str(e)}
            yield f"event: error\ndata: {json.dumps(err_payload)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")
