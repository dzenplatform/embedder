FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app
COPY pyproject.toml ./
COPY embedder ./embedder
RUN pip install .

ENV MODEL_DIR=/models/embedder \
    HOST=0.0.0.0 \
    PORT=8091
VOLUME ["/models"]
EXPOSE 8091

CMD ["dzen-embedder-serve"]
