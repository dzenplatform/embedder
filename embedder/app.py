from __future__ import annotations

import argparse
import asyncio
import contextlib
from pathlib import Path

from aiohttp import web
from huggingface_hub import snapshot_download

from .config import Settings
from .metrics import Metrics
from .routes import setup_routes
from .runtime import Encoder, SentenceTransformerEncoder
from .scheduler import EmbeddingScheduler
from .state import DASHBOARD_HUB_KEY, METRICS_KEY, SCHEDULER_KEY, SCHEDULER_TASK_KEY, SETTINGS_KEY, TEMPLATE_ENVIRONMENT_KEY
from .views import DashboardHub, create_template_environment


def fetch_model(*, model_id: str, model_dir: Path) -> Path:
    snapshot_download(repo_id=model_id, local_dir=str(model_dir))
    if not (model_dir / "modules.json").is_file():
        raise RuntimeError(f"downloaded model is incomplete: {model_dir}")
    return model_dir


def fetch_model_main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-id", required=True)
    parser.add_argument("--model-dir", required=True, type=Path)
    args = parser.parse_args()
    fetch_model(model_id=args.model_id, model_dir=args.model_dir)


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
    app[TEMPLATE_ENVIRONMENT_KEY] = create_template_environment()
    setup_routes(app)
    app.on_startup.append(startup)
    app.on_cleanup.append(cleanup)
    return app


def main() -> None:
    settings = Settings.load()
    web.run_app(
        create_app(settings, SentenceTransformerEncoder(settings)),
        host=settings.host,
        port=settings.port,
    )
