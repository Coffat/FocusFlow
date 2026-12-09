#!/usr/bin/env bash
# Read-only collection. Missing API access is UNAVAILABLE, never a zero metric.
set -euo pipefail
root_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
repo="${1:-Coffat/FocusFlow}"
output_dir="${2:-$root_dir/artifacts/evidence/$(date -u +%Y%m%dT%H%M%SZ)}"
[[ "$repo" =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ ]] || { echo 'Expected owner/repo' >&2; exit 2; }
command -v jq >/dev/null
if [[ -d "$output_dir" && -n "$(ls -A "$output_dir")" ]]; then
  echo 'Output directory must be empty; refusing to mix evidence from different runs.' >&2
  exit 2
fi
mkdir -p "$output_dir"
scratch_dir="$(mktemp -d)"
trap 'rm -rf "$scratch_dir"' EXIT

git -C "$root_dir" log --format=%ad --date=format:%G-W%V | sort -u > "$output_dir/commit-weeks.txt"
git -C "$root_dir" rev-parse HEAD > "$output_dir/head.txt"
api_status=UNAVAILABLE
reviews_status=UNAVAILABLE
artifact_status=UNAVAILABLE
deployment_status=UNAVAILABLE
if command -v gh >/dev/null && gh auth status --hostname github.com >/dev/null 2>&1; then
  if gh api --hostname github.com --paginate --slurp "repos/$repo/actions/runs?per_page=100&branch=main" > "$scratch_dir/runs.json" 2>/dev/null &&
     gh api --hostname github.com --paginate --slurp "repos/$repo/deployments?per_page=100&environment=staging" > "$scratch_dir/deployments.json" 2>/dev/null &&
     gh api --hostname github.com --paginate --slurp "repos/$repo/pulls?state=all&per_page=100" > "$scratch_dir/prs.json" 2>/dev/null; then
    jq '[.[].workflow_runs[] | {id, name, head_sha, conclusion, status, html_url, created_at, updated_at}]' "$scratch_dir/runs.json" > "$output_dir/main-runs.json"
    jq '[.[][] | {id, sha, environment, created_at, statuses_url}]' "$scratch_dir/deployments.json" > "$output_dir/staging-deployments.json"
    jq '[.[][] | {number, html_url, state, merged_at, author: .user.login}]' "$scratch_dir/prs.json" > "$output_dir/prs.json"
    api_status=AVAILABLE
    reviews_status=AVAILABLE
    : > "$scratch_dir/reviews.jsonl"
    while IFS= read -r pr_number; do
      author="$(jq -r --argjson number "$pr_number" '.[] | select(.number == $number) | .author' "$output_dir/prs.json")"
      if gh api --hostname github.com --paginate --slurp "repos/$repo/pulls/$pr_number/reviews?per_page=100" > "$scratch_dir/current-reviews.json" 2>/dev/null; then
        jq --argjson number "$pr_number" --arg author "$author" \
          '{number:$number, reviewed: any(.[][]; .submitted_at != null and .user.login != $author and .user.type != "Bot" and (.state == "APPROVED" or .state == "CHANGES_REQUESTED" or .state == "COMMENTED"))}' \
          "$scratch_dir/current-reviews.json" >> "$scratch_dir/reviews.jsonl"
      else
        reviews_status=UNAVAILABLE
      fi
    done < <(jq -r '.[].number' "$output_dir/prs.json")
    if [[ "$reviews_status" == AVAILABLE ]]; then
      jq -s '.' "$scratch_dir/reviews.jsonl" > "$output_dir/pr-reviews.json"
    fi
    deployment_status=AVAILABLE
    : > "$scratch_dir/deployment-statuses.jsonl"
    while IFS= read -r deployment_id; do
      if gh api --hostname github.com --paginate --slurp "repos/$repo/deployments/$deployment_id/statuses?per_page=100" > "$scratch_dir/current-statuses.json" 2>/dev/null; then
        jq --argjson id "$deployment_id" '{id:$id, had_success: any(.[][]; .state == "success")}' \
          "$scratch_dir/current-statuses.json" >> "$scratch_dir/deployment-statuses.jsonl"
      else
        deployment_status=UNAVAILABLE
      fi
    done < <(jq -r '.[].id' "$output_dir/staging-deployments.json")
    if [[ "$deployment_status" == AVAILABLE ]]; then
      jq -s '.' "$scratch_dir/deployment-statuses.jsonl" > "$output_dir/deployment-statuses.json"
    fi
  fi
  if gh api --hostname github.com --paginate --slurp "repos/$repo/actions/artifacts?per_page=100" > "$scratch_dir/artifacts.json" 2>/dev/null; then
    jq '[.[].artifacts[] | {id, name, expired, created_at, archive_download_url, workflow_run}]' "$scratch_dir/artifacts.json" > "$output_dir/ci-artifacts.json"
    artifact_status=AVAILABLE
  fi
fi

# No fabricated pass/coverage/deployment counts when sources cannot be read.
python3 - "$output_dir" "$repo" "$api_status" "$reviews_status" "$artifact_status" "$deployment_status" <<'PY'
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

out = Path(sys.argv[1])
api, reviews, artifacts, deployments = sys.argv[3:]
summary = {
    "collected_at_utc": datetime.now(timezone.utc).isoformat(),
    "repository": sys.argv[2],
    "head": (out / "head.txt").read_text().strip(),
    "github_status": api,
    "reviews_status": reviews,
    "artifacts_status": artifacts,
    "weeks_with_commits": len((out / "commit-weeks.txt").read_text().splitlines()),
    "week_ratio": None,
    "week_ratio_note": "Requires the agreed project start/end; a count alone is not a ratio.",
    "staging_deployment_records": None,
    "successful_staging_deployments": None,
    "deployment_status": deployments,
    "deployment_note": "Successful count requires at least one success status on a deployment record.",
    "pr_total": None,
    "pr_reviewed": None,
    "pr_review_percent": None,
    "pr_review_definition": "At least one submitted non-bot review by someone other than the PR author; team membership is not verified.",
    "coverage": None,
    "coverage_note": "Download non-expired CI artifacts; local reports are not proof of CI success.",
}
if api == "AVAILABLE":
    summary["staging_deployment_records"] = len(json.loads((out / "staging-deployments.json").read_text()))
if deployments == "AVAILABLE":
    rows = json.loads((out / "deployment-statuses.json").read_text())
    summary["successful_staging_deployments"] = sum(row["had_success"] for row in rows)
if reviews == "AVAILABLE":
    rows = json.loads((out / "pr-reviews.json").read_text())
    count = sum(row["reviewed"] for row in rows)
    summary.update(pr_total=len(rows), pr_reviewed=count, pr_review_percent=100 * count / len(rows) if rows else None)
(out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
PY
printf 'Evidence metadata written to %s\n' "$output_dir"
if [[ "$api_status" != AVAILABLE || "$reviews_status" != AVAILABLE || "$artifact_status" != AVAILABLE || "$deployment_status" != AVAILABLE ]]; then
  echo 'GitHub evidence is incomplete; inspect summary.json. No unavailable value was converted to zero.' >&2
  exit 2
fi
