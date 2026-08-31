from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from aiohttp import web
from jinja2 import Environment

from .config import Settings
from .metrics import Metrics
from .scheduler import EmbeddingScheduler

if TYPE_CHECKING:
    from .views import DashboardHub


SETTINGS_KEY = web.AppKey("settings", Settings)
SCHEDULER_KEY = web.AppKey("scheduler", EmbeddingScheduler)
METRICS_KEY = web.AppKey("metrics", Metrics)
SCHEDULER_TASK_KEY = web.AppKey("scheduler_task", asyncio.Task[None])
TEMPLATE_ENVIRONMENT_KEY = web.AppKey("template_environment", Environment)
DASHBOARD_HUB_KEY: web.AppKey["DashboardHub"] = web.AppKey("dashboard_hub", object)
