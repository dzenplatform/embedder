from __future__ import annotations

from dataclasses import asdict
from typing import TYPE_CHECKING

from aiohttp import web

if TYPE_CHECKING:
    from .scheduler import SchedulerSnapshot


class DashboardHub:
    """Broadcasts the current queue state to connected dashboard clients."""

    def __init__(self) -> None:
        self._clients: set[web.WebSocketResponse] = set()

    async def connect(self, request: web.Request, snapshot: SchedulerSnapshot) -> web.WebSocketResponse:
        websocket = web.WebSocketResponse(heartbeat=30)
        await websocket.prepare(request)
        self._clients.add(websocket)
        await websocket.send_json(self._message(snapshot))
        try:
            async for _message in websocket:
                pass
        finally:
            self._clients.discard(websocket)
        return websocket

    async def broadcast(self, snapshot: SchedulerSnapshot) -> None:
        message = self._message(snapshot)
        for websocket in tuple(self._clients):
            if websocket.closed:
                self._clients.discard(websocket)
                continue
            try:
                await websocket.send_json(message)
            except ConnectionError:
                self._clients.discard(websocket)

    async def close(self) -> None:
        for websocket in tuple(self._clients):
            await websocket.close()
        self._clients.clear()

    @staticmethod
    def _message(snapshot: SchedulerSnapshot) -> dict[str, object]:
        return {"object": "queue_snapshot", "data": asdict(snapshot)}
