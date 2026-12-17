from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
HARNESS = ROOT / "docs/evidence/p02/r8-export/runtime-package/r24-candidate-pair-count/fixture-only-r24/fixture_restore_to_count_r24.py"


class FixtureRestoreToCountR24Tests(unittest.TestCase):
    def run_harness(self, *args):
        return subprocess.run([sys.executable, "-B", str(HARNESS), *args], cwd=ROOT,
                              capture_output=True, text=True, timeout=15, check=False)

    def test_offline_preflight_is_ready_but_explicitly_blocks_vm(self):
        result = self.run_harness("--preflight-only")
        self.assertEqual(result.returncode, 2, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], "FIXTURE_PACKAGE_READY_VM_BLOCKED")
        self.assertEqual(report["vm_status"], "BLOCKED_MISSING_VERIFIED_INVENTORY_AND_AUTHORIZATION")
        self.assertIs(report["docker_called"], False)

    def test_synthetic_in_memory_restore_and_production_counter_agree(self):
        result = self.run_harness("--synthetic-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], "SYNTHETIC_LOCAL_RESTORE_TO_COUNT_PASS")
        self.assertEqual(report["result"]["candidate_pair_count"], 3)
        self.assertIs(report["docker_called"], False)
        self.assertIs(report["database_service_started"], False)
        self.assertIs(report["network_used"], False)

    def test_external_run_without_verified_inventory_fails_before_adapter(self):
        result = self.run_harness("--run")
        self.assertEqual(result.returncode, 2)
        report = json.loads(result.stderr)
        self.assertEqual(report["code"], "FIXTURE_RUN_BLOCKED_INVENTORY_AND_AUTHORIZATION_REQUIRED")
        self.assertIs(report["docker_called"], False)


if __name__ == "__main__":
    unittest.main()
