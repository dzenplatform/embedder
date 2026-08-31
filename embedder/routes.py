from __future__ import annotations

from aiohttp import web

from .state import SETTINGS_KEY
from .views import (
    dashboard,
    dashboard_data,
    dashboard_websocket,
    docs,
    embeddings,
    live,
    metrics,
    ready,
)


def setup_routes(app: web.Application) -> None:
    """Register HTTP routes in one place, grouped by responsibility."""

    add = app.router.add_route

    # observability
    add("GET", "/live", live, name="live")
    add("GET", "/ready", ready, name="ready")
    add("GET", "/metrics", metrics, name="metrics")

    # public API
    add("POST", "/v1/embeddings", embeddings, name="embeddings")
    add("GET", "/docs", docs, name="docs")

    # dashboard
    add("GET", "/", dashboard, name="dashboard")
    add("GET", "/dashboard", dashboard, name="dashboard_alias")
    if app[SETTINGS_KEY].dashboard_enabled:
        add("GET", "/dashboard/data", dashboard_data, name="dashboard_data")
        add("GET", "/dashboard/ws", dashboard_websocket, name="dashboard_websocket")
