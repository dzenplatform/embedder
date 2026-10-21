# syntax=docker/dockerfile:1
ARG VARIANT=cpu
FROM python:3.12-slim-bookworm AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DEFAULT_TIMEOUT=120
RUN pip install --upgrade "pip>=26.2.2"
WORKDIR /app
COPY deploy/docker/constraints.txt deploy/docker/requirements.txt /build/

FROM base AS cpu
RUN pip install --index-url https://download.pytorch.org/whl/cpu 'torch==2.14.1+cpu'
ENV DEVICE=cpu

FROM base AS cu126
RUN pip install --index-url https://download.pytorch.org/whl/cu126 'torch==2.14.1+cu126'
ENV DEVICE=cuda

FROM ${VARIANT} AS runtime
COPY --from=ghcr.io/astral-sh/uv:0.13.4 /uv /usr/local/bin/uv
RUN --mount=type=cache,target=/root/.cache/uv uv pip install --system -c /build/constraints.txt -r /build/requirements.txt
COPY pyproject.toml ./
COPY embedder ./embedder
COPY LICENSE ./LICENSE
RUN pip install --no-deps --no-build-isolation . \
    && pip check \
    && python -c "import os, torch; from sentence_transformers import SentenceTransformer; from embedder.app import main; from embedder.config import Settings; Settings.load(); assert torch.version.cuda == ('12.6' if os.environ['DEVICE'] == 'cuda' else None)" \
    && useradd --uid 10001 --create-home embedder \
    && mkdir -p /models /home/embedder/.cache \
    && chown -R embedder:embedder /models /home/embedder
LABEL org.opencontainers.image.title="Dzen Embedder" \
    org.opencontainers.image.source="https://github.com/dzenplatform/embedder" \
    org.opencontainers.image.licenses="BSD-3-Clause"
ENV MODEL_DIR=/models/embedder \
    HOST=0.0.0.0 \
    PORT=8091
USER embedder
VOLUME ["/models"]
EXPOSE 8091
HEALTHCHECK --interval=30s --timeout=5s --start-period=120s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ.get('PORT', '8091') + '/ready', timeout=4)"
CMD ["dzen-embedder-serve"]
