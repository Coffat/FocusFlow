"""Provisioning contract tests with stubbed az/ssh-keygen; no cloud resources."""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "provision.sh"


class ProvisionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.log = self.root / "calls.jsonl"
        az = self.root / "az"
        az.write_text("""#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
a = sys.argv[1:]
with open(os.environ['AZ_TEST_LOG'], 'a') as f: f.write(json.dumps(a) + '\\n')
if a[:2] == ['account', 'show']: print(os.environ.get('AZ_TEST_SUBSCRIPTION', 'fixture-sub'))
elif a[:2] == ['group', 'exists']: print(os.environ.get('AZ_TEST_EXISTS', 'false'))
elif a[:2] == ['vm', 'list']: print('focusflow-staging')
elif a[:2] == ['vm', 'show']:
    print(os.environ.get('AZ_TEST_KEY_ONLY', 'true') if 'osProfile.linuxConfiguration.disablePasswordAuthentication' in a else os.environ.get('AZ_TEST_TAG', 'staging'))
elif a[:3] == ['network', 'public-ip', 'show']:
    print('fixture.eastasia.cloudapp.azure.com')
elif a[:2] == ['vm', 'create']:
    config = Path(a[a.index('--custom-data') + 1]).read_text()
    assert '__FOCUSFLOW_DOMAIN__' not in config
    (Path(os.environ['AZ_TEST_LOG']).parent / 'rendered-cloud-init.yaml').write_text(config)
""")
        az.chmod(0o755)
        keygen = self.root / "ssh-keygen"
        keygen.write_text("#!/bin/sh\nexit 0\n")
        keygen.chmod(0o755)
        self.key = self.root / "public-key"
        self.key.write_text("ssh-ed25519 FIXTURE_NOT_A_REAL_KEY\n")
        self.env = {
            **os.environ,
            "PATH": str(self.root) + os.pathsep + os.environ["PATH"],
            "AZ_TEST_LOG": str(self.log),
            "AZURE_SUBSCRIPTION_ID": "fixture-sub",
            "SSH_PUBLIC_KEY_FILE": str(self.key),
            "DNS_LABEL": "fixture-focusflow",
            "VM_NAME": "focusflow-staging",
            "RESOURCE_GROUP": "rg-fixture",
            "OS_DISK_GB": "64",
        }

    def run_script(self, **env):
        return subprocess.run(
            ["bash", str(SCRIPT)],
            check=False,
            env={**self.env, **env},
            capture_output=True,
            text=True,
        )

    def calls(self):
        return (
            [json.loads(line) for line in self.log.read_text().splitlines()]
            if self.log.exists()
            else []
        )

    def test_new_vm_uses_key_only_and_static_ip(self):
        result = self.run_script()
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = self.calls()
        vm = next(a for a in calls if a[:2] == ["vm", "create"])
        self.assertEqual(vm[vm.index("--authentication-type") + 1], "ssh")
        self.assertEqual(vm[vm.index("--image") + 1], "Ubuntu2404")
        self.assertEqual(vm[vm.index("-l") + 1], "eastasia")
        self.assertEqual(vm[vm.index("--size") + 1], "Standard_B2als_v2")
        rendered = (self.root / "rendered-cloud-init.yaml").read_text()
        self.assertIn("FOCUSFLOW_DOMAIN=staging-focusflow.coftech.dev", rendered)
        self.assertIn("trusted_proxies static 127.0.0.1/32 ::1/128", rendered)
        self.assertIn("173.245.48.0/20", rendered)
        self.assertIn("2400:cb00::/32", rendered)
        ip = next(a for a in calls if a[:3] == ["network", "public-ip", "create"])
        self.assertEqual(ip[ip.index("--allocation-method") + 1], "Static")
        rules = [a for a in calls if a[:4] == ["network", "nsg", "rule", "create"]]
        self.assertEqual(
            {a[a.index("--destination-port-ranges") + 1] for a in rules},
            {"22", "80", "443"},
        )

    def test_empty_focusflow_domain_falls_back_to_azure_fqdn(self):
        result = self.run_script(FOCUSFLOW_DOMAIN="")
        self.assertEqual(result.returncode, 0, result.stderr)
        rendered = (self.root / "rendered-cloud-init.yaml").read_text()
        self.assertIn("FOCUSFLOW_DOMAIN=fixture.eastasia.cloudapp.azure.com", rendered)

    def test_existing_managed_vm_not_recreated(self):
        result = self.run_script(AZ_TEST_EXISTS="true", SSH_SOURCE="192.0.2.1/32")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(any(a[:2] == ["vm", "create"] for a in self.calls()))
        ssh = next(a for a in self.calls() if "allow-22" in a)
        self.assertEqual(
            ssh[ssh.index("--source-address-prefixes") + 1], "192.0.2.1/32"
        )

    def test_wrong_subscription_stops_before_mutations(self):
        self.assertNotEqual(self.run_script(AZ_TEST_SUBSCRIPTION="wrong").returncode, 0)
        self.assertEqual(len(self.calls()), 1)

    def test_unmanaged_or_password_vm_not_modified(self):
        for field in [{"AZ_TEST_TAG": "other"}, {"AZ_TEST_KEY_ONLY": "false"}]:
            with self.subTest(field=field):
                self.log.unlink(missing_ok=True)
                self.assertNotEqual(
                    self.run_script(AZ_TEST_EXISTS="true", **field).returncode, 0
                )
                self.assertFalse(any("create" in a for a in self.calls()))

    def test_private_key_rejected_before_azure(self):
        self.key.write_text("-----BEGIN OPENSSH PRIVATE KEY-----\nFIXTURE\n")
        self.assertNotEqual(self.run_script().returncode, 0)
        self.assertEqual(self.calls(), [])

    def test_invalid_inputs_rejected_before_azure(self):
        for env in [
            {"DNS_LABEL": "bad.label"},
            {"OS_DISK_GB": "31"},
            {"VM_NAME": "bad'name"},
            {"FOCUSFLOW_DOMAIN": "bad/domain"},
        ]:
            with self.subTest(env=env):
                self.assertNotEqual(self.run_script(**env).returncode, 0)
                self.assertEqual(self.calls(), [])


if __name__ == "__main__":
    unittest.main()
