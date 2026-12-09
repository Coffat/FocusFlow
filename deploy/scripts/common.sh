#!/usr/bin/env bash
set -euo pipefail
deploy_dir="${FOCUSFLOW_DEPLOY_DIR:-/opt/focusflow}"
cd "$deploy_dir"
read_public() {
  python3 -c 'import json,sys; print(json.load(open(".deployment.json"))[sys.argv[1]])' "$1"
}
FOCUSFLOW_DOMAIN="$(read_public domain)"
IMAGE_NAMESPACE="$(read_public image_namespace)"
[[ "$FOCUSFLOW_DOMAIN" =~ ^[a-zA-Z0-9][a-zA-Z0-9.-]+$ ]] || { echo 'Invalid domain' >&2; exit 2; }
[[ "$IMAGE_NAMESPACE" =~ ^ghcr.io/[a-z0-9_.-]+$ ]] || { echo 'Invalid GHCR namespace' >&2; exit 2; }
compose=(docker compose --env-file .env -f docker-compose.prod.yml)
validate_tag() {
  [[ "$1" =~ ^sha-[a-f0-9]{12}$ ]] || { echo 'Expected immutable sha-<12 hex> image tag' >&2; return 2; }
}
select_tag() {
  validate_tag "$1"
  export BACKEND_IMAGE="$IMAGE_NAMESPACE/focusflow-backend:$1"
  export FRONTEND_IMAGE="$IMAGE_NAMESPACE/focusflow-frontend:$1"
}
smoke() {
  for ((attempt=1; attempt<=30; attempt++)); do
    if curl --connect-timeout 3 --max-time 5 -fsS "https://$FOCUSFLOW_DOMAIN/api/health" >/dev/null 2>&1; then
      return 0
    fi
    sleep 5
  done
  echo 'Health check failed after 30 attempts' >&2
  return 1
}
write_tag() {
  printf '%s\n' "$2" > "$1.tmp"
  mv "$1.tmp" "$1"
}
