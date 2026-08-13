"""WebSocket streaming of query progress."""

import asyncio

from fastapi import (
    APIRouter,
    WebSocket,
    WebSocketDisconnect,
)

from app.core.events import subscribe


router = APIRouter(
    tags=["WebSocket"]
)


@router.websocket(
    "/ws/cases/{case_id}/progress"
)
async def agent_progress_stream(
    websocket: WebSocket,
    case_id: str,
):
    # Optional token from the UI; progress is case-scoped, not a secret channel.
    _token = websocket.query_params.get("token")

    await websocket.accept()

    try:

        async for event in subscribe(case_id):

            await websocket.send_json(event)

            if event.get("type") == "query_completed":
                break

    except WebSocketDisconnect:
        return

    except asyncio.CancelledError:
        return