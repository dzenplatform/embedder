from __future__ import annotations

import asyncio
from collections import deque
from dataclasses import dataclass
from typing import Literal

from .runtime import Encoder, vectors_from_result


Priority = Literal["realtime", "batch"]


@dataclass
class Job:
    inputs: list[str]
    result: asyncio.Future[list[list[float]]]


class EmbeddingScheduler:
    def __init__(
        self,
        encoder: Encoder,
        *,
        realtime_max_inputs: int,
        realtime_max_chars: int,
        batch_max_inputs: int,
        batch_max_chars: int,
    ) -> None:
        self._encoder = encoder
        self._realtime: deque[Job] = deque()
        self._batch: deque[Job] = deque()
        self._wakeup = asyncio.Event()
        self.draining = False
        self._limits = {
            "realtime": (realtime_max_inputs, realtime_max_chars),
            "batch": (batch_max_inputs, batch_max_chars),
        }

    @property
    def queue_sizes(self) -> dict[str, int]:
        return {"realtime": len(self._realtime), "batch": len(self._batch)}

    async def submit(self, inputs: list[str], priority: Priority) -> list[list[float]]:
        if self.draining:
            raise RuntimeError("embedding service is draining")
        future: asyncio.Future[list[list[float]]] = asyncio.get_running_loop().create_future()
        job = Job(inputs=inputs, result=future)
        (self._realtime if priority == "realtime" else self._batch).append(job)
        self._wakeup.set()
        return await future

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
            if not jobs:
                continue
            inputs = [value for job in jobs for value in job.inputs]
            try:
                vectors = await asyncio.to_thread(self._encode, inputs)
            except Exception as exc:
                for job in jobs:
                    if not job.result.done():
                        job.result.set_exception(exc)
                continue
            offset = 0
            for job in jobs:
                count = len(job.inputs)
                if not job.result.done():
                    job.result.set_result(vectors[offset : offset + count])
                offset += count

    def _encode(self, inputs: list[str]) -> list[list[float]]:
        return vectors_from_result(
            self._encoder.encode(
                inputs,
                normalize_embeddings=True,
                batch_size=len(inputs),
                show_progress_bar=False,
            )
        )
