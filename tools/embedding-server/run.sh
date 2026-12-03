#!/bin/sh
# Start the local EmbeddingGemma API on 127.0.0.1:${EMBEDDING_SERVER_PORT:-8090}.
# Docker Desktop containers reach it at http://host.docker.internal:${EMBEDDING_SERVER_PORT:-8090}.
set -e
cd "$(dirname "$0")"
exec uv run --python 3.12 uvicorn server:app \
  --host "${EMBEDDING_SERVER_HOST:-127.0.0.1}" \
  --port "${EMBEDDING_SERVER_PORT:-8090}" \
  --workers 1
