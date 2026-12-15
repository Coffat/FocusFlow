#!/usr/bin/env bash
# QA only: dedicated DB/Redis and synthetic credentials; pytest disables default dotenv.
set -euo pipefail
root_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$root_dir"
mkdir -p artifacts/quality/test-audit

ensure_container() {
  local container_name="$1"
  shift
  if docker container inspect "$container_name" >/dev/null 2>&1; then
    docker start "$container_name" >/dev/null
  else
    docker run -d --name "$container_name" "$@" >/dev/null
  fi
}
ensure_container focusflow-qa-postgres -e POSTGRES_USER=focusflow_user -e POSTGRES_PASSWORD=qa-only-password -e POSTGRES_DB=focusflow_test -p 127.0.0.1:55432:5432 pgvector/pgvector:pg16
ensure_container focusflow-qa-redis -p 127.0.0.1:56379:6379 redis:7-alpine
ensure_container focusflow-qa-mailpit -p 127.0.0.1:58025:8025 -p 127.0.0.1:51025:1025 axllent/mailpit:latest
for attempt in {1..30}; do
  if docker exec focusflow-qa-postgres pg_isready -U focusflow_user >/dev/null; then break; fi
  sleep 1
done
db_exists="$(docker exec focusflow-qa-postgres psql -U focusflow_user -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname = 'focusflow_integration_test'")"
if [[ "$db_exists" != "1" ]]; then
  docker exec focusflow-qa-postgres createdb -U focusflow_user focusflow_integration_test
fi

export ENVIRONMENT=test RUN_LIVE_AI_EVALS=0
export DATABASE_URL=postgresql+asyncpg://focusflow_user:qa-only-password@127.0.0.1:55432/focusflow_integration_test
export DATABASE_URL_SYNC=postgresql://focusflow_user:qa-only-password@127.0.0.1:55432/focusflow_integration_test
export REDIS_HOST=127.0.0.1 REDIS_URL=redis://127.0.0.1:56379/1
export EMAIL_HOST=127.0.0.1 EMAIL_PORT=51025
export CALENDAR_ENCRYPTION_KEY=AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=

(
  cd backend
  .venv/bin/alembic upgrade head
)
# Report both exit codes: a known regression must not prevent collecting other evidence.
static_status=0
unit_status=0
integration_status=0
bash scripts/quality-gates.sh backend-static > artifacts/quality/test-audit/backend-static-final.log 2>&1 || static_status=$?
bash scripts/quality-gates.sh backend-tests > artifacts/quality/test-audit/backend-final-verified.log 2>&1 || unit_status=$?
(
  cd backend
  .venv/bin/python -m pytest tests/integration -q --junitxml=../artifacts/quality/test-audit/integration-verified.xml
) > artifacts/quality/test-audit/integration-verified.log 2>&1 || integration_status=$?
printf 'Backend static=%s unit/eval=%s integration=%s\n' "$static_status" "$unit_status" "$integration_status"
if (( static_status || unit_status || integration_status )); then exit 1; fi
