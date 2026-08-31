from __future__ import annotations

import asyncio

from aiohttp import web
from jinja2 import Environment

from .config import Settings
from .dashboard import DashboardHub
from .metrics import Metrics
from .scheduler import EmbeddingScheduler


SETTINGS_KEY = web.AppKey("settings", Settings)
SCHEDULER_KEY = web.AppKey("scheduler", EmbeddingScheduler)
METRICS_KEY = web.AppKey("metrics", Metrics)
SCHEDULER_TASK_KEY = web.AppKey("scheduler_task", asyncio.Task[None])
TEMPLATE_ENVIRONMENT_KEY = web.AppKey("template_environment", Environment)
DASHBOARD_HUB_KEY = web.AppKey("dashboard_hub", DashboardHub)
