import contextlib
import io
import json
from pathlib import Path
import re
import shlex
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import p02_legacy_audit as audit
import p02_r8_tooling_probe as probe


class FullLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.contract, self.contract_hash = probe.load_contract()
        self.counter = 0
        self.containers = {}
        self.calls = []
        self.create_exit_code = 0
        self.image_metadata_override = None
        self.exec_output = json.dumps({"python": None, "libc_family": "unknown", "binaries": {}, "psycopg": None})
        self.mountinfo_override = None
        self.state_dir = probe.PACKAGE / ".mock-tooling-probe-state"
        self.state_dir.mkdir(exist_ok=True)

    def tearDown(self):
        for child in self.state_dir.glob("*.json"):
            child.unlink()
        self.state_dir.rmdir()

    def fake_docker(self, args, **kwargs):
        self.calls.append(list(args))
        if args[0:2] == ["image", "inspect"]:
            self.assertEqual(args[3], "--format")
            self.assertEqual(args[4], probe.IMAGE_INSPECT_FORMAT)
            candidate = next(x for x in self.contract["candidates"] if x["id"] == args[2])
            volumes, healthcheck = self.image_metadata_override or (candidate["declared_volumes"], candidate["healthcheck"])
            values = (candidate["id"], candidate["created"], "linux/amd64", candidate["repo_digest"], json.dumps(candidate["entrypoint"], separators=(",", ":")), json.dumps(candidate["command"], separators=(",", ":")), json.dumps(volumes, separators=(",", ":")), json.dumps(healthcheck, separators=(",", ":")))
            value = "|".join(values)
            return audit.subprocess.CompletedProcess(args, 0, value.encode(), b"")
        if args[0] == "create":
            if self.create_exit_code:
                return audit.subprocess.CompletedProcess(args, self.create_exit_code, b"", b"")
            candidate = next(x for x in self.contract["candidates"] if x["id"] in args)
            token = next(x.split("=", 1)[1] for x in args if x.startswith("org.openai.codex.p02.tooling.token="))
            contract_hash = next(x.split("=", 1)[1] for x in args if x.startswith("org.openai.codex.p02.tooling.contract="))
            self.counter += 1
            cid = f"{self.counter:064x}"
            self.containers[cid] = {"candidate": candidate, "token": token, "contract": contract_hash, "status": "created"}
            return audit.subprocess.CompletedProcess(args, 0, cid.encode(), b"")
        if args[0] == "inspect":
            self.assertEqual(args[1], "--format")
            self.assertEqual(args[2], probe.CONTAINER_INSPECT_FORMAT)
            cid = args[-1]
            item = self.containers[cid]
            c = item["candidate"]
            cap = self.contract["limits"]
            paths = c["scratch_tmpfs"]
            mounts = item.get("mounts_override")
            if mounts is None:
                mounts = [] if not paths else [{"Type": "tmpfs", "Source": "", "Destination": next(iter(paths)), "Mode": next(iter(paths.values())), "RW": True, "Propagation": ""}]
            vals = [cid, c["id"], item["token"], item["contract"], c["id"], item["status"], json.dumps(mounts, separators=(",", ":")), "none", "null", "true", str(cap["container_memory_bytes"]), str(cap["container_memory_swap_bytes"]), "500000000", str(cap["pids"]), "65534:65534", '["/bin/sh"]', '["-c","sleep 90"]', '["ALL"]', '["no-new-privileges:true"]', "no", "none", json.dumps(c["declared_volumes"], separators=(",", ":")), '{"Test":["NONE"]}', json.dumps(paths if paths else None, separators=(",", ":"))]
            return audit.subprocess.CompletedProcess(args, 0, "|".join(vals).encode(), b"")
        if args[0] == "start":
            self.containers[args[1]]["status"] = "running"
            return audit.subprocess.CompletedProcess(args, 0, args[1].encode(), b"")
        if args[0] == "exec":
            if args[2:] == ["cat", "/proc/self/mountinfo"]:
                item = self.containers[args[1]]
                candidate = item["candidate"]
                if self.mountinfo_override is not None:
                    value = self.mountinfo_override
                elif candidate["scratch_tmpfs"]:
                    target = next(iter(candidate["scratch_tmpfs"]))
                    value = f"1 0 0:1 / {target} rw,nosuid,nodev,noexec - tmpfs tmpfs rw,size=67108864\n"
                else:
                    value = "1 0 0:1 / / rw,relatime - overlay overlay rw\n"
                return audit.subprocess.CompletedProcess(args, 0, value.encode(), b"")
            return audit.subprocess.CompletedProcess(args, 0, self.exec_output.encode(), b"")
        if args[0] == "rm":
            self.containers.pop(args[-1], None)
            return audit.subprocess.CompletedProcess(args, 0, args[-1].encode(), b"")
        if args[0] == "ps":
            ids = [cid for cid, row in self.containers.items() if row["token"] in " ".join(args) and row["contract"] in " ".join(args) and row["candidate"]["id"] in " ".join(args)]
            return audit.subprocess.CompletedProcess(args, 0, "\n".join(ids).encode(), b"")
        raise AssertionError(f"unexpected Docker command: {args[0]}")

    def test_full_actual_contract_mocked_lifecycle_for_all_candidates(self):
        with mock.patch.object(probe, "STATE_DIR", self.state_dir), mock.patch.object(probe.audit, "docker", side_effect=self.fake_docker):
            result = probe.probe_all(self.contract, self.contract_hash, "0123456789abcdef01234567")
        self.assertEqual(result["status"], "TOOLING_PROBED")
        self.assertFalse(result["runtime_approved"])
        self.assertFalse(result["database_access"])
        self.assertEqual([x["role"] for x in result["images"]], [x["role"] for x in self.contract["candidates"]])
        self.assertEqual(sum(1 for x in self.calls if x[0] == "start"), 3)
        self.assertEqual(sum(1 for x in self.calls if x[0] == "exec"), 6)
        self.assertEqual(sum(1 for x in self.calls if x[0] == "rm"), 3)
        for call in (x for x in self.calls if x[0] == "exec" and x[2:4] == ["/bin/sh", "-c"]):
            self.assertEqual(call[2:4], ["/bin/sh", "-c"])
            self.assertEqual(call[4], probe.probe_command())
        for call in (x for x in self.calls if x[0] == "create"):
            self.assertIn("--network=none", call)
            self.assertIn("--read-only", call)
            self.assertIn("--pull=never", call)
            self.assertIn("--no-healthcheck", call)
            self.assertFalse(any(x in {"-v", "--volume", "--mount", "-p", "--publish"} or x.startswith("--publish") for x in call))
        pg_args = next(x for x in self.calls if x[0] == "create" and self.contract["candidates"][0]["id"] in x)
        self.assertIn("--tmpfs", pg_args)
        self.assertIn("/var/lib/postgresql/data:" + self.contract["candidates"][0]["scratch_tmpfs"]["/var/lib/postgresql/data"], pg_args)
        for candidate in self.contract["candidates"][1:]:
            geo_args = next(x for x in self.calls if x[0] == "create" and candidate["id"] in x)
            self.assertNotIn("--tmpfs", geo_args)
        for call in (x for x in self.calls if x[0] == "rm"):
            self.assertEqual(call[:3], ["rm", "--force", "--volumes"])
            self.assertEqual(len(call), 4)
        generated = probe.probe_command()
        self.assertTrue(generated.rstrip().endswith("fi"))
        self.assertFalse(re.search(r";\s*fi\s*\Z", generated))
        self.assertIn("else\n", generated)
        tokens = list(shlex.shlex(generated, posix=True, punctuation_chars=";"))
        self.assertEqual(tokens[0], "if")
        self.assertIn("elif", tokens)
        self.assertIn("else", tokens)
        self.assertEqual(tokens[-1], "fi")
        count = len(self.calls)
        with mock.patch.object(probe, "STATE_DIR", self.state_dir), mock.patch.object(probe.audit, "docker", side_effect=self.fake_docker):
            with self.assertRaises(probe.ProbeError):
                probe.probe_all(self.contract, self.contract_hash, "0123456789abcdef01234567")
        self.assertEqual(len(self.calls), count)

    def test_preflight_and_missing_grant_never_call_docker(self):
        with mock.patch.object(probe.audit, "docker") as docker, contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(probe.main(["--preflight-only"]), 0)
            self.assertIn("READY_FOR_ISOLATION_REVIEW_ONLY", out.getvalue())
        with mock.patch.object(probe.audit, "docker") as docker, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(probe.main(["--run", "--grant", "missing.json"]), 2)
        docker.assert_not_called()

    def test_bad_isolation_inspect_blocks_start_and_cleans_exact_id(self):
        orig = self.fake_docker
        def mismatched(args, **kwargs):
            if args[0] == "inspect" and args[-1] in self.containers:
                r = orig(args, **kwargs)
                parts = r.stdout.decode().split("|")
                parts[7] = "bridge"
                return audit.subprocess.CompletedProcess(args, 0, "|".join(parts).encode(), b"")
            return orig(args, **kwargs)
        candidate = self.contract["candidates"][0]
        with mock.patch.object(probe, "STATE_DIR", self.state_dir), mock.patch.object(probe.audit, "docker", side_effect=mismatched):
            with self.assertRaises(probe.ProbeError):
                now = __import__("time").monotonic()
                probe.probe_one(candidate, "0123456789abcdef01234567", self.contract, self.contract_hash, now + 120, now + 180)
        self.assertFalse(any(x[0] == "start" for x in self.calls))
        self.assertEqual(sum(x[0] == "rm" for x in self.calls), 1)

    def test_container_inspect_failure_receipt_identifies_only_normalized_field(self):
        original = self.fake_docker
        def mismatched(args, **kwargs):
            result = original(args, **kwargs)
            if args[0] == "inspect" and args[-1] in self.containers:
                parts = result.stdout.decode().split("|")
                parts[7] = "bridge"
                return audit.subprocess.CompletedProcess(args, 0, "|".join(parts).encode(), b"")
            return result
        candidate = self.contract["candidates"][0]
        with mock.patch.object(probe, "STATE_DIR", self.state_dir), mock.patch.object(probe.audit, "docker", side_effect=mismatched):
            now = __import__("time").monotonic()
            with self.assertRaises(probe.ProbeError) as caught:
                probe.probe_one(candidate, "0123456789abcdef01234567", self.contract, self.contract_hash, now + 120, now + 180)
        self.assertEqual(caught.exception.receipt["inspection_diagnostics"], [
            {"field": "host.network_disabled", "expected": True, "actual": False}])
        self.assertEqual(caught.exception.receipt["cleanup_outcome"], "REMOVED")

    def test_effective_tmpfs_failure_blocks_inventory_and_cleans_exact_id(self):
        self.mountinfo_override = "1 0 0:1 / /var/lib/postgresql/data ro - ext4 /dev/private ro,size=12\n"
        candidate = self.contract["candidates"][0]
        with mock.patch.object(probe, "STATE_DIR", self.state_dir), mock.patch.object(probe.audit, "docker", side_effect=self.fake_docker):
            now = __import__("time").monotonic()
            with self.assertRaises(probe.ProbeError) as caught:
                probe.probe_one(candidate, "0123456789abcdef01234567", self.contract, self.contract_hash, now + 120, now + 180)
        receipt = caught.exception.receipt
        self.assertFalse(receipt["exec_outcome"] == "PASSED")
        self.assertEqual(receipt["cleanup_outcome"], "REMOVED")
        self.assertEqual({row["field"] for row in receipt["effective_mount_diagnostics"]}, {
            "effective_mount.scratch.type", "effective_mount.scratch.source",
            "effective_mount.scratch.rw", "effective_mount.scratch.nodev",
            "effective_mount.scratch.nosuid", "effective_mount.scratch.noexec",
            "effective_mount.scratch.size_bytes"})
        self.assertNotIn("/dev/private", json.dumps(receipt))
        self.assertEqual(sum(x[0] == "exec" for x in self.calls), 1)
        self.assertEqual(sum(x[0] == "rm" for x in self.calls), 1)

    def test_recovery_removes_only_one_exact_label_match(self):
        candidate = self.contract["candidates"][0]
        token = "0123456789abcdef01234567"
        cid = "a" * 64
        self.containers[cid] = {"candidate": candidate, "token": token, "contract": self.contract_hash, "status": "created"}
        with mock.patch.object(probe.audit, "docker", side_effect=self.fake_docker):
            result = probe._recover_candidate(candidate, token, self.contract_hash, self.contract, __import__("time").monotonic() + 30)
        self.assertEqual(result["outcome"], "REMOVED")
        self.assertNotIn(cid, self.containers)
        ps_call = next(x for x in self.calls if x[0] == "ps")
        self.assertIn("--no-trunc", ps_call)

    def test_exec_failure_keeps_full_receipt_and_exact_cleanup_outcome(self):
        self.exec_output = "not-json"
        candidate = self.contract["candidates"][1]
        with mock.patch.object(probe, "STATE_DIR", self.state_dir), mock.patch.object(probe.audit, "docker", side_effect=self.fake_docker):
            now = __import__("time").monotonic()
            with self.assertRaises(probe.ProbeError) as caught:
                probe.probe_one(candidate, "0123456789abcdef01234567", self.contract, self.contract_hash, now + 120, now + 180)
        self.assertEqual(caught.exception.receipt["exec_outcome"], "FAILED")
        self.assertEqual(caught.exception.receipt["cleanup_outcome"], "REMOVED")
        self.assertTrue(caught.exception.receipt["created_config_verified"])
        self.assertTrue(caught.exception.receipt["started_config_verified"])
        self.assertEqual(sum(x[0] == "rm" for x in self.calls), 1)

    def test_recovery_ambiguous_full_ids_are_not_deleted(self):
        candidate = self.contract["candidates"][0]
        token = "0123456789abcdef01234567"
        ids = ["b" * 64, "c" * 64]
        for cid in ids:
            self.containers[cid] = {"candidate": candidate, "token": token, "contract": self.contract_hash, "status": "created"}
        with mock.patch.object(probe.audit, "docker", side_effect=self.fake_docker):
            result = probe._recover_candidate(candidate, token, self.contract_hash, self.contract, __import__("time").monotonic() + 30)
        self.assertEqual(result, {"outcome": "AMBIGUOUS_MATCHES", "ids": ids})
        self.assertFalse(any(x[0] == "rm" for x in self.calls))

    def test_recovery_cleans_exact_owned_container_even_if_mount_inspection_fails(self):
        candidate = self.contract["candidates"][0]
        token = "0123456789abcdef01234567"
        cid = "d" * 64
        self.containers[cid] = {"candidate": candidate, "token": token, "contract": self.contract_hash, "status": "created",
                                "mounts_override": [{"Type": "volume", "Name": "unique-anonymous", "Source": "/internal/docker/volume", "Destination": "/var/lib/postgresql/data", "RW": True}]}
        with mock.patch.object(probe.audit, "docker", side_effect=self.fake_docker):
            result = probe._recover_candidate(candidate, token, self.contract_hash, self.contract, __import__("time").monotonic() + 30)
        self.assertEqual(result["outcome"], "REMOVED_AFTER_ISOLATION_MISMATCH")
        self.assertFalse(result["isolation_verified"])
        self.assertEqual(result["cleanup_outcome"], "REMOVED")
        rm_call = next(x for x in self.calls if x[0] == "rm")
        self.assertEqual(rm_call, ["rm", "--force", "--volumes", cid])

    def test_create_failure_recovery_receipt_has_full_owned_cleanup_result(self):
        candidate = self.contract["candidates"][1]
        token = "0123456789abcdef01234567"
        cid = "e" * 64
        self.containers[cid] = {"candidate": candidate, "token": token, "contract": self.contract_hash, "status": "created"}
        self.create_exit_code = 1
        with mock.patch.object(probe, "STATE_DIR", self.state_dir), mock.patch.object(probe.audit, "docker", side_effect=self.fake_docker):
            now = __import__("time").monotonic()
            with self.assertRaises(probe.ProbeError) as caught:
                probe.probe_one(candidate, token, self.contract, self.contract_hash, now + 120, now + 180)
        self.assertEqual(caught.exception.receipt["recovery"]["outcome"], "REMOVED")
        self.assertEqual(caught.exception.receipt["recovery"]["ids"], [cid])
        self.assertEqual(next(x for x in self.calls if x[0] == "ps")[0:4], ["ps", "--all", "--quiet", "--no-trunc"])

    def test_image_volume_or_healthcheck_mismatch_blocks_create(self):
        candidate = self.contract["candidates"][0]
        overrides = [({"/unexpected": {}}, None), (candidate["declared_volumes"], {"Test": ["CMD", "unexpected"]})]
        for override in overrides:
            with self.subTest(override=override):
                self.calls.clear()
                self.image_metadata_override = override
                with mock.patch.object(probe.audit, "docker", side_effect=self.fake_docker):
                    with self.assertRaises(probe.ProbeError):
                        probe.image_metadata(candidate, __import__("time").monotonic() + 30)
                self.assertFalse(any(x[0] == "create" for x in self.calls))
        self.image_metadata_override = None

    def test_missing_optional_image_config_keys_are_indexed_and_validate_as_null(self):
        with mock.patch.object(probe.audit, "docker", side_effect=self.fake_docker):
            for candidate in self.contract["candidates"][1:]:
                result = probe.image_metadata(candidate, __import__("time").monotonic() + 30)
                self.assertIsNone(result["declared_volumes"])
                self.assertIsNone(result["healthcheck"])
        for key in ("Entrypoint", "Cmd", "Volumes", "Healthcheck"):
            self.assertIn(f'index .Config "{key}"', probe.IMAGE_INSPECT_FORMAT)
        for key in ("User", "Entrypoint", "Cmd", "Volumes", "Healthcheck"):
            self.assertIn(f'index .Config "{key}"', probe.CONTAINER_INSPECT_FORMAT)
        for key in ("PortBindings", "Tmpfs"):
            self.assertIn(f'index .HostConfig "{key}"', probe.CONTAINER_INSPECT_FORMAT)

    def test_actual_template_metadata_receipt_is_exact_and_secret_free(self):
        path = probe.ROOT / "docs/evidence/p02/r8-export/coordinator-tooling-template-check-r2.json"
        receipt = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(receipt["status"], "PASS")
        self.assertEqual(receipt["format"], probe.IMAGE_INSPECT_FORMAT)
        self.assertEqual(receipt["format_argv_count"], 1)
        self.assertFalse(receipt["container_actions"])
        self.assertFalse(receipt["database_access"])
        self.assertFalse(receipt["env_or_secret_fields_requested"])
        self.assertEqual([row["image_id"] for row in receipt["images"]], [x["id"] for x in self.contract["candidates"]])
        self.assertTrue(all(row["exit_code"] == 0 for row in receipt["images"]))
        self.assertTrue(all("Env" not in row["metadata"] for row in receipt["images"]))

    def test_container_healthcheck_or_tmpfs_mismatch_blocks_start_and_cleans(self):
        candidate = self.contract["candidates"][0]
        original = self.fake_docker
        for field, value in ((22, '{"Test":["CMD","unexpected"]}'), (23, "{}")):
            self.calls.clear()
            self.containers.clear()
            def mutate(args, **kwargs):
                result = original(args, **kwargs)
                if args[0] == "inspect" and args[-1] in self.containers:
                    parts = result.stdout.decode().split("|")
                    parts[field] = value
                    return audit.subprocess.CompletedProcess(args, 0, "|".join(parts).encode(), b"")
                return result
            with mock.patch.object(probe, "STATE_DIR", self.state_dir), mock.patch.object(probe.audit, "docker", side_effect=mutate):
                now = __import__("time").monotonic()
                with self.assertRaises(probe.ProbeError):
                    probe.probe_one(candidate, "0123456789abcdef01234567", self.contract, self.contract_hash, now + 120, now + 180)
            self.assertFalse(any(x[0] == "start" for x in self.calls))
            rm = next(x for x in self.calls if x[0] == "rm")
            self.assertEqual(rm[:3], ["rm", "--force", "--volumes"])
            self.assertEqual(len(rm), 4)
            self.assertRegex(rm[-1], r"^[a-f0-9]{64}$")

    def test_prestart_accepts_host_tmpfs_when_docker_omits_mounts(self):
        candidate = self.contract["candidates"][0]
        cid = "f" * 64
        self.containers[cid] = {"candidate": candidate, "token": "0123456789abcdef01234567",
                                "contract": self.contract_hash, "status": "created", "mounts_override": []}
        with mock.patch.object(probe.audit, "docker", side_effect=self.fake_docker):
            view = probe._container_view(cid, __import__("time").monotonic() + 30)
        self.assertEqual(probe.inspect_diagnostics(view, cid, candidate, "0123456789abcdef01234567", self.contract_hash, self.contract), [])

    def test_prestart_rejects_unapproved_materialized_mount_with_safe_field_diagnostic(self):
        candidate = self.contract["candidates"][0]
        cid = "f" * 64
        self.containers[cid] = {"candidate": candidate, "token": "0123456789abcdef01234567",
                                "contract": self.contract_hash, "status": "created",
                                "mounts_override": [{"Type": "volume", "Name": "secret-volume-name",
                                                     "Source": "private-host-path", "Destination": "/tmp", "RW": True}]}
        with mock.patch.object(probe.audit, "docker", side_effect=self.fake_docker):
            view = probe._container_view(cid, __import__("time").monotonic() + 30)
        diagnostics = probe.inspect_diagnostics(view, cid, candidate, "0123456789abcdef01234567", self.contract_hash, self.contract)
        self.assertEqual(diagnostics, [{"field": "mount.materialized_shape", "expected": True, "actual": False}])
        self.assertNotIn("private-host-path", json.dumps(diagnostics))

    def test_effective_mountinfo_checks_target_type_flags_and_exact_size(self):
        candidate = self.contract["candidates"][0]
        target = next(iter(candidate["scratch_tmpfs"]))
        good = f"21 1 0:21 / {target} rw,nosuid,nodev,noexec - tmpfs tmpfs rw,size=67108864"
        self.assertEqual(probe.validate_effective_tmpfs(good, candidate), [])
        bad = f"21 1 0:21 / {target} ro,nosuid - ext4 /dev/sda rw,size=12"
        failures = probe.validate_effective_tmpfs(bad, candidate)
        fields = {row["field"] for row in failures}
        self.assertEqual(fields, {"effective_mount.scratch.type", "effective_mount.scratch.source",
                                 "effective_mount.scratch.rw", "effective_mount.scratch.nodev",
                                 "effective_mount.scratch.noexec", "effective_mount.scratch.size_bytes"})
        self.assertNotIn("/dev/sda", json.dumps(failures))


if __name__ == "__main__":
    unittest.main()
