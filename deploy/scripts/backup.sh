#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "${FOCUSFLOW_DEPLOY_DIR:-/opt/focusflow}"
container=focusflow-postgres-prod
db="$(docker exec "$container" printenv POSTGRES_DB)"
user="$(docker exec "$container" printenv POSTGRES_USER)"
bash scripts/backup_postgres.sh --container "$container" --database "$db" --user "$user" \
  --backup-dir backups/postgres --retention-days 7
