from __future__ import annotations

import json
import unittest
from unittest import mock

from scripts import p02_r8_pair_count_controller_r1 as controller


class PairCountControllerOfflineTests(unittest.TestCase):
    def test_preflight_verifies_pins_without_runtime_access(self):
        result = controller.offline_preflight()
        self.assertEqual(result["status"], "READY_FOR_INDEPENDENT_REVIEW")
        self.assertIs(result["docker_called"], False)
        self.assertIs(result["database_access"], False)
        self.assertIs(result["real_rows"], False)
        self.assertIs(result["runtime_authorized"], False)
        self.assertIs(result["hmac_key_required"], False)
        self.assertTrue(result["runtime_controller_present"])

    def test_run_requires_fresh_review_and_coordinator_grant_but_never_calls_docker(self):
        with mock.patch.object(controller, "offline_preflight", side_effect=AssertionError("must gate first")):
            with mock.patch("builtins.print") as output:
                status = controller.main(["--run"])
        self.assertEqual(status, 3)
        rendered = json.loads(output.call_args.args[0])
        self.assertEqual(rendered["code"], "FRESH_REVIEW_AND_COORDINATOR_GRANT_REQUIRED")
        self.assertIs(rendered["docker_called"], False)
        self.assertIs(rendered["database_access"], False)


if __name__ == "__main__":
    unittest.main()
