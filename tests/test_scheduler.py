import asyncio

import numpy as np
import pytest

from embedder.scheduler import EmbeddingScheduler
from embedder.metrics import Metrics


class Encoder:
    def __init__(self):
        self.calls: list[list[str]] = []

    def encode(self, texts, **_kwargs):
        self.calls.append(list(texts))
        return np.array([[float(len(text))] for text in texts])


@pytest.mark.asyncio
async def test_realtime_jobs_run_before_batch() -> None:
    encoder = Encoder()
    scheduler = EmbeddingScheduler(
        encoder,
        realtime_max_inputs=10,
        realtime_max_chars=100,
        batch_max_inputs=10,
        batch_max_chars=100,
        metrics=Metrics(),
    )
    runner = asyncio.create_task(scheduler.run())
    try:
        batch = asyncio.create_task(scheduler.submit(["batch"], "batch"))
        realtime = asyncio.create_task(scheduler.submit(["live"], "realtime"))
        assert await realtime == [[4.0]]
        assert await batch == [[5.0]]
        assert encoder.calls[0] == ["live"]
        assert encoder.calls[1] == ["batch"]
    finally:
        runner.cancel()
        with pytest.raises(asyncio.CancelledError):
            await runner


@pytest.mark.asyncio
async def test_realtime_jobs_are_microbatched() -> None:
    encoder = Encoder()
    scheduler = EmbeddingScheduler(
        encoder,
        realtime_max_inputs=4,
        realtime_max_chars=100,
        batch_max_inputs=1,
        batch_max_chars=10,
        metrics=Metrics(),
    )
    first = asyncio.create_task(scheduler.submit(["one"], "realtime"))
    second = asyncio.create_task(scheduler.submit(["two"], "realtime"))
    runner = asyncio.create_task(scheduler.run())
    try:
        assert await first == [[3.0]]
        assert await second == [[3.0]]
        assert encoder.calls == [["one", "two"]]
    finally:
        runner.cancel()
        with pytest.raises(asyncio.CancelledError):
            await runner


@pytest.mark.asyncio
async def test_snapshot_tracks_queue_and_completed_work() -> None:
    encoder = Encoder()
    scheduler = EmbeddingScheduler(
        encoder,
        realtime_max_inputs=10,
        realtime_max_chars=100,
        batch_max_inputs=10,
        batch_max_chars=100,
        metrics=Metrics(),
    )
    job = asyncio.create_task(scheduler.submit(["queue"], "batch"))
    await asyncio.sleep(0)
    assert scheduler.snapshot.batch_queue == 1
    assert scheduler.snapshot.process_rss_bytes is not None
    runner = asyncio.create_task(scheduler.run())
    try:
        assert await job == [[5.0]]
        assert scheduler.snapshot.completed == 1
        assert scheduler.snapshot.encoded_inputs == 1
        assert scheduler.snapshot.batch_queue == 0
    finally:
        runner.cancel()
        with pytest.raises(asyncio.CancelledError):
            await runner
