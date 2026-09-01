# Dzen Embedder

Standalone single-process embedding service for [Dzen Chat](https://dzen.dev/chat/). It loads one
SentenceTransformer model and exposes an OpenAI-compatible
`POST /v1/embeddings` endpoint. Realtime requests have strict priority over
batch requests.

Learn more: [Local Dzen Embedding for RAG](https://dzen.dev/blog/local-dzen-embedding-for-rag/).

## Deploy with an agent

Copy this prompt and give it to your coding agent:

```text
Read and follow the deployment instructions at:
https://raw.githubusercontent.com/dzenplatform/embedder/master/llm-setup.txt
```

## Local setup

```sh
make setup
make run
```

`make setup` installs dependencies and downloads the model to
`models/user-bge-m3`. That directory is ignored by Git, so it can be removed
together with the local checkout.

## Runtime device

The service accepts three explicit devices: `cpu`, `mps` (Apple Silicon Metal
Performance Shaders), and `cuda` (NVIDIA GPU). `mps` is the intended correction
for “mpl”; there is no PyTorch device named `mpl`.

Set the device in `local.yaml` before setup:

```yaml
device: cpu
```

`local.yaml` is optional and is merged over the tracked
`embedder/config.yaml`. For a one-off override, use the setting field name as
an environment variable:

```sh
DEVICE=mps make setup
DEVICE=mps make run
```

The service fails during model loading if the selected backend is unavailable.

`make setup` reads `device` from the merged YAML configuration. On Linux it installs the
CPU-only PyTorch wheel for `cpu`, and the CUDA wheel selected by
`pytorch_cuda_index` for `cuda` (default: `cu126`). On macOS, `mps` uses the
regular PyTorch wheel and verifies that MPS is available. Set the intended
device in `local.yaml` before the first `make setup` or after changing hardware.

`make run` only starts a prepared service. If the environment or model is
missing, it stops with the corresponding `make setup` instruction.

For Docker, use `DEVICE=cpu` without `--gpus all`, or `DEVICE=cuda` together
with `--gpus all`. MPS requires a native macOS Python process, so use
`DEVICE=mps make run`; Docker Desktop
does not expose the Metal backend to this Linux container.

## Configuration

`embedder/config.yaml` contains the defaults. Put local or deployment-specific
overrides in `local.yaml`; environment variables whose names match a settings
field case-insensitively override both YAML files. For example, `PORT=18091`
and `DASHBOARD_ENABLED=true` override those settings. `CUDA_VISIBLE_DEVICES`
selects the NVIDIA GPU only for the `cuda` device; run exactly one service
process per GPU.

Set `dashboard_enabled: true` in `local.yaml` only when the internal queue page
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
  -e DEVICE=cpu \
  -e HOST=0.0.0.0 \
  -e MODEL_DIR=/models/user-bge-m3 \
  -v /var/lib/dzen-embedder/models:/models \
  -p 127.0.0.1:8091:8091 \
  dzen-embedder

# NVIDIA CUDA GPU
docker run --rm --gpus all \
  -e DEVICE=cuda \
  -e HOST=0.0.0.0 \
  -e MODEL_DIR=/models/user-bge-m3 \
  -v /var/lib/dzen-embedder/models:/models \
  -p 127.0.0.1:8091:8091 \
  dzen-embedder
```

Download the model into the persistent host directory before starting the
container. The authenticated Nginx reverse-proxy example is in
`deploy/nginx/embedder.conf.example`.

## Systemd

The static Linux units are `deploy/systemd/embedder-cpu.service` and
`deploy/systemd/embedder-gpu.service`. Install or switch the active mode:

```sh
# local.yaml is in the repository root on the server
make setup
deploy/systemd/install.sh cpu
# Later, set `device: cuda` in local.yaml, then:
make setup
deploy/systemd/install.sh gpu
```

Each unit pins `DEVICE` independently from YAML. The units assume the checkout
is `/var/www/dzen-embedder` and run as `deploy`. MPS is macOS-only and therefore
has no systemd unit; use `DEVICE=mps make run`.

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

[BSD 3-Clause](LICENSE) © 2026 Milkhail Kashkin <https://dzen.dev/>.
