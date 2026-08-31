# Dzen Embedder

Standalone single-process embedding service for [Dzen Chat](https://dzen.dev/chat/). It loads one
SentenceTransformer model and exposes an OpenAI-compatible
`POST /v1/embeddings` endpoint. Realtime requests have strict priority over
batch requests.

## Deploy with an agent

Copy the URL of [llm-setup.txt](https://github.com/dzenplatform/embedder/blob/master/llm-setup.txt)
and give it to your coding agent to diagnose the host and deploy the project.

## Local setup

```sh
make setup
make run
```

On its first run, `make run` creates `.env` from the example and downloads
the model to `models/user-bge-m3`. That directory is ignored by Git, so it can
be removed together with the local checkout. To use a different location,
change `EMBEDDER_MODEL_DIR` in `.env`.

## Runtime device

The service accepts three explicit devices: `cpu`, `mps` (Apple Silicon Metal
Performance Shaders), and `cuda` (NVIDIA GPU). `mps` is the intended correction
for “mpl”; there is no PyTorch device named `mpl`.

For local development, select one without editing `.env`:

```sh
make run-cpu
make run-mps
make run-gpu
```

The generic form is `make run DEVICE=cpu|mps|cuda`. The requested value is
passed as `EMBEDDER_DEVICE` and the service fails during model loading if
the selected backend is unavailable.

For Docker, use `EMBEDDER_DEVICE=cpu` without `--gpus all`, or
`EMBEDDER_DEVICE=cuda` together with `--gpus all`. MPS requires a native
macOS Python process, so use `make run-mps`; Docker Desktop does not expose the
Metal backend to this Linux container.

## Configuration

Copy `.env.example` to `.env` and set the model, model directory,
listener, device and queue limits. `CUDA_VISIBLE_DEVICES` selects the NVIDIA
GPU only for the `cuda` device; run exactly one service process per GPU.

Set `EMBEDDER_DASHBOARD_ENABLED=true` only when the internal queue page
must be available. Otherwise `/dashboard` shows an unavailable page with a link
to Dzen Chat; its JSON data endpoint is not registered. Prometheus metrics are
always exposed at `/metrics` for scraping by the monitoring system.

## API

```sh
curl http://127.0.0.1:8091/v1/embeddings \
  -H 'content-type: application/json' \
  -d '{"model":"deepvk/USER-bge-m3","input":["hello"],"encoding_format":"float"}'
```

Use `X-Dzen-Embedding-Priority: batch` only for deferred document work.
Requests without it are realtime.

## Docker

```sh
docker build -t dzen-embedder .
# CPU
docker run --rm \
  --env-file .env \
  -e EMBEDDER_DEVICE=cpu \
  -e EMBEDDER_HOST=0.0.0.0 \
  -e EMBEDDER_MODEL_DIR=/models/user-bge-m3 \
  -v /var/lib/dzen-embedder/models:/models \
  -p 127.0.0.1:8091:8091 \
  dzen-embedder

# NVIDIA CUDA GPU
docker run --rm --gpus all \
  --env-file .env \
  -e EMBEDDER_DEVICE=cuda \
  -e EMBEDDER_HOST=0.0.0.0 \
  -e EMBEDDER_MODEL_DIR=/models/user-bge-m3 \
  -v /var/lib/dzen-embedder/models:/models \
  -p 127.0.0.1:8091:8091 \
  dzen-embedder
```

Download the model into the persistent host directory before starting the
container. The authenticated Nginx reverse-proxy example is in
`deploy/nginx/embedder.conf.example`.

## Systemd

The static Linux units are `deploy/systemd/dzen-embedder-cpu.service` and
`deploy/systemd/dzen-embedder-gpu.service`. Install or switch the active mode:

```sh
sudo install -D -m 600 .env /etc/dzen-embedder/embedder.env
deploy/systemd/install.sh cpu
# Later, switch to NVIDIA CUDA:
deploy/systemd/install.sh gpu
```

Each unit pins `EMBEDDER_DEVICE` independently from `.env`. The
units assume the checkout is `/var/www/dzen-embedder` and run as `deploy`.
MPS is macOS-only and therefore has no systemd unit; use `make run-mps`.

## Tests

```sh
make test
```

## Connection capacity

The service was measured with concurrent HTTP connections in realtime, batch,
and mixed-priority scenarios. The chart compares Apple M2 Max (MPS),
`dzen.dev` (NVIDIA GTX 1080), and `bear.infraforecast.com` (CPU) using the
same model and load shape. The red cross identifies the measured failure point,
not an unavailable environment.

![Connection-capacity benchmark](docs/benchmarks/connection-capacity.svg)

The complete method, results, and raw JSON are in
[the connection-capacity report](docs/benchmarks/2026-08-31-connection-capacity.md).

## License

[0BSD](LICENSE) © 2026 Milkhail Kashkin <https://dzen.dev/>.
