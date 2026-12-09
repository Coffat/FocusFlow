#!/usr/bin/env bash
# Generate the schema artifact only after a successful real PostgreSQL dump.
set -euo pipefail
root_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
compose=(docker compose)
if [[ $# -gt 0 ]]; then compose+=("$@"); fi
cd "$root_dir"
dump_file="$(mktemp "$root_dir/docs/database/schema.sql.tmp.XXXXXX")"
trap 'rm -f "$dump_file"' EXIT
"${compose[@]}" exec -T postgres sh -c 'exec pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --schema-only --no-owner --no-privileges' > "$dump_file"
[[ -s "$dump_file" ]] || { echo 'Empty schema dump; existing artifact preserved' >&2; exit 1; }
mv "$dump_file" "$root_dir/docs/database/schema.sql"
echo 'Generated docs/database/schema.sql from PostgreSQL'
