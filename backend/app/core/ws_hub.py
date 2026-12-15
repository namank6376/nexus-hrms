import asyncio
import json
from typing import Dict, Set

from fastapi import WebSocket


class WebSocketHub:
    """In-process pub/sub hub broadcasting real-time events per organization."""

    def __init__(self) -> None:
        self._connections: Dict[str, Set[WebSocket]] = {}

    async def connect(self, org_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections.setdefault(org_id, set()).add(websocket)

    def disconnect(self, org_id: str, websocket: WebSocket) -> None:
        conns = self._connections.get(org_id)
        if conns:
            conns.discard(websocket)
            if not conns:
                self._connections.pop(org_id, None)

    async def broadcast(self, org_id: str, payload: dict) -> None:
        conns = list(self._connections.get(org_id, set()))
        if not conns:
            return
        message = json.dumps(payload, default=str)
        dead = []
        for ws in conns:
            try:
                await ws.send_text(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(org_id, ws)

    def broadcast_sync(self, org_id: str, payload: dict) -> None:
        """Best-effort broadcast from synchronous FastAPI endpoints."""
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self.broadcast(org_id, payload))
        except RuntimeError:
            pass


ws_hub = WebSocketHub()
