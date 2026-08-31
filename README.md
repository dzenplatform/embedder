# Dzen Embedder

Standalone single-process embedding service for Dzen Chat. It loads one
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

## Configuration

Copy `config.example.env` to `config.env` and set the model, model directory,
listener, GPU device and queue limits. The GPU is selected with
`CUDA_VISIBLE_DEVICES`; run exactly one service process per GPU.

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
docker run --rm --gpus all \
  --env-file config.env \
  -e DZEN_EMBEDDER_HOST=0.0.0.0 \
  -v /var/lib/dzen-embedder/models:/models \
  -p 127.0.0.1:8091:8091 \
  dzen-embedder
```

Download the model into the persistent host directory before starting the
container. The authenticated Nginx reverse-proxy example is in
`deploy/nginx/embedder.conf.example`.

## Tests

```sh
make test
```
