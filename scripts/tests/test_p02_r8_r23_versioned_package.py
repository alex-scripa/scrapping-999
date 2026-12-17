import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from scripts import p02_r8_research_export_controller_r23 as controller
from scripts import p02_r8_export_worker_r8 as worker


class R23VersionedPackageTests(unittest.TestCase):
    def setUp(self):
        self.contract = controller.load_contract()

    def test_pair_limit_is_consistent_and_every_other_resource_cap_is_unchanged(self):
        previous = json.loads((controller.ROOT /
                               "docs/evidence/p02/r8-export/runtime-package/r8-acl-corrections/"
                               "topology-contract.json").read_text(encoding="utf-8"))
        new_caps = self.contract["resource_caps"]
        old_caps = previous["resource_caps"]
        self.assertEqual(new_caps["maximum_candidate_pairs"], 2_000_000)
        self.assertEqual(worker.export.MAX_CANDIDATE_PAIRS, 2_000_000)
        self.assertEqual(controller.MAX_WORKER_FAILURE_CANDIDATE_PAIRS, 2_000_000)
        self.assertEqual({key: value for key, value in new_caps.items()
                          if key != "maximum_candidate_pairs"},
                         {key: value for key, value in old_caps.items()
                          if key != "maximum_candidate_pairs"})
        self.assertEqual(self.contract["contract_version"], 3)
        self.assertIs(self.contract["authorization"]["runtime_authorized"], False)
        self.assertEqual(new_caps["maximum_run_seconds"], 6_000)
        self.assertEqual(new_caps["cleanup_reserve_seconds"], 120)

    def test_dependency_map_matches_exact_runtime_sources_and_mounts(self):
        pins = controller.runtime_artifact_pins(self.contract)
        map_path = controller.PACKAGE / "runtime-dependency-map-r23.json"
        dependency_map = json.loads(map_path.read_text(encoding="utf-8"))
        self.assertEqual(dependency_map["source_artifact_sha256"],
                         {key: value for key, value in pins.items() if key != map_path.relative_to(controller.ROOT).as_posix()})
        self.assertEqual(dependency_map["mounts"], controller._runtime_mount_map(self.contract))
        self.assertIn(map_path.relative_to(controller.ROOT).as_posix(), pins)
        self.assertEqual(dependency_map["resource_caps"], self.contract["resource_caps"])
        key_mount = next(item for item in dependency_map["mounts"]
                         if item["destination"] == "/run/secrets/r8-hmac-key")
        self.assertEqual(key_mount, {
            "container": "worker",
            "source": "owner-managed-protected-key-file-via---key-file",
            "destination": "/run/secrets/r8-hmac-key",
            "mode": "ro",
            "kind": "owner-managed-key",
        })
        self.assertNotIn("runtime-generated:r8-hmac-key", json.dumps(dependency_map))
        self.assertEqual(dependency_map["secrets"]["creation"], controller.DATABASE_SECRET_CREATION_POLICY)
        self.assertNotIn("key_file", dependency_map)
        self.assertNotIn("key_path", dependency_map)
        self.assertEqual(self.contract["output_and_key"]["key_policy"], controller.ACCEPTED_KEY_POLICY)
        self.assertEqual(self.contract["output_and_key"]["output"], controller.BOUNDED_DIAGNOSTIC_POLICY)

    def test_dependency_map_validator_rejects_stale_key_and_diagnostic_policy(self):
        pins = {path.relative_to(controller.ROOT).as_posix(): controller.sha256_file(path)
                for path in controller._runtime_source_paths(self.contract)}
        original = json.loads((controller.PACKAGE / "runtime-dependency-map-r23.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory(dir=controller.ROOT) as directory:
            map_path = Path(directory) / "runtime-dependency-map-r23.json"
            for field, invalid_value in (
                    ("secrets", {"creation": "only after fresh exact runtime grant", "values_recorded": False}),
                    ("mounts", [dict(item, source="runtime-generated:r8-hmac-key")
                                 if item["destination"] == "/run/secrets/r8-hmac-key" else item
                                 for item in original["mounts"]])):
                tampered = dict(original)
                tampered[field] = invalid_value
                map_path.write_text(json.dumps(tampered), encoding="utf-8")
                with mock.patch.object(controller, "PACKAGE", Path(directory)):
                    with self.subTest(field=field), self.assertRaisesRegex(
                            controller.ControllerError, "RUNTIME_DEPENDENCY_MAP_MISMATCH"):
                        controller._validate_runtime_dependency_map(self.contract, pins)

        with tempfile.TemporaryDirectory(dir=controller.ROOT) as directory:
            map_path = Path(directory) / "runtime-dependency-map-r23.json"
            map_path.write_text(json.dumps(original), encoding="utf-8")
            for field, invalid_value in (
                    ("key_policy", "OPEN until owner accepts packet; no key file is created now"),
                    ("output", "canonical closed schema only; 64 MiB cap; raw input and candidate diagnostics never persisted")):
                tampered_contract = dict(self.contract)
                tampered_contract["output_and_key"] = dict(self.contract["output_and_key"], **{field: invalid_value})
                with mock.patch.object(controller, "PACKAGE", Path(directory)):
                    with self.subTest(contract_field=field), self.assertRaisesRegex(
                            controller.ControllerError, "RUNTIME_DEPENDENCY_MAP_MISMATCH"):
                        controller._validate_runtime_dependency_map(tampered_contract, pins)

    def test_dependency_map_tampering_fails_closed(self):
        pins = {path.relative_to(controller.ROOT).as_posix(): controller.sha256_file(path)
                for path in controller._runtime_source_paths(self.contract)}
        original = json.loads((controller.PACKAGE / "runtime-dependency-map-r23.json").read_text(encoding="utf-8"))
        tampered = dict(original)
        tampered["mounts"] = list(original["mounts"])
        tampered["mounts"][0] = dict(tampered["mounts"][0], mode="rw")
        with tempfile.TemporaryDirectory(dir=controller.ROOT) as directory:
            map_path = Path(directory) / "runtime-dependency-map-r23.json"
            map_path.write_text(json.dumps(tampered), encoding="utf-8")
            with mock.patch.object(controller, "PACKAGE", Path(directory)):
                with self.assertRaisesRegex(controller.ControllerError, "RUNTIME_DEPENDENCY_MAP_MISMATCH"):
                    controller._validate_runtime_dependency_map(self.contract, pins)

    def test_offline_preflight_verifies_package_without_runtime_access(self):
        result = controller.offline_preflight()
        self.assertEqual(result["status"], "READY_FOR_RE-REVIEW")
        self.assertFalse(result["docker_called"])
        self.assertFalse(result["database_access"])
        self.assertFalse(result["real_rows"])
        self.assertFalse(result["export_written"])
        self.assertFalse(result["runtime_authorized"])
        self.assertEqual(result["candidate_pair_limit"], 2_000_000)
        self.assertTrue(result["runtime_dependency_map_verified"])


if __name__ == "__main__":
    unittest.main()
