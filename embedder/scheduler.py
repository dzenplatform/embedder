from __future__ import annotations

import asyncio
from collections import deque
from dataclasses import dataclass
import time
from collections.abc import Awaitable, Callable
from typing import Literal

from .metrics import Metrics
from .process import rss_bytes
from .runtime import Encoder, vectors_from_result


Priority = Literal["realtime", "batch"]
StateListener = Callable[["SchedulerSnapshot"], Awaitable[None]]


@dataclass
class Job:
    inputs: list[str]
    result: asyncio.Future[list[list[float]]]


@dataclass(frozen=True)
class SchedulerSnapshot:
    realtime_queue: int
    batch_queue: int
    accepted_realtime: int
    accepted_batch: int
    completed: int
    failed: int
    timed_out: int
    encoded_inputs: int
    active_batch_inputs: int
    last_encode_seconds: float | None
    process_rss_bytes: int | None


class EmbeddingScheduler:
    def __init__(
        self,
        encoder: Encoder,
        *,
        realtime_max_inputs: int,
        realtime_max_chars: int,
        batch_max_inputs: int,
        batch_max_chars: int,
        metrics: Metrics,
        state_listener: StateListener | None = None,
    ) -> None:
        self._encoder = encoder
        self._realtime: deque[Job] = deque()
        self._batch: deque[Job] = deque()
        self._wakeup = asyncio.Event()
        self._metrics = metrics
        self._state_listener = state_listener
        self.draining = False
        self._accepted_realtime = 0
        self._accepted_batch = 0
        self._completed = 0
        self._failed = 0
        self._timed_out = 0
        self._encoded_inputs = 0
        self._active_batch_inputs = 0
        self._last_encode_seconds: float | None = None
        self._limits = {
            "realtime": (realtime_max_inputs, realtime_max_chars),
            "batch": (batch_max_inputs, batch_max_chars),
        }

    @property
    def queue_sizes(self) -> dict[str, int]:
        return {"realtime": len(self._realtime), "batch": len(self._batch)}

    @property
    def snapshot(self) -> SchedulerSnapshot:
        return SchedulerSnapshot(
            realtime_queue=len(self._realtime),
            batch_queue=len(self._batch),
            accepted_realtime=self._accepted_realtime,
            accepted_batch=self._accepted_batch,
            completed=self._completed,
            failed=self._failed,
            timed_out=self._timed_out,
            encoded_inputs=self._encoded_inputs,
            active_batch_inputs=self._active_batch_inputs,
            last_encode_seconds=self._last_encode_seconds,
            process_rss_bytes=rss_bytes(),
        )

    async def submit(self, inputs: list[str], priority: Priority) -> list[list[float]]:
        if self.draining:
            raise RuntimeError("embedding service is draining")
        future: asyncio.Future[list[list[float]]] = asyncio.get_running_loop().create_future()
        job = Job(inputs=inputs, result=future)
        (self._realtime if priority == "realtime" else self._batch).append(job)
        if priority == "realtime":
            self._accepted_realtime += 1
        else:
            self._accepted_batch += 1
        self._metrics.record_submission(priority, len(inputs))
        self._metrics.observe_queue_sizes(self.queue_sizes)
        await self._publish_state()
        self._wakeup.set()
        return await future

    def record_timeout(self, priority: Priority) -> None:
        self._timed_out += 1
        self._metrics.record_completion(priority, "timeout")

    async def _publish_state(self) -> None:
        if self._state_listener is not None:
            await self._state_listener(self.snapshot)

    def _take_jobs(self, priority: Priority) -> list[Job]:
        queue = self._realtime if priority == "realtime" else self._batch
        max_inputs, max_chars = self._limits[priority]
        jobs: list[Job] = []
        input_count = 0
        char_count = 0
        while queue:
            job = queue[0]
            job_inputs = len(job.inputs)
            job_chars = sum(len(value) for value in job.inputs)
            if jobs and (input_count + job_inputs > max_inputs or char_count + job_chars > max_chars):
                break
            queue.popleft()
            if not job.result.cancelled():
                jobs.append(job)
                input_count += job_inputs
                char_count += job_chars
        return jobs

    async def run(self) -> None:
        while True:
            priority: Priority | None = "realtime" if self._realtime else "batch" if self._batch else None
            if priority is None:
                self._wakeup.clear()
                await self._wakeup.wait()
                continue
            jobs = self._take_jobs(priority)
            self._metrics.observe_queue_sizes(self.queue_sizes)
            await self._publish_state()
            if not jobs:
                continue
            inputs = [value for job in jobs for value in job.inputs]
            self._active_batch_inputs = len(inputs)
            self._metrics.inflight.inc()
            await self._publish_state()
            started_at = time.monotonic()
            try:
                vectors = await asyncio.to_thread(self._encode, inputs)
            except Exception as exc:
                self._last_encode_seconds = time.monotonic() - started_at
                self._metrics.encode_duration.labels(priority=priority).observe(self._last_encode_seconds)
                self._metrics.inflight.dec()
                self._active_batch_inputs = 0
                for job in jobs:
                    if not job.result.done():
                        job.result.set_exception(exc)
                        self._failed += 1
                        self._metrics.record_completion(priority, "error")
                await self._publish_state()
                continue
            self._last_encode_seconds = time.monotonic() - started_at
            self._metrics.encode_duration.labels(priority=priority).observe(self._last_encode_seconds)
            self._metrics.inflight.dec()
            self._active_batch_inputs = 0
            self._encoded_inputs += len(inputs)
            offset = 0
            for job in jobs:
                count = len(job.inputs)
                if not job.result.done():
                    job.result.set_result(vectors[offset : offset + count])
                    self._completed += 1
                    self._metrics.record_completion(priority, "ok")
                offset += count
            await self._publish_state()

    def _encode(self, inputs: list[str]) -> list[list[float]]:
        return vectors_from_result(
            self._encoder.encode(
                inputs,
                normalize_embeddings=True,
                batch_size=len(inputs),
                show_progress_bar=False,
            )
        )
