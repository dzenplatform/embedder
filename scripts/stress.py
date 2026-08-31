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


def percentile(values: list[float], proportion: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    return ordered[min(len(ordered) - 1, round((len(ordered) - 1) * proportion))]


def request_priority(scenario: str, connection: int, sequence: int) -> str:
    if scenario != "mixed":
        return scenario
    return "realtime" if (connection + sequence) % 2 == 0 else "batch"


async def observe_queue(websocket: aiohttp.ClientWebSocketResponse, maximum: dict[str, int]) -> None:
    async for message in websocket:
        if message.type is not aiohttp.WSMsgType.TEXT:
            return
        payload = json.loads(message.data)
        if payload.get("object") == "queue_snapshot":
            snapshot = payload["data"]
            maximum["realtime"] = max(maximum["realtime"], snapshot["realtime_queue"])
            maximum["batch"] = max(maximum["batch"], snapshot["batch_queue"])


async def run_level(args: argparse.Namespace, connections: int) -> dict[str, object]:
    parsed = urlparse(args.base_url)
    websocket_url = urlunparse(("wss" if parsed.scheme == "https" else "ws", parsed.netloc, "/dashboard/ws", "", "", ""))
    connector = aiohttp.TCPConnector(limit=connections + 1, limit_per_host=connections + 1)
    timeout = aiohttp.ClientTimeout(total=args.client_timeout_seconds)
    observations: list[tuple[str, int, float]] = []
    maximum_queue = {"realtime": 0, "batch": 0}

    async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
        websocket = await session.ws_connect(websocket_url)
        observer = asyncio.create_task(observe_queue(websocket, maximum_queue))

        async def worker(connection: int) -> None:
            for sequence in range(args.requests_per_connection):
                priority = request_priority(args.scenario, connection, sequence)
                inputs = [f"{priority} benchmark connection={connection} sequence={sequence}"]
                if priority == "batch":
                    inputs *= args.batch_inputs
                started = time.perf_counter()
                try:
                    async with session.post(
                        f"{args.base_url.rstrip('/')}/v1/embeddings",
                        headers={"X-Dzen-Embedding-Priority": priority},
                        json={"model": args.model, "input": inputs, "encoding_format": "float"},
                    ) as response:
                        await response.read()
                        observations.append((priority, response.status, time.perf_counter() - started))
                except asyncio.TimeoutError:
                    observations.append((priority, 0, time.perf_counter() - started))

        started = time.perf_counter()
        await asyncio.gather(*(worker(connection) for connection in range(connections)))
        elapsed = time.perf_counter() - started
        await websocket.close()
        await observer

    latencies = [latency for _, _, latency in observations]
    failed = any(status != 200 for _, status, _ in observations)
    return {
        "connections": connections,
        "requests": len(observations),
        "requests_by_priority": dict(Counter(priority for priority, _, _ in observations)),
        "status_codes": dict(Counter(str(status) for _, status, _ in observations)),
        "elapsed_seconds": round(elapsed, 6),
        "requests_per_second": round(len(observations) / elapsed, 3),
        "p50_seconds": round(median(latencies), 6) if latencies else 0,
        "p95_seconds": round(percentile(latencies, 0.95), 6),
        "max_seconds": round(max(latencies), 6) if latencies else 0,
        "maximum_queue": maximum_queue,
        "failed": failed,
    }


async def run(args: argparse.Namespace) -> dict[str, object]:
    levels: list[dict[str, object]] = []
    failure_point: int | None = None
    for connections in args.connections:
        result = await run_level(args, connections)
        levels.append(result)
        if result["failed"]:
            failure_point = connections
            break
    return {
        "model": args.model,
        "scenario": args.scenario,
        "requests_per_connection": args.requests_per_connection,
        "batch_inputs": args.batch_inputs,
        "connection_levels": args.connections,
        "failure_point_connections": failure_point,
        "levels": levels,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Find embedding queue capacity for one request scenario.")
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--scenario", choices=("realtime", "batch", "mixed"), required=True)
    parser.add_argument("--connections", default="1,2,4,8,16,32,64")
    parser.add_argument("--requests-per-connection", type=int, default=12)
    parser.add_argument("--batch-inputs", type=int, default=8)
    parser.add_argument("--client-timeout-seconds", type=float, default=60)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.connections = [int(value) for value in args.connections.split(",")]
    result = asyncio.run(run(args))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
