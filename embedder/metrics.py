from __future__ import annotations

from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)

from typing import Literal


Priority = Literal["realtime", "batch"]


class Metrics:
    """Prometheus instruments owned by a single embedder application."""

    def __init__(self, registry: CollectorRegistry | None = None) -> None:
        self.registry = registry or CollectorRegistry(auto_describe=True)
        self.requests = Counter(
            "dzen_embedder_requests_total",
            "Completed embedding requests.",
            ("priority", "status"),
            registry=self.registry,
        )
        self.input_items = Counter(
            "dzen_embedder_input_items_total",
            "Input texts accepted for embedding.",
            ("priority",),
            registry=self.registry,
        )
        self.queue_size = Gauge(
            "dzen_embedder_queue_size",
            "Current number of queued embedding requests.",
            ("priority",),
            registry=self.registry,
        )
        self.inflight = Gauge(
            "dzen_embedder_inflight_encodes",
            "Encoding batches currently running.",
            registry=self.registry,
        )
        self.encode_duration = Histogram(
            "dzen_embedder_encode_duration_seconds",
            "Duration of model encoding batches.",
            ("priority",),
            registry=self.registry,
        )

    def observe_queue_sizes(self, sizes: dict[str, int]) -> None:
        for priority in ("realtime", "batch"):
            self.queue_size.labels(priority=priority).set(sizes[priority])

    def record_submission(self, priority: Priority, input_count: int) -> None:
        self.input_items.labels(priority=priority).inc(input_count)

    def record_completion(self, priority: Priority, status: str) -> None:
        self.requests.labels(priority=priority, status=status).inc()

    def render(self) -> bytes:
        return generate_latest(self.registry)
