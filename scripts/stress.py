#!/usr/bin/env python3
from __future__ import annotations

import argparse
import asyncio
from collections import Counter
import json
from pathlib import Path
from statistics import median
import time
from urllib.parse import urlparse, urlunparse

import aiohttp


def percentile(values: list[float], percentile_value: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, round((len(ordered) - 1) * percentile_value))
    return ordered[index]


async def observe_queue(websocket: aiohttp.ClientWebSocketResponse, maxima: dict[str, int]) -> None:
    async for message in websocket:
        if message.type is not aiohttp.WSMsgType.TEXT:
            return
        payload = json.loads(message.data)
        if payload.get("object") != "queue_snapshot":
            continue
        data = payload["data"]
        maxima["realtime"] = max(maxima["realtime"], data["realtime_queue"])
        maxima["batch"] = max(maxima["batch"], data["batch_queue"])


async def run(args: argparse.Namespace) -> dict[str, object]:
    base_url = args.base_url.rstrip("/")
    parsed = urlparse(base_url)
    ws_scheme = "wss" if parsed.scheme == "https" else "ws"
    websocket_url = urlunparse((ws_scheme, parsed.netloc, "/dashboard/ws", "", "", ""))
    semaphore = asyncio.Semaphore(args.concurrency)
    results: list[tuple[str, int, float]] = []
    maximum_queue = {"realtime": 0, "batch": 0}
    timeout = aiohttp.ClientTimeout(total=args.client_timeout_seconds)

    async with aiohttp.ClientSession(timeout=timeout) as session:
        websocket = await session.ws_connect(websocket_url)
        observer = asyncio.create_task(observe_queue(websocket, maximum_queue))

        async def request(priority: str, inputs: list[str]) -> None:
            async with semaphore:
                started = time.perf_counter()
                async with session.post(
                    f"{base_url}/v1/embeddings",
                    headers={"X-Dzen-Embedding-Priority": priority},
                    json={"model": args.model, "input": inputs, "encoding_format": "float"},
                ) as response:
                    await response.read()
                    results.append((priority, response.status, time.perf_counter() - started))

        tasks = [
            request("batch", [f"batch document {index}: Dzen embedding benchmark"] * args.batch_inputs)
            for index in range(args.batch_requests)
        ]
        tasks.extend(
            request("realtime", [f"realtime request {index}: Dzen embedding benchmark"])
            for index in range(args.realtime_requests)
        )
        started = time.perf_counter()
        await asyncio.gather(*tasks)
        elapsed = time.perf_counter() - started
        await websocket.close()
        await observer

    grouped: dict[str, dict[str, object]] = {}
    for priority in ("realtime", "batch"):
        priority_results = [(status, latency) for item_priority, status, latency in results if item_priority == priority]
        latencies = [latency for status, latency in priority_results]
        grouped[priority] = {
            "requests": len(priority_results),
            "status_codes": dict(Counter(str(status) for status, _ in priority_results)),
            "p50_seconds": round(median(latencies), 6) if latencies else 0,
            "p95_seconds": round(percentile(latencies, 0.95), 6),
            "max_seconds": round(max(latencies), 6) if latencies else 0,
            "requests_per_second": round(len(priority_results) / elapsed, 3) if elapsed else 0,
        }
    return {
        "model": args.model,
        "base_url": base_url,
        "elapsed_seconds": round(elapsed, 6),
        "concurrency": args.concurrency,
        "batch_inputs": args.batch_inputs,
        "maximum_queue": maximum_queue,
        "priorities": grouped,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Stress test realtime and batch embedding queues.")
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--realtime-requests", type=int, default=200)
    parser.add_argument("--batch-requests", type=int, default=100)
    parser.add_argument("--batch-inputs", type=int, default=8)
    parser.add_argument("--concurrency", type=int, default=64)
    parser.add_argument("--client-timeout-seconds", type=float, default=120)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = asyncio.run(run(args))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
