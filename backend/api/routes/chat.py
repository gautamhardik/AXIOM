"""Chat endpoints: Server-Sent Events stream and a plain JSON variant."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from backend.api.deps import workspace_id
from backend.engine.pipeline import answer_events, answer_json
from backend.tools.common import safe_json

router = APIRouter()
logger = logging.getLogger(__name__)


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000)
    conversation_id: str = Field("default", min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")


def _sse(event: str, data: object) -> str:
    return f"event: {event}\ndata: {safe_json(data)}\n\n"


@router.post("/stream")
async def stream(req: ChatRequest, ws: str = Depends(workspace_id)) -> StreamingResponse:
    async def gen() -> AsyncIterator[str]:
        try:
            async for ev in answer_events(req.question, ws, req.conversation_id):
                yield _sse(ev["event"], ev["data"])
        except Exception:  # pragma: no cover - last-resort guard so the client always gets a terminal event
            logger.exception("Unhandled error while answering %r", req.question)
            yield _sse("error", {"message": "Something went wrong while answering. Please try again."})

    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.post("/query")
async def query(req: ChatRequest, ws: str = Depends(workspace_id)) -> dict:
    return await answer_json(req.question, ws, req.conversation_id)
