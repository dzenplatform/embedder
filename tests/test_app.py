from __future__ import annotations

import asyncio
import io
import time

import numpy as np
import pytest
from aiohttp.test_utils import TestClient, TestServer, make_mocked_request

from embedder.app import create_app
from embedder.config import Settings, yaml_load


class Encoder:
    def encode(self, texts, **_kwargs):
        return np.array([[float(len(text))] for text in texts])


class SlowEncoder(Encoder):
    def encode(self, texts, **_kwargs):
        time.sleep(0.05)
        return super().encode(texts)


@pytest.mark.asyncio
async def test_disabled_dashboard_shows_product_link() -> None:
    app = create_app(Settings(host="0.0.0.0", port=18091, dashboard_enabled=False), Encoder())
    root_request = make_mocked_request("GET", "/", app=app)
    root_match = await app.router.resolve(root_request)
    root_response = await root_match.handler(root_request)
    assert root_response.content_type == "text/html"
    assert b"Dashboard unavailable" in root_response.body
    assert b'href="/docs"' in root_response.body

    request = make_mocked_request("GET", "/dashboard", app=app)
    resolved = await app.router.resolve(request)
    response = await resolved.handler(request)
    assert response.content_type == "text/html"
    assert b"Dashboard unavailable" in response.body
    assert b"https://dzen.dev/chat/" in response.body

    docs_route = await app.router.resolve(make_mocked_request("GET", "/docs", app=app))
    docs_response = await docs_route.handler(make_mocked_request("GET", "/docs", app=app))
    assert docs_response.content_type == "text/html"
    assert b"http://0.0.0.0:18091/v1/embeddings" in docs_response.body
    assert b"100 realtime requests" in docs_response.body
    assert b"100 batch requests" in docs_response.body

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
    root_request = make_mocked_request("GET", "/", app=app)
    root_match = await app.router.resolve(root_request)
    root_response = await root_match.handler(root_request)
    assert root_response.content_type == "text/html"
    assert b"Embedding queue" in root_response.body
    assert b"Loaded model: deepvk/USER-bge-m3" in root_response.body
    assert b"Service memory" in root_response.body

    dashboard_request = make_mocked_request("GET", "/dashboard", app=app)
    dashboard_match = await app.router.resolve(dashboard_request)
    dashboard_response = await dashboard_match.handler(dashboard_request)
    assert dashboard_response.content_type == "text/html"
    assert b"Embedding queue" in dashboard_response.body
    assert b'href="/docs"' in dashboard_response.body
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
        assert initial["data"]["process_rss_bytes"] is not None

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
    monkeypatch.setenv("PORT", "8092")
    monkeypatch.setenv("DASHBOARD_ENABLED", "true")
    monkeypatch.setenv("DEVICE", "mps")
    settings = Settings.load()
    assert settings.port == 8092
    assert settings.dashboard_enabled is True
    assert settings.device == "mps"


def test_yaml_environment_value_is_expanded(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOCAL_TEST_PORT", "18093")
    config = yaml_load(io.StringIO("port: !env $LOCAL_TEST_PORT\n"))
    assert config == {"port": "18093"}
