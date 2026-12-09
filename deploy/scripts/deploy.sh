#!/usr/bin/env bash
set -euo pipefail
script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$script_dir/common.sh"
new_tag="${1:?Usage: deploy.sh sha-<12 hex>}"
select_tag "$new_tag"
# VM-local lock also protects against a manual deploy overlapping GitHub Actions.
exec 9> .deploy.lock
flock -n 9 || { echo 'Another deployment is running' >&2; exit 1; }
previous_tag=""
if [[ -f .current_tag ]]; then
  previous_tag="$(cat .current_tag)"
  validate_tag "$previous_tag"
fi
if [[ "$previous_tag" != "$new_tag" && -n "$previous_tag" ]]; then
  write_tag .previous_tag "$previous_tag"
fi
# No source tree or runtime build is needed on the VM.
"${compose[@]}" --profile migrate pull backend frontend migrate postgres redis
"${compose[@]}" up -d --no-build --wait --wait-timeout 120 postgres redis
# Migration failure stops deployment; schema is never automatically downgraded.
"${compose[@]}" --profile migrate run --rm --no-deps migrate
if "${compose[@]}" up -d --no-build --remove-orphans backend frontend && smoke; then
  write_tag .current_tag "$new_tag"
  printf 'Deployment healthy: %s\n' "$new_tag"
else
  echo 'Release unhealthy; restoring previous image tag if available' >&2
  if [[ -n "$previous_tag" ]]; then
    select_tag "$previous_tag"
    "${compose[@]}" up -d --no-build --remove-orphans backend frontend
    smoke || { echo 'Rollback is also unhealthy; manual intervention required' >&2; exit 1; }
    write_tag .current_tag "$previous_tag"
  else
    echo 'First deploy has no previous image; inspect logs. No data removed.' >&2
  fi
  exit 1
fi
