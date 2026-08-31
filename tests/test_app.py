from __future__ import annotations

import asyncio
import time

import numpy as np
import pytest
from aiohttp.test_utils import TestClient, TestServer, make_mocked_request

from embedder.app import create_app
from embedder.config import Settings


class Encoder:
    def encode(self, texts, **_kwargs):
        return np.array([[float(len(text))] for text in texts])


class SlowEncoder(Encoder):
    def encode(self, texts, **_kwargs):
        time.sleep(0.05)
        return super().encode(texts)


@pytest.mark.asyncio
async def test_disabled_dashboard_shows_product_link() -> None:
    app = create_app(Settings(dashboard_enabled=False), Encoder())
    request = make_mocked_request("GET", "/dashboard", app=app)
    resolved = await app.router.resolve(request)
    response = await resolved.handler(request)
    assert response.content_type == "text/html"
    assert b"Dashboard unavailable" in response.body
    assert b"https://dzen.dev/chat/" in response.body

    data_route = await app.router.resolve(
        make_mocked_request("GET", "/dashboard/data", app=app)
    )
    assert data_route.http_exception.status == 404
    websocket_route = await app.router.resolve(
        make_mocked_request("GET", "/dashboard/ws", app=app)
    )
    assert websocket_route.http_exception.status == 404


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


@pytest.mark.asyncio
async def test_dashboard_receives_queue_snapshots_over_websocket() -> None:
    app = create_app(Settings(dashboard_enabled=True), SlowEncoder())
    server = TestServer(app)
    client = TestClient(server)
    await client.start_server()
    try:
        websocket = await client.ws_connect("/dashboard/ws")
        initial = await websocket.receive_json(timeout=1)
        assert initial["object"] == "queue_snapshot"
        assert initial["data"]["realtime_queue"] == 0

        request = asyncio.create_task(
            client.post(
                "/v1/embeddings",
                json={"model": "deepvk/USER-bge-m3", "input": "realtime"},
            )
        )
        queued = await websocket.receive_json(timeout=1)
        assert queued["data"]["realtime_queue"] == 1
        response = await request
        assert response.status == 200
        response.release()
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_embedding_request_times_out() -> None:
    app = create_app(Settings(request_timeout_seconds=0.01), SlowEncoder())
    server = TestServer(app)
    client = TestClient(server)
    await client.start_server()
    try:
        response = await client.post(
            "/v1/embeddings",
            json={"model": "deepvk/USER-bge-m3", "input": "slow"},
        )
        assert response.status == 504
        assert await response.text() == "embedding request timed out"
    finally:
        await client.close()


def test_environment_configuration_is_validated(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("EMBEDDER_PORT", "8092")
    monkeypatch.setenv("EMBEDDER_DASHBOARD_ENABLED", "true")
    monkeypatch.setenv("EMBEDDER_DEVICE", "mps")
    settings = Settings.from_env()
    assert settings.port == 8092
    assert settings.dashboard_enabled is True
    assert settings.device == "mps"
