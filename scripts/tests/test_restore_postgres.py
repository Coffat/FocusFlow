"""FIXTURE subprocesses; no PostgreSQL instance is changed by these tests."""

import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "restore_postgres.sh"


class RestoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.dump = self.root / "fixture.dump"
        self.dump.write_bytes(b"FIXTURE NOT A DATABASE BACKUP")
        self.checksum = self.dump.with_suffix(".dump.sha256")
        self.checksum.write_text(hashlib.sha256(self.dump.read_bytes()).hexdigest())
        self.log = self.root / "commands.jsonl"
        stub = """#!/usr/bin/env python3
import json,os,sys
record = {'command': os.path.basename(sys.argv[0]), 'args': sys.argv[1:], 'host':os.environ.get('PGHOST'), 'port':os.environ.get('PGPORT'), 'user':os.environ.get('PGUSER'), 'password':os.environ.get('PGPASSWORD')}
with open(os.environ['RESTORE_TEST_LOG'], 'a') as f: f.write(json.dumps(record)+'\\n')
if record['command'] == 'psql': print(os.environ.get('RESTORE_TEST_EXISTS', '0'))
"""
        for name in ("psql", "pg_restore"):
            binary = self.root / name
            binary.write_text(stub)
            binary.chmod(0o755)
        self.env = {
            **os.environ,
            "PATH": str(self.root) + os.pathsep + os.environ["PATH"],
            "RESTORE_TEST_LOG": str(self.log),
            "DATABASE_URL": "postgresql+asyncpg://fixture_user:fixture%40password@db.example.invalid:5544/source_db?sslmode=require",
        }

    def run_restore(self, target="fixture_restore", *extra, **env):
        return subprocess.run(
            [
                "bash",
                str(SCRIPT),
                "--direct",
                "--file",
                str(self.dump),
                "--database",
                target,
                *extra,
            ],
            env={**self.env, **env},
            capture_output=True,
            text=True,
            check=False,
        )

    def calls(self):
        return (
            [json.loads(line) for line in self.log.read_text().splitlines()]
            if self.log.exists()
            else []
        )

    def test_direct_restore_uses_url_host_port_and_credentials(self):
        result = self.run_restore()
        self.assertEqual(result.returncode, 0, result.stderr)
        for call in self.calls():
            self.assertEqual(call["host"], "db.example.invalid")
            self.assertEqual(call["port"], "5544")
            self.assertEqual(call["user"], "fixture_user")
            self.assertEqual(call["password"], "fixture@password")
            self.assertNotIn("fixture@password", " ".join(call["args"]))
        restore = next(c for c in self.calls() if c["command"] == "pg_restore")
        self.assertEqual(
            restore["args"][restore["args"].index("-d") + 1], "fixture_restore"
        )
        self.assertNotIn("fixture@password", result.stdout + result.stderr)

    def test_checksum_failure_does_not_touch_db(self):
        self.checksum.write_text("0" * 64)
        self.assertNotEqual(self.run_restore().returncode, 0)
        self.assertEqual(self.calls(), [])

    def test_existing_db_requires_confirmation(self):
        self.assertNotEqual(self.run_restore(RESTORE_TEST_EXISTS="1").returncode, 0)
        self.assertFalse(any(c["command"] == "pg_restore" for c in self.calls()))

    def test_invalid_db_name_rejected_before_sql(self):
        self.assertNotEqual(
            self.run_restore('db"; DROP DATABASE other;--').returncode, 0
        )
        self.assertEqual(self.calls(), [])


if __name__ == "__main__":
    unittest.main()
