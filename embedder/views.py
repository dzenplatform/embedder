from __future__ import annotations

from pathlib import Path

from aiohttp import web
from jinja2 import Environment, FileSystemLoader, select_autoescape

from .state import DASHBOARD_HUB_KEY, SCHEDULER_KEY, SETTINGS_KEY, TEMPLATE_ENVIRONMENT_KEY

PRODUCT_URL = "https://dzen.dev/chat/"


def create_template_environment() -> Environment:
    return Environment(
        loader=FileSystemLoader(Path(__file__).with_name("templates")),
        autoescape=select_autoescape(("html", "xml")),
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
            product_url=PRODUCT_URL,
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
