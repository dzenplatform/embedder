from __future__ import annotations

import asyncio

import numpy as np
import pytest
from aiohttp.test_utils import make_mocked_request

from embedder.app import create_app
from embedder.config import Settings


class Encoder:
    def encode(self, texts, **_kwargs):
        return np.array([[float(len(text))] for text in texts])


@pytest.mark.asyncio
async def test_disabled_dashboard_shows_product_link() -> None:
    app = create_app(Settings(dashboard_enabled=False), Encoder())
    request = make_mocked_request("GET", "/dashboard", app=app)
    resolved = await app.router.resolve(request)
    response = await resolved.handler(request)
    assert response.content_type == "text/html"
    assert b"\xd0\x94\xd0\xb0\xd1\x88\xd0\xb1\xd0\xbe\xd1\x80\xd0\xb4 \xd0\xbd\xd0\xb5 \xd0\xb4\xd0\xbe\xd1\x81\xd1\x82\xd1\x83\xd0\xbf\xd0\xb5\xd0\xbd" in response.body
    assert b"https://dzen.dev/chat/" in response.body

    data_route = await app.router.resolve(make_mocked_request("GET", "/dashboard/data", app=app))
    assert data_route.http_exception.status == 404


@pytest.mark.asyncio
async def test_dashboard_and_prometheus_metrics_are_exposed_when_enabled() -> None:
    app = create_app(Settings(dashboard_enabled=True), Encoder())
    dashboard_request = make_mocked_request("GET", "/dashboard", app=app)
    dashboard_match = await app.router.resolve(dashboard_request)
    dashboard_response = await dashboard_match.handler(dashboard_request)
    assert dashboard_response.content_type == "text/html"
    assert b"Embedding queue" in dashboard_response.body
    assert b"https://dzen.dev/chat/" in dashboard_response.body

    metrics_request = make_mocked_request("GET", "/metrics", app=app)
    metrics_match = await app.router.resolve(metrics_request)
    metrics_response = await metrics_match.handler(metrics_request)
    assert metrics_response.headers["Content-Type"].startswith("text/plain")
    assert b"dzen_embedder_queue_size" in metrics_response.body


def test_environment_configuration_is_validated(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DZEN_EMBEDDER_PORT", "8092")
    monkeypatch.setenv("DZEN_EMBEDDER_DASHBOARD_ENABLED", "true")
    monkeypatch.setenv("DZEN_EMBEDDER_DEVICE", "mps")
    settings = Settings.from_env()
    assert settings.port == 8092
    assert settings.dashboard_enabled is True
    assert settings.device == "mps"
