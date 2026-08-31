from __future__ import annotations

import asyncio
from dataclasses import asdict
import json
from pathlib import Path
from typing import Any

from aiohttp import web
from jinja2 import Environment, FileSystemLoader, select_autoescape

from .metrics import CONTENT_TYPE_LATEST
from .scheduler import Priority, SchedulerSnapshot
from .state import DASHBOARD_HUB_KEY, METRICS_KEY, SCHEDULER_KEY, SETTINGS_KEY, TEMPLATE_ENVIRONMENT_KEY

PRODUCT_URL = "https://dzen.dev/chat/"


class DashboardHub:
    """Broadcasts the current queue state to connected dashboard clients."""

    def __init__(self) -> None:
        self._clients: set[web.WebSocketResponse] = set()

    async def connect(
        self, request: web.Request, snapshot: SchedulerSnapshot
    ) -> web.WebSocketResponse:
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


def create_template_environment() -> Environment:
    return Environment(
        loader=FileSystemLoader(Path(__file__).with_name("templates")),
        autoescape=select_autoescape(("html", "xml")),
    )


def _parse_input(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list) and value and all(isinstance(item, str) for item in value):
        return value
    raise web.HTTPBadRequest(text="input must be a string or non-empty array of strings")


async def embeddings(request: web.Request) -> web.Response:
    body = await request.json()
    if not isinstance(body, dict):
        raise web.HTTPBadRequest(text="request body must be an object")
    settings = request.app[SETTINGS_KEY]
    if body.get("model") != settings.model_id:
        raise web.HTTPBadRequest(text="unknown embedding model")
    if body.get("encoding_format", "float") != "float":
        raise web.HTTPBadRequest(text="only encoding_format=float is supported")
    priority: Priority = "batch" if request.headers.get("X-Dzen-Embedding-Priority") == "batch" else "realtime"
    scheduler = request.app[SCHEDULER_KEY]
    try:
        vectors = await asyncio.wait_for(
            scheduler.submit(_parse_input(body.get("input")), priority),
            timeout=settings.request_timeout_seconds,
        )
    except TimeoutError as exc:
        scheduler.record_timeout(priority)
        raise web.HTTPGatewayTimeout(text="embedding request timed out") from exc
    except RuntimeError as exc:
        raise web.HTTPServiceUnavailable(text=str(exc)) from exc
    return web.json_response(
        {
            "object": "list",
            "data": [
                {"object": "embedding", "index": index, "embedding": vector}
                for index, vector in enumerate(vectors)
            ],
            "model": settings.model_id,
            "usage": {"prompt_tokens": 0, "total_tokens": 0},
        }
    )


async def live(_request: web.Request) -> web.Response:
    return web.json_response({"status": "ok"})


async def ready(request: web.Request) -> web.Response:
    scheduler = request.app[SCHEDULER_KEY]
    if scheduler.draining:
        raise web.HTTPServiceUnavailable(text="embedding service is draining")
    return web.json_response({"status": "ok", "queues": scheduler.queue_sizes})


async def metrics(request: web.Request) -> web.Response:
    return web.Response(
        body=request.app[METRICS_KEY].render(),
        headers={"Content-Type": CONTENT_TYPE_LATEST},
    )


async def dashboard(request: web.Request) -> web.Response:
    settings = request.app[SETTINGS_KEY]
    template_environment = request.app[TEMPLATE_ENVIRONMENT_KEY]
    if not settings.dashboard_enabled:
        return web.Response(
            text=template_environment.get_template("dashboard_unavailable.html").render(
                product_url=PRODUCT_URL,
            ),
            content_type="text/html",
        )
    scheduler = request.app[SCHEDULER_KEY]
    return web.Response(
        text=template_environment.get_template("dashboard.html").render(
            model_id=settings.model_id,
            snapshot=scheduler.snapshot,
            snapshot_json=json.dumps(scheduler.snapshot.__dict__),
            product_url=PRODUCT_URL,
        ),
        content_type="text/html",
    )


async def docs(request: web.Request) -> web.Response:
    settings = request.app[SETTINGS_KEY]
    template_environment = request.app[TEMPLATE_ENVIRONMENT_KEY]
    host = settings.host
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    return web.Response(
        text=template_environment.get_template("docs.html").render(
            model_id=settings.model_id,
            service_url=f"http://{host}:{settings.port}",
        ),
        content_type="text/html",
    )


async def dashboard_data(request: web.Request) -> web.Response:
    snapshot: dict[str, int | float | None] = request.app[SCHEDULER_KEY].snapshot.__dict__
    return web.json_response(snapshot)


async def dashboard_websocket(request: web.Request) -> web.WebSocketResponse:
    settings = request.app[SETTINGS_KEY]
    if not settings.dashboard_enabled:
        raise web.HTTPNotFound()
    return await request.app[DASHBOARD_HUB_KEY].connect(request, request.app[SCHEDULER_KEY].snapshot)
