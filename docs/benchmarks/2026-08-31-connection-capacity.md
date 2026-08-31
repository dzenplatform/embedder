# Connection-capacity benchmark

Model: `deepvk/USER-bge-m3`

Date: 2026-08-31
Load shape: seven connection levels (1, 2, 4, 8, 16, 32, 64), four sequential requests per connection. Batch requests contained eight inputs. A failed level is the first level with any non-200 response, including a client timeout.

![Connection-capacity chart](connection-capacity.svg)

## Results at the highest completed level

| Machine | Scenario | Highest completed level | Failure point | Throughput at that level | p95 latency | Queue peak |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Apple M2 Max (MPS) | Realtime | 64 | None through 64 | 453.333 req/s | 179 ms | realtime: 62 |
| Apple M2 Max (MPS) | Batch | 64 | None through 64 | 33.825 req/s | 1.933 s | batch: 63 |
| Apple M2 Max (MPS) | Mixed | 64 | None through 64 | 41.775 req/s | 3.375 s | batch: 63, realtime: 31 |
| dzen.dev (NVIDIA GTX 1080) | Realtime | 64 | None through 64 | 333.468 req/s | 209 ms | realtime: 63 |
| dzen.dev (NVIDIA GTX 1080) | Batch | 64 | None through 64 | 31.039 req/s | 2.081 s | batch: 63 |
| dzen.dev (NVIDIA GTX 1080) | Mixed | 64 | None through 64 | 43.303 req/s | 3.144 s | batch: 63, realtime: 31 |
| bear.infraforecast.com (CPU) | Realtime | 64 | None through 64 | 53.217 req/s | 1.437 s | realtime: 54 |
| bear.infraforecast.com (CPU) | Batch | 64 | None through 64 | 3.833 req/s | 17.116 s | batch: 63 |
| bear.infraforecast.com (CPU) | Mixed | 32 | 64 connections: 2 × HTTP 504 | 4.442 req/s | 15.454 s | batch: 31, realtime: 15 |

The raw results are retained in `reports/capacity/`. `bear.infraforecast.com` is the only measured failure point: its mixed workload produced two request timeouts at 64 connections. All priority queues grew as expected, while the scheduler kept realtime work ahead of batch work in the mixed scenario.
