"""FIXTURE GitHub API metadata; never use these values as rubric evidence."""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "collect.sh"


class CollectTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        gh = self.root / "gh"
        gh.write_text("""#!/usr/bin/env python3
import json, os, sys
a = sys.argv[1:]
assert '--hostname' in a and a[a.index('--hostname') + 1] == 'github.com'
if a[:2] == ['auth', 'status']: sys.exit(int(os.environ.get('FIXTURE_AUTH_FAIL', '0')))
path = a[-1]
if '/reviews?' in path:
    if os.environ.get('FIXTURE_REVIEW_FAIL'): sys.exit(1)
    value = [[{'state': 'APPROVED', 'submitted_at': 'FIXTURE', 'user': {'login': os.environ.get('FIXTURE_REVIEWER', 'reviewer'), 'type': os.environ.get('FIXTURE_REVIEWER_TYPE', 'User')}}], []]
elif '/pulls?' in path: value = [[{'number': 1, 'html_url': 'https://example.invalid/pr/1', 'state': 'closed', 'merged_at': None, 'user': {'login': 'author'}}], []]
elif '/statuses?' in path: value = [[{'state': 'success'}]]
elif '/deployments?' in path: value = [[{'id': 1, 'sha': 'FIXTURE', 'environment': 'staging', 'created_at': 'FIXTURE', 'statuses_url': 'https://example.invalid/statuses'}]]
elif '/actions/artifacts?' in path: value = [{'artifacts': []}]
else: value = [{'workflow_runs': []}]
print(json.dumps(value))
""")
        gh.chmod(0o755)
        self.output = self.root / "output"
        self.env = {
            **os.environ,
            "PATH": str(self.root) + os.pathsep + os.environ["PATH"],
        }

    def run_script(self, **env):
        return subprocess.run(
            ["bash", str(SCRIPT), "fixture/repository", str(self.output)],
            env={**self.env, **env},
            capture_output=True,
            text=True,
            check=False,
        )

    def summary(self):
        return json.loads((self.output / "summary.json").read_text())

    def test_unavailable_is_not_zero(self):
        self.assertEqual(self.run_script(FIXTURE_AUTH_FAIL="1").returncode, 2)
        result = self.summary()
        self.assertEqual(result["github_status"], "UNAVAILABLE")
        self.assertIsNone(result["staging_deployment_records"])
        self.assertIsNone(result["pr_review_percent"])

    def test_paginated_metadata_and_reviews(self):
        result = self.run_script()
        self.assertEqual(result.returncode, 0, result.stderr)
        summary = self.summary()
        self.assertEqual(summary["pr_total"], 1)
        self.assertEqual(summary["pr_review_percent"], 100)
        self.assertEqual(summary["staging_deployment_records"], 1)
        self.assertEqual(summary["successful_staging_deployments"], 1)
        self.assertIsNone(summary["coverage"])

    def test_partial_reviews_do_not_produce_a_ratio(self):
        self.assertEqual(self.run_script(FIXTURE_REVIEW_FAIL="1").returncode, 2)
        result = self.summary()
        self.assertEqual(result["reviews_status"], "UNAVAILABLE")
        self.assertIsNone(result["pr_review_percent"])

    def test_cannot_mix_runs(self):
        self.assertEqual(self.run_script().returncode, 0)
        original = (self.output / "summary.json").read_text()
        self.assertEqual(self.run_script().returncode, 2)
        self.assertEqual((self.output / "summary.json").read_text(), original)

    def test_self_review_is_not_peer_review(self):
        self.assertEqual(self.run_script(FIXTURE_REVIEWER="author").returncode, 0)
        self.assertEqual(self.summary()["pr_review_percent"], 0)

    def test_bot_review_is_not_human_review(self):
        self.assertEqual(self.run_script(FIXTURE_REVIEWER_TYPE="Bot").returncode, 0)
        self.assertEqual(self.summary()["pr_review_percent"], 0)


if __name__ == "__main__":
    unittest.main()
