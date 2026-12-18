"""FIXTURE deployment commands and secrets; never contact a VM or Docker daemon."""

import importlib.util
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("renderer", SCRIPTS / "render_env.py")
assert spec and spec.loader
renderer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(renderer)


def fixture_settings():
    values = {key: "FIXTURE_ONLY" for key in renderer.REQUIRED}
    values.update(
        FOCUSFLOW_DOMAIN="staging.example.invalid",
        IMAGE_NAMESPACE="ghcr.io/fixture",
        LLM_BASE_URL="https://gateway.example.invalid/v1beta",
    )
    return values


class RendererTests(unittest.TestCase):
    def test_safe_encoding_and_locked_models(self):
        values = fixture_settings()
        values["LLM_API_KEY"] = 'FIXTURE$token"with\\slashes'
        text, public = renderer.render(values)
        self.assertIn('LLM_API_KEY="FIXTURE$$token\\"with\\\\slashes"', text)
        self.assertIn('LLM_MODEL="gemini-4-hydrogen-medium"', text)
        self.assertNotIn("LLM_API_KEY", public)

    def test_bootstrap_without_llm_key_keeps_admin_database_resolution(self):
        text, _ = renderer.render(fixture_settings())
        self.assertIn('LLM_API_KEY=""', text)
        self.assertIn('AI_CONFIG_SOURCE="auto"', text)
        self.assertIn('LLM_MODEL="gemini-4-hydrogen-medium"', text)

    def test_optional_gemini_api_key_rendered_when_present_and_omitted_when_empty(self):
        text_omitted, public_omitted = renderer.render(fixture_settings())
        self.assertNotIn("GEMINI_API_KEY=", text_omitted)
        self.assertNotIn("GEMINI_API_KEY", public_omitted)

        text_empty, _ = renderer.render({**fixture_settings(), "GEMINI_API_KEY": ""})
        self.assertNotIn("GEMINI_API_KEY=", text_empty)

        text_present, public_present = renderer.render(
            {**fixture_settings(), "GEMINI_API_KEY": 'FIXTURE$gemini"key'}
        )
        self.assertIn('GEMINI_API_KEY="FIXTURE$$gemini\\"key"\n', text_present)
        self.assertNotIn("GEMINI_API_KEY", public_present)

    def test_optional_tier2_search_providers_rendering_and_searxng_validation(self):
        text_omitted, public_omitted = renderer.render(fixture_settings())
        for key in ("TAVILY_API_KEY", "EXA_API_KEY", "SEARXNG_BASE_URL"):
            self.assertNotIn(f"{key}=", text_omitted)
            self.assertNotIn(key, public_omitted)

        text_present, public_present = renderer.render(
            {
                **fixture_settings(),
                "TAVILY_API_KEY": 'tvly$secret"key',
                "EXA_API_KEY": "exa-secret-key",
                "SEARXNG_BASE_URL": "https://search.example.invalid",
            }
        )
        self.assertIn('TAVILY_API_KEY="tvly$$secret\\"key"\n', text_present)
        self.assertIn('EXA_API_KEY="exa-secret-key"\n', text_present)
        self.assertIn('SEARXNG_BASE_URL="https://search.example.invalid"\n', text_present)
        for key in ("TAVILY_API_KEY", "EXA_API_KEY", "SEARXNG_BASE_URL"):
            self.assertNotIn(key, public_present)

        invalid_searxng_urls = (
            "http://search.example.invalid",
            "https://localhost:8888",
            "https://127.0.0.1:8888",
            "https://host.docker.internal:8888",
            "https://user:pass@search.example.invalid",
            "https://search.example.invalid?q=test",
        )
        for bad_url in invalid_searxng_urls:
            with (
                self.subTest(searxng_base_url=bad_url),
                self.assertRaises(ValueError),
            ):
                renderer.render({**fixture_settings(), "SEARXNG_BASE_URL": bad_url})

    def test_google_calendar_payos_payment_and_cloudflare_proxies(self):
        values = fixture_settings()
        values.update(
            BILLING_RELEASE_MODE="PAID_ENABLED",
            PAYMENT_WEBHOOK_SECRET="whsec_fixture",
            PAYOS_CLIENT_ID="payos_fixture",
        )
        text, _ = renderer.render(values)
        self.assertNotIn("local_mock", text)
        self.assertIn('CALENDAR_PROVIDER="google"', text)
        self.assertIn('PAYMENT_PROVIDER="payos"', text)
        self.assertIn('BILLING_ENABLED_METHODS="vietqr"', text)
        self.assertIn('BILLING_RELEASE_MODE="PAID_ENABLED"', text)
        self.assertIn(
            'GOOGLE_REDIRECT_URI="https://staging.example.invalid/api/v1/account/calendar/google/callback"',
            text,
        )
        self.assertIn(
            'CALENDAR_WEBHOOK_BASE_URL="https://staging.example.invalid"', text
        )
        self.assertIn('APP_PUBLIC_API_URL="https://staging.example.invalid"', text)
        self.assertIn('PAYMENT_WEBHOOK_SECRET="whsec_fixture"', text)
        self.assertIn('PAYOS_CLIENT_ID="payos_fixture"', text)
        self.assertIn("173.245.48.0/20", text)
        self.assertIn("2400:cb00::/32", text)

    def test_app_public_api_url_defaults_and_validation(self):
        text_default, _ = renderer.render(fixture_settings())
        self.assertIn(
            'APP_PUBLIC_API_URL="https://staging.example.invalid"\n', text_default
        )

        text_explicit, _ = renderer.render(
            {
                **fixture_settings(),
                "APP_PUBLIC_API_URL": "https://api.staging.example.invalid/",
            }
        )
        self.assertIn(
            'APP_PUBLIC_API_URL="https://api.staging.example.invalid"\n', text_explicit
        )

        invalid_urls = (
            "http://staging.example.invalid",
            "https://localhost:8000",
            "https://127.0.0.1:8000",
            "https://staging.example.invalid/api",
            "https://staging.example.invalid/api/",
            "https://staging.example.invalid/API/",
            "https://staging.example.invalid?foo=1",
        )
        for bad_url in invalid_urls:
            with (
                self.subTest(app_public_api_url=bad_url),
                self.assertRaises(ValueError),
            ):
                renderer.render({**fixture_settings(), "APP_PUBLIC_API_URL": bad_url})

    def test_required_google_oauth_and_billing_mode_validation(self):
        for key in ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET"):
            values = fixture_settings()
            values[key] = ""
            with self.subTest(missing=key), self.assertRaises(ValueError):
                renderer.render(values)
        invalid_mode = fixture_settings()
        invalid_mode["BILLING_RELEASE_MODE"] = "INVALID_MODE"
        with self.assertRaises(ValueError):
            renderer.render(invalid_mode)

    def test_atomic_secret_file_is_owner_only(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "secrets"
            renderer.atomic_write(target, "FIXTURE")
            self.assertEqual(target.stat().st_mode & 0o777, 0o600)

    def test_missing_and_multiline_values_fail_without_secret_in_error(self):
        for key, value in [("SECRET_KEY", ""), ("LLM_API_KEY", "FIXTURE\nINJECTION=1")]:
            values = fixture_settings()
            values[key] = value
            with self.assertRaises(ValueError) as caught:
                renderer.render(values)
            self.assertNotIn("FIXTURE", str(caught.exception))

    def test_unsafe_url_and_credentials_rejected(self):
        for key, value in [
            ("LLM_BASE_URL", "http://localhost:8045"),
            ("LLM_BASE_URL", "https://key:secret@example.invalid"),
            ("POSTGRES_PASSWORD", "invalid@URI"),
            ("IMAGE_NAMESPACE", "ghcr.io/fixture;whoami"),
        ]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                renderer.render({**fixture_settings(), key: value})


class DeploymentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.log = self.root / "commands.jsonl"
        (self.root / ".env").write_text("# FIXTURE\n")
        (self.root / ".deployment.json").write_text(
            json.dumps(
                {
                    "domain": "staging.example.invalid",
                    "image_namespace": "ghcr.io/fixture",
                }
            )
        )
        (self.root / ".current_tag").write_text("sha-aaaaaaaaaaaa\n")
        stub = """#!/usr/bin/env python3
import json,os,sys
name=os.path.basename(sys.argv[0])
with open(os.environ['DEPLOY_TEST_LOG'],'a') as f: f.write(json.dumps({'command':name,'args':sys.argv[1:],'image':os.environ.get('BACKEND_IMAGE')})+'\\n')
if name=='docker' and 'run' in sys.argv and os.environ.get('FAIL_MIGRATION'): sys.exit(1)
if name=='curl' and os.environ.get('FAIL_TAG') in (os.environ.get('BACKEND_IMAGE') or ''): sys.exit(1)
"""
        for name in ("docker", "curl", "sleep", "flock"):
            binary = self.root / name
            binary.write_text(stub)
            binary.chmod(0o755)
        self.env = {
            **os.environ,
            "FOCUSFLOW_DEPLOY_DIR": str(self.root),
            "DEPLOY_TEST_LOG": str(self.log),
            "FAIL_TAG": "NEVER_MATCHES",
            "PATH": str(self.root) + os.pathsep + os.environ["PATH"],
        }

    def run_script(self, name="deploy.sh", *args, **env):
        return subprocess.run(
            ["bash", str(SCRIPTS / name), *args],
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

    def test_healthy_deploy_records_tags_after_migration_and_smoke(self):
        result = self.run_script("deploy.sh", "sha-bbbbbbbbbbbb")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            (self.root / ".current_tag").read_text().strip(), "sha-bbbbbbbbbbbb"
        )
        self.assertEqual(
            (self.root / ".previous_tag").read_text().strip(), "sha-aaaaaaaaaaaa"
        )
        calls = self.calls()
        migration = next(i for i, row in enumerate(calls) if "run" in row["args"])
        smoke = next(i for i, row in enumerate(calls) if row["command"] == "curl")
        self.assertLess(migration, smoke)
        self.assertFalse(
            any("build" in row["args"] or "down" in row["args"] for row in calls)
        )

    def test_failed_smoke_restores_previous_and_still_exits_failure(self):
        result = self.run_script(
            "deploy.sh", "sha-bbbbbbbbbbbb", FAIL_TAG=":sha-bbbbbbbbbbbb"
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(
            (self.root / ".current_tag").read_text().strip(), "sha-aaaaaaaaaaaa"
        )
        self.assertTrue(
            any(
                row["image"].endswith("sha-aaaaaaaaaaaa")
                for row in self.calls()
                if row["image"]
            )
        )

    def test_migration_failure_never_launches_new_application(self):
        self.assertNotEqual(
            self.run_script(
                "deploy.sh", "sha-bbbbbbbbbbbb", FAIL_MIGRATION="1"
            ).returncode,
            0,
        )
        self.assertEqual(
            (self.root / ".current_tag").read_text().strip(), "sha-aaaaaaaaaaaa"
        )
        self.assertFalse(
            any(
                "backend" in row["args"] and "up" in row["args"] for row in self.calls()
            )
        )

    def test_manual_rollback_never_downgrades_schema(self):
        (self.root / ".previous_tag").write_text("sha-bbbbbbbbbbbb\n")
        result = self.run_script("rollback.sh")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            (self.root / ".current_tag").read_text().strip(), "sha-bbbbbbbbbbbb"
        )
        self.assertFalse(
            any(
                "run" in row["args"] or "downgrade" in row["args"]
                for row in self.calls()
            )
        )

    def test_untrusted_tag_rejected_before_docker(self):
        self.assertNotEqual(
            self.run_script("deploy.sh", "staging;whoami").returncode, 0
        )
        self.assertEqual(self.calls(), [])


class EmbeddingRendererTests(unittest.TestCase):
    def test_local_embedding_renders_https_tunnel_config(self):
        values = {
            **fixture_settings(),
            "EMBEDDING_PROVIDER": "local",
            "EMBEDDING_BASE_URL": "https://embed-staging.coftech.dev",
            "EMBEDDING_MODEL": "google/embeddinggemma-300m",
            "EMBEDDING_DIMENSIONS": "768",
        }
        text, _ = renderer.render(values)
        self.assertIn('EMBEDDING_PROVIDER="local"\n', text)
        self.assertIn('EMBEDDING_BASE_URL="https://embed-staging.coftech.dev"\n', text)
        self.assertIn('EMBEDDING_MODEL="google/embeddinggemma-300m"\n', text)
        self.assertIn('EMBEDDING_DIMENSIONS="768"\n', text)

    def test_invalid_embedding_config_rejected(self):
        invalid_cases = (
            {"EMBEDDING_PROVIDER": "mock"},
            {"EMBEDDING_PROVIDER": "local"},
            {
                "EMBEDDING_PROVIDER": "local",
                "EMBEDDING_BASE_URL": "http://embed-staging.coftech.dev",
            },
            {
                "EMBEDDING_PROVIDER": "local",
                "EMBEDDING_BASE_URL": "https://127.0.0.1:8090",
            },
            {
                "EMBEDDING_PROVIDER": "local",
                "EMBEDDING_BASE_URL": "https://embed-staging.coftech.dev",
                "EMBEDDING_DIMENSIONS": "0",
            },
            {
                "EMBEDDING_PROVIDER": "local",
                "EMBEDDING_BASE_URL": "https://embed-staging.coftech.dev",
                "EMBEDDING_DIMENSIONS": "abc",
            },
        )
        for overrides in invalid_cases:
            with self.assertRaises(ValueError):
                renderer.render({**fixture_settings(), **overrides})


if __name__ == "__main__":
    unittest.main()
