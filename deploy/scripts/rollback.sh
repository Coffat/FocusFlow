#!/usr/bin/env bash
set -euo pipefail
script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$script_dir/common.sh"
exec 9> .deploy.lock
flock -n 9 || { echo 'Another deployment is running' >&2; exit 1; }
[[ -f .previous_tag ]] || { echo 'No previous deployment is recorded' >&2; exit 2; }
target="$(cat .previous_tag)"
select_tag "$target"
old_tag=""
if [[ -f .current_tag ]]; then old_tag="$(cat .current_tag)"; validate_tag "$old_tag"; fi
"${compose[@]}" pull backend frontend
"${compose[@]}" up -d --no-build --remove-orphans backend frontend
smoke
write_tag .current_tag "$target"
if [[ -n "$old_tag" && "$old_tag" != "$target" ]]; then write_tag .previous_tag "$old_tag"; fi
printf 'Rollback healthy: %s (schema unchanged)\n' "$target"
