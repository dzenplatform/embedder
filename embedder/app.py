from __future__ import annotations

import asyncio
import contextlib
from typing import Any

from aiohttp import web

from .config import Settings
from .dashboard import DashboardHub
from .metrics import CONTENT_TYPE_LATEST, Metrics
from .runtime import Encoder, SentenceTransformerEncoder
from .scheduler import EmbeddingScheduler, Priority
from .state import DASHBOARD_HUB_KEY, METRICS_KEY, SCHEDULER_KEY, SCHEDULER_TASK_KEY, SETTINGS_KEY, TEMPLATE_ENVIRONMENT_KEY
from .views import create_template_environment, dashboard, dashboard_data, dashboard_websocket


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
    service_metrics = request.app[METRICS_KEY]
    return web.Response(body=service_metrics.render(), headers={"Content-Type": CONTENT_TYPE_LATEST})


async def startup(app: web.Application) -> None:
    scheduler = app[SCHEDULER_KEY]
    app[SCHEDULER_TASK_KEY] = asyncio.create_task(scheduler.run())


async def cleanup(app: web.Application) -> None:
    scheduler = app[SCHEDULER_KEY]
    scheduler.draining = True
    task = app[SCHEDULER_TASK_KEY]
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task
    await app[DASHBOARD_HUB_KEY].close()


def create_app(settings: Settings, encoder: Encoder) -> web.Application:
    service_metrics = Metrics()
    dashboard_hub = DashboardHub()
    scheduler = EmbeddingScheduler(
        encoder,
        realtime_max_inputs=settings.realtime_batch_max_inputs,
        realtime_max_chars=settings.realtime_batch_max_chars,
        batch_max_inputs=settings.batch_max_inputs,
        batch_max_chars=settings.batch_max_chars,
        metrics=service_metrics,
        state_listener=dashboard_hub.broadcast,
    )
    app = web.Application()
    app[SETTINGS_KEY] = settings
    app[SCHEDULER_KEY] = scheduler
    app[METRICS_KEY] = service_metrics
    app[DASHBOARD_HUB_KEY] = dashboard_hub
    app.router.add_get("/live", live)
    app.router.add_get("/ready", ready)
    app.router.add_get("/metrics", metrics)
    app.router.add_post("/v1/embeddings", embeddings)
    app[TEMPLATE_ENVIRONMENT_KEY] = create_template_environment()
    app.router.add_get("/dashboard", dashboard)
    if settings.dashboard_enabled:
        app.router.add_get("/dashboard/data", dashboard_data)
        app.router.add_get("/dashboard/ws", dashboard_websocket)
    app.on_startup.append(startup)
    app.on_cleanup.append(cleanup)
    return app


def main() -> None:
    settings = Settings.from_env()
    web.run_app(
        create_app(settings, SentenceTransformerEncoder(settings)),
        host=settings.host,
        port=settings.port,
    )
