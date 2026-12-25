import json
import traceback
import uuid
from typing import Optional, Any, Dict
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.session import get_db, AsyncSessionLocal
from backend.app.db.models import User
from backend.app.services.auth import get_current_user
from backend.app.services import commerce
from backend.app.agent.graph import run_genie_turn, stream_genie_turn

router = APIRouter()

class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None

@router.post("")
async def chat_turn(
    body: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    session_id = body.session_id or str(uuid.uuid4())
    try:
        reply, tool_calls, final_session_id = await run_genie_turn(current_user, session_id, body.message)
        cart = await commerce.view_cart(db, current_user.id)
        return {
            "session_id": final_session_id,
            "reply": reply,
            "tool_calls": tool_calls,
            "cart": cart
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/stream")
async def chat_stream(
    body: ChatRequest,
    current_user: User = Depends(get_current_user)
):
    session_id = body.session_id or str(uuid.uuid4())

    async def event_generator():
        try:
            final_reply = ""
            tool_calls = []
            async for event in stream_genie_turn(current_user, session_id, body.message):
                if event.get("type") == "done":
                    final_reply = event.get("reply", "")
                    tool_calls = event.get("tool_calls", [])
                yield f"data: {json.dumps(event)}\n\n"
            
            async with AsyncSessionLocal() as stream_db:
                cart = await commerce.view_cart(stream_db, current_user.id)
            
            done_payload = {
                "type": "done",
                "session_id": session_id,
                "reply": final_reply,
                "tool_calls": tool_calls,
                "cart": cart
            }
            yield f"data: {json.dumps(done_payload, default=str)}\n\n"
        except Exception as e:
            traceback.print_exc()
            err_payload = {"type": "error", "detail": str(e)}
            yield f"data: {json.dumps(err_payload)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    )
