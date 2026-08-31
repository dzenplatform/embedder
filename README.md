# Dzen Embedder

Standalone single-process embedding service for [Dzen Chat](https://dzen.dev/chat/). It loads one
SentenceTransformer model and exposes an OpenAI-compatible
`POST /v1/embeddings` endpoint. Realtime requests have strict priority over
batch requests.

## Local setup

```sh
cp config.example.env config.env
make setup
set -a; . ./config.env; set +a
venv/bin/dzen-embedder-fetch-model \
  --model-id "$DZEN_EMBEDDER_MODEL_ID" \
  --model-dir "$DZEN_EMBEDDER_MODEL_DIR"
make run
```

`DZEN_EMBEDDER_MODEL_DIR` is the persistent directory where the model works.
It must be writable during model download and readable by the runtime. The
service will not download a model during startup and fails if `modules.json`
is absent.

## Runtime device

The service accepts three explicit devices: `cpu`, `mps` (Apple Silicon Metal
Performance Shaders), and `cuda` (NVIDIA GPU). `mps` is the intended correction
for “mpl”; there is no PyTorch device named `mpl`.

For local development, select one without editing `config.env`:

```sh
make run-cpu
make run-mps
make run-gpu
```

The generic form is `make run DEVICE=cpu|mps|cuda`. The requested value is
passed as `DZEN_EMBEDDER_DEVICE` and the service fails during model loading if
the selected backend is unavailable.

For Docker, use `DZEN_EMBEDDER_DEVICE=cpu` without `--gpus all`, or
`DZEN_EMBEDDER_DEVICE=cuda` together with `--gpus all`. MPS requires a native
macOS Python process, so use `make run-mps`; Docker Desktop does not expose the
Metal backend to this Linux container.

## Configuration

Copy `config.example.env` to `config.env` and set the model, model directory,
listener, device and queue limits. `CUDA_VISIBLE_DEVICES` selects the NVIDIA
GPU only for the `cuda` device; run exactly one service process per GPU.

Set `DZEN_EMBEDDER_DASHBOARD_ENABLED=true` only when the internal queue page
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
  --env-file config.env \
  -e DZEN_EMBEDDER_DEVICE=cpu \
  -e DZEN_EMBEDDER_HOST=0.0.0.0 \
  -v /var/lib/dzen-embedder/models:/models \
  -p 127.0.0.1:8091:8091 \
  dzen-embedder

# NVIDIA CUDA GPU
docker run --rm --gpus all \
  --env-file config.env \
  -e DZEN_EMBEDDER_DEVICE=cuda \
  -e DZEN_EMBEDDER_HOST=0.0.0.0 \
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
sudo install -D -m 600 config.env /etc/dzen-embedder/embedder.env
deploy/systemd/install.sh cpu
# Later, switch to NVIDIA CUDA:
deploy/systemd/install.sh gpu
```

Each unit pins `DZEN_EMBEDDER_DEVICE` independently from `config.env`. The
units assume the checkout is `/var/www/dzen-embedder` and run as `deploy`.
MPS is macOS-only and therefore has no systemd unit; use `make run-mps`.

## Tests

```sh
make test
```

## License

[0BSD](LICENSE) © 2026 Milkhail Kashkin <https://dzen.dev/>.
