#!/usr/bin/env bash
# Generate docs/database/schema.sql only after a successful real PostgreSQL dump.
# Uses running Docker Compose `postgres` service first (honoring optional compose flags),
# and falls back to local `pg_dump` when no Compose postgres container is running.
set -euo pipefail
root_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
compose=(docker compose)
has_compose_args=0
if [[ $# -gt 0 ]]; then
  compose+=("$@")
  has_compose_args=1
fi
cd "$root_dir"
dump_file="$(mktemp "$root_dir/docs/database/schema.sql.tmp.XXXXXX")"
trap 'rm -f "$dump_file"' EXIT

if [[ $has_compose_args -eq 1 ]] || (
  command -v docker >/dev/null 2>&1 \
    && "${compose[@]}" ps --status running --services 2>/dev/null | grep -qx 'postgres'
); then
  "${compose[@]}" exec -T postgres sh -c 'exec pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --schema-only --no-owner --no-privileges' > "$dump_file"
elif command -v pg_dump >/dev/null 2>&1; then
  pg_dump --schema-only --no-owner --no-privileges \
    -h "${POSTGRES_HOST:-localhost}" \
    -p "${POSTGRES_PORT:-5432}" \
    -U "${POSTGRES_USER:-focusflow_user}" \
    -d "${POSTGRES_DB:-focusflow_db}" > "$dump_file"
else
  echo 'Error: Neither a running Docker Compose postgres service nor local pg_dump was found.' >&2
  exit 1
fi

[[ -s "$dump_file" ]] || { echo 'Empty schema dump; existing artifact preserved' >&2; exit 1; }
mv "$dump_file" "$root_dir/docs/database/schema.sql"
echo 'Generated docs/database/schema.sql from PostgreSQL'
