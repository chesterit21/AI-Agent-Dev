# src/platform/backend/event_hub.py
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from typing import List

router = APIRouter()
connections: List[WebSocket] = []

async def broadcast(message: dict):
    living = []
    for conn in connections:
        try:
            await conn.send_json(message)
            living.append(conn)
        except Exception:
            pass
    connections[:] = living

@router.websocket("/ws/events")
async def ws_events(websocket: WebSocket):
    await websocket.accept()
    connections.append(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            # optional: kalau desktop kirim event balik
            print(f"[event_hub] got: {data}")
    except WebSocketDisconnect:
        connections.remove(websocket)
