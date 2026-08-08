"""WebSocket streaming of agent progress. [Person A] — TODO"""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

router = APIRouter(tags=["WebSocket"])


@router.websocket("/ws/cases/{case_id}/progress")
async def agent_progress_stream(websocket: WebSocket, case_id: str):
    await websocket.accept()
    try:
        await websocket.send_json({
            "type": "status",
            "case_id": case_id,
            "message": "WebSocket connected — agent progress streaming not implemented yet",
        })
        while True:
            # Keep connection; real impl will push agent events
            await websocket.receive_text()
    except WebSocketDisconnect:
        return
