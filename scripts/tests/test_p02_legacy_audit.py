import contextlib
import io
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import p02_legacy_audit as audit


def sql_lexical_summary(sql):
    i = 0
    stack = []
    statements = 0
    state = "normal"
    dollar_tag = None
    while i < len(sql):
        if state == "line_comment":
            if sql[i] == "\n":
                state = "normal"
            i += 1
            continue
        if state == "block_comment":
            if sql.startswith("*/", i):
                state = "normal"
                i += 2
            else:
                i += 1
            continue
        if state == "single_quote":
            if sql.startswith("''", i):
                i += 2
            elif sql[i] == "'":
                state = "normal"
                i += 1
            else:
                i += 1
            continue
        if state == "double_quote":
            if sql.startswith('""', i):
                i += 2
            elif sql[i] == '"':
                state = "normal"
                i += 1
            else:
                i += 1
            continue
        if state == "dollar_quote":
            end = sql.find(dollar_tag, i)
            if end < 0:
                i = len(sql)
            else:
                i = end + len(dollar_tag)
                state = "normal"
            continue
        if sql.startswith("--", i):
            state = "line_comment"
            i += 2
        elif sql.startswith("/*", i):
            state = "block_comment"
            i += 2
        elif sql[i] == "'":
            state = "single_quote"
            i += 1
        elif sql[i] == '"':
            state = "double_quote"
            i += 1
        elif sql[i] == "$":
            match = re.match(r"\$[A-Za-z_][A-Za-z_0-9]*\$|\$\$", sql[i:])
            if match:
                dollar_tag = match.group(0)
                state = "dollar_quote"
                i += len(dollar_tag)
            else:
                i += 1
        elif sql[i] == "(":
            stack.append(i)
            i += 1
        elif sql[i] == ")":
            if not stack:
                raise AssertionError("unmatched SQL close parenthesis")
            stack.pop()
            i += 1
        elif sql[i] == ";":
            statements += 1
            i += 1
        else:
            i += 1
    if state not in {"normal", "line_comment"} or stack:
        raise AssertionError("unclosed SQL quote/comment/parenthesis")
    return statements


def inspect_info_fixture(contract, token, contract_hash, container_id, source=None):
    caps = contract["runtime"]["resource_caps"]
    labels = audit.container_labels(token, contract_hash, contract["input"]["sha256"])
    source_path = audit.repo_path(contract["input"]["path"]).resolve(strict=True)
    docker_source = source if source is not None else next(iter(audit.expected_docker_source_paths(source_path)))
    create = audit.create_args(contract, token, contract_hash)
    command = create[create.index(contract["runtime"]["image_id"]) + 1:]
    return {
        "Id": container_id, "Image": contract["runtime"]["image_id"],
        "Name": f"/p02legacy-{token}", "Config": {"Labels": labels,
            "Env": ["POSTGRES_DB=p02audit", "POSTGRES_HOST_AUTH_METHOD=trust", "PGDATA=/var/lib/postgresql/data"],
            "Cmd": command},
        "HostConfig": {
            "NetworkMode": "none", "PortBindings": {}, "Memory": caps["memory_bytes"],
            "MemorySwap": caps["memory_bytes"], "NanoCpus": int(caps["cpus"] * 1_000_000_000),
            "PidsLimit": caps["pids"], "ShmSize": caps["shm_bytes"], "ReadonlyRootfs": True,
            "CapDrop": ["ALL"], "CapAdd": ["CAP_CHOWN", "CAP_DAC_OVERRIDE", "CAP_FOWNER", "CAP_SETGID", "CAP_SETUID"],
            "Binds": None,
            "Mounts": [{"Type": "bind", "Source": docker_source, "Target": "/input/source.dump", "ReadOnly": True}],
            "Tmpfs": {
                "/var/lib/postgresql/data": f"rw,noexec,nosuid,size={caps['pgdata_tmpfs_bytes']},mode=700",
                "/var/run/postgresql": f"rw,noexec,nosuid,size={caps['socket_tmpfs_bytes']},mode=770",
                "/tmp": f"rw,noexec,nosuid,size={caps['tmp_tmpfs_bytes']},mode=1777",
            }, "LogConfig": {"Type": "none"}, "RestartPolicy": {"Name": "no"},
            "SecurityOpt": ["no-new-privileges=true"],
        },
        # Docker's create-time inspect materializes the bind here; legacy --tmpfs
        # declarations are checked in HostConfig and active state via mountinfo.
        "Mounts": [{"Type": "bind", "Source": docker_source, "Destination": "/input/source.dump", "RW": False, "Mode": ""}],
    }


def safe_aggregate_profile_fixture():
    segments = [
        {"property_type": property_type, "offer_type": offer_type, "listing_count": 2}
        for property_type in ("APARTMENT", "HOUSE")
        for offer_type in ("SALE", "RENT_DAILY", "RENT_MONTHLY")
    ]
    return {
        "profile_version": "p02-legacy-aggregate-v1", "target_claim": "aggregate only",
        "source_rows": 12, "six_segment_rows": 12,
        "versioned_observation_schema_present": False, "identity_review_schema_present": False,
        "legacy_current_rows_without_immutable_version_lineage": 12,
        "legacy_current_rows_without_immutable_version_lineage_percent": 100.0,
        "segments": segments, "source_currency_and_price_ranges": [],
        "first_date_proxy_counts_by_month": [], "linked_duplicate_group_summary": [],
        "legacy_history_tables": [], "parse_status_counts": [], "exclusion_reason_counts": [],
        "identity_review_status": "NOT_AVAILABLE_IN_LEGACY_SCHEMA", "privacy": "aggregate",
    }


class LegacyAuditSafetyTests(unittest.TestCase):
    def test_run_without_grant_stops_before_docker(self):
        stderr = io.StringIO()
        with mock.patch.object(audit, "docker", side_effect=AssertionError("Docker must not be called")):
            with contextlib.redirect_stderr(stderr):
                result = audit.main(["--run"])
        self.assertEqual(result, 2)
        self.assertIn("requires the exact Coordinator grant", stderr.getvalue())

    def test_preflight_is_local_only_and_explicitly_not_runtime(self):
        stdout = io.StringIO()
        with mock.patch.object(audit, "docker", side_effect=AssertionError("preflight must not call Docker")):
            with contextlib.redirect_stdout(stdout):
                result = audit.preflight()
        payload = json.loads(stdout.getvalue())
        self.assertEqual(result, 0)
        self.assertEqual(payload["status"], "READY_FOR_ISOLATION_REVIEW_ONLY")
        self.assertFalse(payload["runtime_started"])
        self.assertFalse(payload["container_created"])

    def test_grant_is_bound_to_contract_and_source(self):
        review = "docs/governance-reviews/p02-snapshot-safety-review.md"
        owner = "docs/decisions/2026-11-04-p02-legacy-audit.md"
        review_path = audit.ROOT / review
        owner_path = audit.ROOT / owner
        contract = {
            "input": {"sha256": "a" * 64, "bytes": 524134159},
            "authorization_basis": {"owner_decision_path": owner, "owner_decision_sha256": "2" * 64},
            "runtime": {"image_id": "sha256:" + "b" * 64,
                        "resource_caps": {"memory": "16g", "memory_swap": "16g", "cpus": 2.0}},
        }
        contract_hash = "c" * 64
        runner_hash = "d" * 64
        sql_hash = "e" * 64
        grant = {
            "run_token": "f" * 24,
            "status": "AUTHORIZED",
            "verdict": "APPROVE",
            "runtime_authorized": True,
            "action": "restore-and-aggregate-profile-once",
            "grant_id": "P02-legacy-" + "f" * 24,
            "issued_by_coordinator": "coordinator-chat",
            "issued_at_utc": datetime.now(timezone.utc).isoformat(),
            "expires_at_utc": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
            "independent_review_verdict": "APPROVE",
            "independent_reviewer_id": "fresh-reviewer",
            "contract_sha256": contract_hash,
            "runner_sha256": runner_hash,
            "profile_sql_sha256": sql_hash,
            "input_sha256": contract["input"]["sha256"],
            "input_bytes": contract["input"]["bytes"],
            "image_id": contract["runtime"]["image_id"],
            "resource_caps": contract["runtime"]["resource_caps"],
            "independent_review_path": review,
            "independent_review_sha256": "1" * 64,
            "owner_authorization_path": owner,
            "owner_authorization_sha256": "2" * 64,
        }
        with mock.patch.object(audit, "repo_path", side_effect=lambda value: audit.ROOT / value), \
                mock.patch.object(audit, "sha256_file", side_effect=lambda path: {
                    review_path: "1" * 64, owner_path: "2" * 64
                }[Path(path)]):
            self.assertEqual(audit.verify_grant(grant, contract, contract_hash, runner_hash, sql_hash), "f" * 24)
            grant["input_sha256"] = "0" * 64
            with self.assertRaises(audit.AuditError):
                audit.verify_grant(grant, contract, contract_hash, runner_hash, sql_hash)

    def test_create_contract_has_no_egress_ports_or_writable_host_data(self):
        contract = audit.read_json(audit.CONTRACT_PATH)
        args = audit.create_args(contract, "f" * 24, "c" * 64)
        self.assertIn("none", args)
        self.assertEqual(args[args.index("--network") + 1], "none")
        self.assertNotIn("--publish", args)
        self.assertNotIn("-p", args)
        mounts = [value for value in args if value.startswith("type=bind,")]
        self.assertEqual(len(mounts), 1)
        self.assertTrue(mounts[0].endswith(",readonly"))
        self.assertIn("--read-only", args)
        self.assertIn("--cap-drop", args)
        self.assertNotIn(".env", " ".join(args))
        self.assertNotIn("host", args)
        self.assertEqual(args[args.index("--memory") + 1], str(contract["runtime"]["resource_caps"]["memory_bytes"]))
        self.assertEqual(args[args.index("--memory-swap") + 1], str(contract["runtime"]["resource_caps"]["memory_bytes"]))
        tmpfs_values = [args[i + 1] for i, value in enumerate(args[:-1]) if value == "--tmpfs"]
        self.assertEqual(len(tmpfs_values), 3)
        self.assertTrue(all(audit.tmpfs_size_bytes(value.split(":", 1)[1]) is not None for value in tmpfs_values))
        self.assertTrue(all("(" not in value and "about" not in value for value in tmpfs_values))

    def test_actual_contract_capacity_values_and_headroom_are_consistent(self):
        contract = audit.read_json(audit.CONTRACT_PATH)
        caps = contract["runtime"]["resource_caps"]
        gib = 1024 ** 3
        self.assertEqual(caps["memory_bytes"], 12 * gib)
        self.assertEqual(caps["memory_swap_bytes"], caps["memory_bytes"])
        self.assertEqual(caps["pgdata_tmpfs_bytes"], 10 * gib)
        self.assertEqual(caps["minimum_engine_memory_bytes"], 14 * gib)
        ancillary = caps["tmp_tmpfs_bytes"] + caps["socket_tmpfs_bytes"] + caps["shm_bytes"]
        self.assertEqual(ancillary, 872415232)
        self.assertEqual(caps["memory_bytes"] - caps["pgdata_tmpfs_bytes"] - ancillary, 1275068416)
        self.assertGreater(caps["pgdata_tmpfs_bytes"], caps["source_database_bytes"])
        self.assertEqual(caps["pgdata_tmpfs_bytes"] - caps["source_database_bytes"], 3311978829)

    def test_runtime_postgres_memory_settings_and_sql_override_match_actual_contract(self):
        contract = audit.read_json(audit.CONTRACT_PATH)
        caps = contract["runtime"]["resource_caps"]
        args = audit.create_args(contract, "f" * 24, "c" * 64)
        image_index = args.index(contract["runtime"]["image_id"])
        runtime_command = args[image_index + 1:]
        settings = dict(
            runtime_command[index + 1].split("=", 1)
            for index, value in enumerate(runtime_command[:-1]) if value == "-c"
        )
        self.assertEqual(settings["shared_buffers"], caps["postgres_shared_buffers"])
        self.assertEqual(settings["work_mem"], caps["postgres_work_mem"])
        self.assertEqual(settings["maintenance_work_mem"], caps["postgres_maintenance_work_mem"])
        sql = audit.SQL_PATH.read_text(encoding="utf-8")
        overrides = re.findall(r"(?im)^\s*SET\s+LOCAL\s+work_mem\s*=\s*'([^']+)'\s*;", sql)
        self.assertEqual(overrides, [caps["postgres_work_mem"]])
        self.assertNotRegex(sql, r"(?i)work_mem\s*=\s*'64MB'")

    def test_docker_cli_is_pinned_to_local_named_pipe_even_with_remote_environment(self):
        class FakeProcess:
            def __init__(self, command, **kwargs):
                self.command = command
                self.stdout = io.BytesIO(b"")
                self.stdin = None
                self.returncode = 0
            def poll(self): return self.returncode
            def wait(self, timeout=None): return self.returncode
            def kill(self): self.returncode = -9
        with mock.patch.dict(os.environ, {"DOCKER_HOST": "tcp://untrusted.example:2375"}), \
                mock.patch.object(audit.subprocess, "Popen", side_effect=FakeProcess) as popen:
            audit.docker(["info", "--format", "{{.OSType}}"])
        command = popen.call_args.args[0]
        self.assertEqual(command[:3], ["docker", "--host", "npipe:////./pipe/dockerDesktopLinuxEngine"])
        self.assertIn("info", command)

    def test_pinned_image_metadata_contract_uses_digest_platform_and_entrypoint(self):
        contract = audit.read_json(audit.CONTRACT_PATH)
        image_id = contract["runtime"]["image_id"]
        image = f"{image_id}|{contract['runtime']['image_created_utc']}|{contract['runtime']['image_platform']}|{contract['runtime']['image_repo_digest']}|{json.dumps(['docker-entrypoint.sh'])}|{json.dumps(['postgres'])}".encode()
        engine = b"linux|x86_64|16675676160"
        results = [
            type("Completed", (), {"returncode": 0, "stdout": image, "stderr": b""})(),
            type("Completed", (), {"returncode": 0, "stdout": engine, "stderr": b""})(),
        ]
        self.assertEqual(contract["runtime"]["image_platform"], "linux/amd64")
        with mock.patch.object(audit, "docker", side_effect=results):
            image_info, engine_info = audit.docker_metadata(contract)
        self.assertEqual(image_info["id"], image_id)
        self.assertEqual(image_info["entrypoint"], ["docker-entrypoint.sh"])
        self.assertEqual(engine_info["memory_bytes"], 16675676160)
        below_minimum = b"linux|x86_64|15032385535"
        results[1] = type("Completed", (), {"returncode": 0, "stdout": below_minimum, "stderr": b""})()
        with mock.patch.object(audit, "docker", side_effect=results):
            with self.assertRaisesRegex(audit.AuditError, "below the reviewed minimum"):
                audit.docker_metadata(contract)

    def test_actual_contract_startup_inspection_accepts_exact_isolation_mounts(self):
        contract = audit.read_json(audit.CONTRACT_PATH)
        token = "f" * 24
        contract_hash = "c" * 64
        container_id = "1" * 64
        fake = inspect_info_fixture(contract, token, contract_hash, container_id)
        result = type("Completed", (), {"returncode": 0, "stdout": json.dumps(fake).encode(), "stderr": b""})()
        with mock.patch.object(audit, "docker", return_value=result):
            self.assertEqual(audit.inspect_owned(container_id, token, contract, contract_hash), fake)

    def test_startup_inspection_accepts_one_bind_or_complete_materialized_tmpfs_set(self):
        contract = audit.read_json(audit.CONTRACT_PATH)
        token, contract_hash, container_id = "f" * 24, "c" * 64, "1" * 64
        fake = inspect_info_fixture(contract, token, contract_hash, container_id)
        fake["Mounts"].extend([{"Type": "tmpfs", "Destination": dest, "RW": True} for dest in (
            "/var/lib/postgresql/data", "/var/run/postgresql", "/tmp")])
        result = type("Completed", (), {"returncode": 0, "stdout": json.dumps(fake).encode(), "stderr": b""})()
        with mock.patch.object(audit, "docker", return_value=result):
            self.assertEqual(audit.inspect_owned(container_id, token, contract, contract_hash), fake)

    def test_startup_inspection_rejects_partial_or_duplicate_materialized_tmpfs(self):
        contract = audit.read_json(audit.CONTRACT_PATH)
        token, contract_hash, container_id = "f" * 24, "c" * 64, "1" * 64
        fake = inspect_info_fixture(contract, token, contract_hash, container_id)
        fake["Mounts"].append({"Type": "tmpfs", "Destination": "/tmp", "RW": True})
        result = type("Completed", (), {"returncode": 0, "stdout": json.dumps(fake).encode(), "stderr": b""})()
        with mock.patch.object(audit, "docker", return_value=result):
            with self.assertRaises(audit.IsolationMismatch) as raised:
                audit.inspect_owned(container_id, token, contract, contract_hash)
        self.assertIn({"field": "mount.materialization_shape", "expected": True, "actual": False},
                      raised.exception.diagnostics)

    def test_capability_normalization_accepts_only_known_cap_prefix(self):
        allowed = {"CHOWN", "DAC_OVERRIDE", "FOWNER", "SETGID", "SETUID"}
        for value, expected in (("CHOWN", "CHOWN"), ("CAP_CHOWN", "CHOWN"),
                                ("CAP_UNKNOWN", "OTHER"), ("cap_CHOWN", "OTHER"),
                                ("OTHER_CHOWN", "OTHER"), (None, "OTHER")):
            with self.subTest(value=value):
                self.assertEqual(audit.normalize_capability(value, allowed), expected)

    def test_effective_mountinfo_accepts_exact_readonly_bind_and_bounded_tmpfs(self):
        contract = audit.read_json(audit.CONTRACT_PATH)
        mountinfo = "\n".join([
            "20 1 0:20 / /input/source.dump ro,relatime - 9p host rw",
            "21 1 0:21 / /var/lib/postgresql/data rw,nosuid,noexec,relatime - tmpfs tmpfs rw,size=10737418240",
            "22 1 0:22 / /var/run/postgresql rw,nosuid,noexec,relatime - tmpfs tmpfs rw,size=67108864",
            "23 1 0:23 / /tmp rw,nosuid,noexec,relatime - tmpfs tmpfs rw,size=536870912",
        ])
        self.assertEqual(audit.validate_effective_mountinfo(mountinfo, contract, "/var/run/postgresql"), [])

    def test_effective_mountinfo_reports_safe_failures_without_source_paths(self):
        contract = audit.read_json(audit.CONTRACT_PATH)
        mountinfo = "\n".join([
            "20 1 0:20 / /input/source.dump rw,relatime - 9p host rw",
            "21 1 0:21 / /var/lib/postgresql/data rw,nosuid,relatime - ext4 /dev/sda rw,size=10737418240",
            "22 1 0:22 / /var/run/postgresql rw,nosuid,noexec,relatime - tmpfs tmpfs rw,size=67108864",
            "23 1 0:23 / /tmp rw,nosuid,noexec,relatime - tmpfs tmpfs rw,size=536870912",
        ])
        failures = audit.validate_effective_mountinfo(mountinfo, contract, "/var/run/postgresql")
        fields = {failure["field"] for failure in failures}
        self.assertIn("effective_mount.source_readonly", fields)
        self.assertIn("effective_mount.pgdata.type", fields)
        self.assertIn("effective_mount.pgdata.noexec", fields)
        encoded = json.dumps(failures)
        self.assertNotIn("/dev/sda", encoded)
        self.assertNotIn("/input/source.dump", encoded)

    def test_effective_mount_check_resolves_canonical_socket_and_reads_bounded_mountinfo(self):
        contract = audit.read_json(audit.CONTRACT_PATH)
        container_id = "1" * 64
        text = "\n".join([
            "20 1 0:20 / /input/source.dump ro,relatime - 9p host rw",
            "21 1 0:21 / /var/lib/postgresql/data rw,nosuid,noexec,relatime - tmpfs tmpfs rw,size=10737418240",
            "22 1 0:22 / /run/postgresql rw,nosuid,noexec,relatime - tmpfs tmpfs rw,size=67108864",
            "23 1 0:23 / /tmp rw,nosuid,noexec,relatime - tmpfs tmpfs rw,size=536870912",
        ])
        results = [
            type("Completed", (), {"returncode": 0, "stdout": b"/run/postgresql\n", "stderr": b""})(),
            type("Completed", (), {"returncode": 0, "stdout": text.encode(), "stderr": b""})(),
        ]
        with mock.patch.object(audit, "docker", side_effect=results) as docker:
            audit.inspect_effective_mounts(container_id, contract)
        calls = [call.args[0] for call in docker.call_args_list]
        self.assertEqual(calls, [
            ["exec", container_id, "readlink", "-f", "/var/run/postgresql"],
            ["exec", container_id, "cat", "/proc/self/mountinfo"],
        ])
        self.assertLessEqual(docker.call_args_list[0].kwargs["stdout_limit_bytes"], 4096)
        self.assertLessEqual(docker.call_args_list[1].kwargs["stdout_limit_bytes"], 64 * 1024)

    def test_socket_resolver_accepts_only_the_two_exact_canonical_paths(self):
        container_id = "1" * 64
        for target in ("/var/run/postgresql", "/run/postgresql"):
            result = type("Completed", (), {"returncode": 0, "stdout": (target + "\n").encode(), "stderr": b""})()
            with self.subTest(target=target), mock.patch.object(audit, "docker", return_value=result):
                self.assertEqual(audit.resolve_socket_mount_target(container_id), target)

    def test_socket_resolver_rejects_unknown_path_without_echoing_it(self):
        result = type("Completed", (), {"returncode": 0, "stdout": b"/tmp/unexpected\n", "stderr": b""})()
        with mock.patch.object(audit, "docker", return_value=result):
            with self.assertRaises(audit.IsolationMismatch) as raised:
                audit.resolve_socket_mount_target("1" * 64)
        self.assertEqual(raised.exception.diagnostics, [{
            "field": "effective_mount.socket_target",
            "expected": ["/run/postgresql", "/var/run/postgresql"],
            "actual": "OTHER",
        }])
        self.assertNotIn("/tmp/unexpected", json.dumps(raised.exception.diagnostics))

    def test_socket_resolver_fails_closed_if_readlink_cannot_resolve(self):
        result = type("Completed", (), {"returncode": 1, "stdout": b"", "stderr": b"raw-error"})()
        with mock.patch.object(audit, "docker", return_value=result):
            with self.assertRaises(audit.IsolationMismatch) as raised:
                audit.resolve_socket_mount_target("1" * 64)
        self.assertEqual(raised.exception.diagnostics, [{
            "field": "effective_mount.socket_target",
            "expected": ["/run/postgresql", "/var/run/postgresql"],
            "actual": "UNRESOLVED",
        }])
        self.assertNotIn("raw-error", json.dumps(raised.exception.diagnostics))

    def test_mountinfo_rejects_shadowed_socket_alias_mounts(self):
        contract = audit.read_json(audit.CONTRACT_PATH)
        mountinfo = "\n".join([
            "20 1 0:20 / /input/source.dump ro,relatime - 9p host rw",
            "21 1 0:21 / /var/lib/postgresql/data rw,nosuid,noexec,relatime - tmpfs tmpfs rw,size=10737418240",
            "22 1 0:22 / /run/postgresql rw,nosuid,noexec,relatime - tmpfs tmpfs rw,size=67108864",
            "23 1 0:23 / /var/run/postgresql rw,nosuid,noexec,relatime - tmpfs tmpfs rw,size=67108864",
            "24 1 0:24 / /tmp rw,nosuid,noexec,relatime - tmpfs tmpfs rw,size=536870912",
        ])
        failures = audit.validate_effective_mountinfo(mountinfo, contract, "/run/postgresql")
        self.assertIn({"field": "effective_mount.socket_alias_count", "expected": 1, "actual": 2}, failures)

    def test_mountinfo_rejects_socket_mount_on_unresolved_alias(self):
        contract = audit.read_json(audit.CONTRACT_PATH)
        mountinfo = "\n".join([
            "20 1 0:20 / /input/source.dump ro,relatime - 9p host rw",
            "21 1 0:21 / /var/lib/postgresql/data rw,nosuid,noexec,relatime - tmpfs tmpfs rw,size=10737418240",
            "22 1 0:22 / /var/run/postgresql rw,nosuid,noexec,relatime - tmpfs tmpfs rw,size=67108864",
            "23 1 0:23 / /tmp rw,nosuid,noexec,relatime - tmpfs tmpfs rw,size=536870912",
        ])
        failures = audit.validate_effective_mountinfo(mountinfo, contract, "/run/postgresql")
        self.assertIn({"field": "effective_mount.socket_target_matches_resolution", "expected": True, "actual": False}, failures)

    def test_host_mount_declaration_requires_exact_readonly_source(self):
        contract = audit.read_json(audit.CONTRACT_PATH)
        token, contract_hash, container_id = "f" * 24, "c" * 64, "1" * 64
        fake = inspect_info_fixture(contract, token, contract_hash, container_id)
        fake["HostConfig"]["Mounts"][0]["ReadOnly"] = False
        result = type("Completed", (), {"returncode": 0, "stdout": json.dumps(fake).encode(), "stderr": b""})()
        with mock.patch.object(audit, "docker", return_value=result):
            with self.assertRaises(audit.IsolationMismatch) as raised:
                audit.inspect_owned(container_id, token, contract, contract_hash)
        self.assertIn({"field": "host.bind_mount_spec", "expected": True, "actual": False}, raised.exception.diagnostics)
        self.assertIn({"field": "host.bind_readonly", "expected": True, "actual": False}, raised.exception.diagnostics)

    def test_host_mount_declaration_rejects_unreviewed_options(self):
        contract = audit.read_json(audit.CONTRACT_PATH)
        token, contract_hash, container_id = "f" * 24, "c" * 64, "1" * 64
        fake = inspect_info_fixture(contract, token, contract_hash, container_id)
        fake["HostConfig"]["Mounts"][0]["Propagation"] = "shared"
        result = type("Completed", (), {"returncode": 0, "stdout": json.dumps(fake).encode(), "stderr": b""})()
        with mock.patch.object(audit, "docker", return_value=result):
            with self.assertRaises(audit.IsolationMismatch) as raised:
                audit.inspect_owned(container_id, token, contract, contract_hash)
        self.assertIn({"field": "host.mount_spec_fields", "expected": True, "actual": False},
                      raised.exception.diagnostics)

    def test_prestart_inspection_rejects_wrong_archive_path_not_just_basename(self):
        contract = audit.read_json(audit.CONTRACT_PATH)
        token, contract_hash, container_id = "f" * 24, "c" * 64, "1" * 64
        wrong_source = "/run/desktop/mnt/host/z/untrusted/runtime/backups/" + Path(contract["input"]["path"]).name
        good = inspect_info_fixture(contract, token, contract_hash, container_id, source=wrong_source)
        result = type("Completed", (), {"returncode": 0, "stdout": json.dumps(good).encode(), "stderr": b""})()
        with mock.patch.object(audit, "docker", return_value=result):
            with self.assertRaises(audit.IsolationMismatch) as raised:
                audit.inspect_owned(container_id, token, contract, contract_hash)
        self.assertIn({"field": "mount.source_matches_pinned_input", "expected": True, "actual": False},
                      raised.exception.diagnostics)
        encoded = json.dumps(raised.exception.diagnostics)
        self.assertNotIn("/run/desktop", encoded)
        self.assertNotIn(Path(contract["input"]["path"]).name, encoded)

    def test_prestart_isolation_diagnostics_are_field_level_and_allowlisted(self):
        contract = audit.read_json(audit.CONTRACT_PATH)
        token, contract_hash, container_id = "f" * 24, "c" * 64, "1" * 64
        fake = inspect_info_fixture(contract, token, contract_hash, container_id)
        fake["HostConfig"]["NetworkMode"] = "sensitive-unexpected-runtime-value"
        fake["HostConfig"]["Memory"] += 1
        result = type("Completed", (), {"returncode": 0, "stdout": json.dumps(fake).encode(), "stderr": b""})()
        with mock.patch.object(audit, "docker", return_value=result):
            with self.assertRaises(audit.IsolationMismatch) as raised:
                audit.inspect_owned(container_id, token, contract, contract_hash)
        diagnostics = raised.exception.diagnostics
        self.assertIn({"field": "host.network_mode", "expected": "none", "actual": "OTHER"}, diagnostics)
        self.assertIn({"field": "host.Memory", "expected": contract["runtime"]["resource_caps"]["memory_bytes"],
                       "actual": contract["runtime"]["resource_caps"]["memory_bytes"] + 1}, diagnostics)
        encoded = json.dumps(diagnostics)
        self.assertNotIn("sensitive-unexpected-runtime-value", encoded)
        self.assertNotIn("PGDATA", encoded)
        self.assertNotIn("POSTGRES_DB", encoded)
        self.assertNotIn("/var/lib/postgresql", encoded)

    def test_forbidden_environment_diagnostic_does_not_emit_value(self):
        contract = audit.read_json(audit.CONTRACT_PATH)
        token, contract_hash, container_id = "f" * 24, "c" * 64, "1" * 64
        fake = inspect_info_fixture(contract, token, contract_hash, container_id)
        fake["Config"]["Env"].append("DATABASE_URL=secret-value-must-not-appear")
        result = type("Completed", (), {"returncode": 0, "stdout": json.dumps(fake).encode(), "stderr": b""})()
        with mock.patch.object(audit, "docker", return_value=result):
            with self.assertRaises(audit.IsolationMismatch) as raised:
                audit.inspect_owned(container_id, token, contract, contract_hash)
        self.assertIn({"field": "environment.contains_forbidden_credentials_or_endpoints",
                       "expected": False, "actual": True}, raised.exception.diagnostics)
        self.assertNotIn("secret-value-must-not-appear", json.dumps(raised.exception.diagnostics))

    def test_stdout_capture_kills_child_at_configured_limit(self):
        class FakeProcess:
            def __init__(self, command, **kwargs):
                self.stdout = io.BytesIO(b"x" * 1000)
                self.stdin = None
                self.returncode = None
            def poll(self): return self.returncode
            def wait(self, timeout=None):
                if self.returncode is None: raise audit.subprocess.TimeoutExpired("docker", timeout)
                return self.returncode
            def kill(self): self.returncode = -9
        with mock.patch.object(audit.subprocess, "Popen", side_effect=FakeProcess):
            with self.assertRaisesRegex(audit.AuditError, "stdout exceeded its capture limit"):
                audit.docker(["exec", "psql"], stdout_limit_bytes=64)

    def test_docker_command_timeout_kills_child_and_returns_safe_failure(self):
        class FakeProcess:
            def __init__(self, command, **kwargs):
                self.stdout = io.BytesIO(b"")
                self.stdin = None
                self.returncode = None
            def poll(self): return self.returncode
            def wait(self, timeout=None):
                if self.returncode is None: raise audit.subprocess.TimeoutExpired("docker", timeout)
                return self.returncode
            def kill(self): self.returncode = -9
        with mock.patch.object(audit.subprocess, "Popen", side_effect=FakeProcess):
            with self.assertRaisesRegex(audit.AuditError, "wall-time limit"):
                audit.docker(["create"], timeout=0.01)

    def test_total_wall_deadline_and_persistent_artifact_budgets_are_enforced(self):
        self.assertLessEqual(audit.bounded_timeout(time.monotonic() + 0.02, 60), 0.02)
        with self.assertRaisesRegex(audit.AuditError, "total runtime budget exhausted"):
            audit.bounded_timeout(time.monotonic() - 1, 60)
        with tempfile.TemporaryDirectory(dir=audit.ROOT / "scripts" / "tests") as temporary:
            run_dir = Path(temporary)
            audit.write_run_json(run_dir / "first.json", {"x": "a" * 1000}, run_dir, 25_000)
            audit.write_run_json(run_dir / "second.json", {"x": "b" * 4000}, run_dir, 25_000)
            with self.assertRaisesRegex(audit.AuditError, "persistent run evidence"):
                audit.write_run_json(run_dir / "profile.json", {"x": "c" * 5000}, run_dir, 25_000)
            audit.write_run_json(run_dir / "execution-result.json", {"status": "bounded final receipt"}, run_dir, 25_000)

    def test_ambiguous_create_recovery_discovers_only_exact_token_labels(self):
        contract = audit.read_json(audit.CONTRACT_PATH)
        token, contract_hash, container_id = "f" * 24, "c" * 64, "1" * 64
        attempt = {"container_name": f"p02legacy-{token}"}
        labels = audit.container_labels(token, contract_hash, contract["input"]["sha256"])
        identity = {"Id": container_id, "Image": contract["runtime"]["image_id"], "Name": f"/p02legacy-{token}",
                    "Config": {"Labels": labels}}
        results = [
            type("Completed", (), {"returncode": 0, "stdout": (container_id + "\n").encode(), "stderr": b""})(),
            type("Completed", (), {"returncode": 0, "stdout": json.dumps(identity).encode(), "stderr": b""})(),
        ]
        with mock.patch.object(audit, "docker", side_effect=results) as docker:
            self.assertEqual(audit.discover_attempt_container(token, contract, contract_hash, attempt), container_id)
        self.assertEqual(docker.call_count, 2)

    def test_ambiguous_create_recovery_refuses_multiple_candidates(self):
        contract = audit.read_json(audit.CONTRACT_PATH)
        token, contract_hash = "f" * 24, "c" * 64
        result = type("Completed", (), {"returncode": 0, "stdout": ("1" * 64 + "\n" + "2" * 64).encode(), "stderr": b""})()
        with mock.patch.object(audit, "docker", return_value=result):
            with self.assertRaisesRegex(audit.AuditError, "ambiguous"):
                audit.discover_attempt_container(token, contract, contract_hash, {"container_name": f"p02legacy-{token}"})

    def test_recovery_cli_requires_consumed_grant_receipt_and_removes_exact_match(self):
        contract = audit.read_json(audit.CONTRACT_PATH)
        token, contract_hash, container_id = "f" * 24, "c" * 64, "1" * 64
        grant_path = audit.ROOT / "docs/evidence/p02/legacy-audit/execution-grant.template.json"
        labels = audit.container_labels(token, contract_hash, contract["input"]["sha256"])
        attempt = {
            "run_token": token, "grant_sha256": "a" * 64, "contract_sha256": contract_hash,
            "input_sha256": contract["input"]["sha256"], "container_name": f"p02legacy-{token}",
            "ownership_labels": labels,
        }
        used = {"run_token": token, "grant_sha256": "a" * 64}
        identity = {"Id": container_id, "Image": contract["runtime"]["image_id"],
                    "Name": f"/p02legacy-{token}", "Config": {"Labels": labels}}
        results = [
            type("Completed", (), {"returncode": 0, "stdout": (container_id + "\n").encode(), "stderr": b""})(),
            type("Completed", (), {"returncode": 0, "stdout": json.dumps(identity).encode(), "stderr": b""})(),
            type("Completed", (), {"returncode": 0, "stdout": json.dumps(identity).encode(), "stderr": b""})(),
            type("Completed", (), {"returncode": 0, "stdout": b"", "stderr": b""})(),
        ]
        with tempfile.TemporaryDirectory(dir=audit.ROOT / "scripts" / "tests") as temporary:
            run_dir = Path(temporary)
            with mock.patch.object(audit, "load_contract", return_value=(contract, contract_hash)), \
                    mock.patch.object(audit, "verify_input", return_value={"sha256": contract["input"]["sha256"]}), \
                    mock.patch.object(audit, "checked_repo_file", return_value=grant_path), \
                    mock.patch.object(audit, "verify_grant", return_value=token), \
                    mock.patch.object(audit, "sha256_file", return_value="a" * 64), \
                    mock.patch.object(audit, "repo_path", return_value=run_dir), \
                    mock.patch.object(audit, "read_json", side_effect=[{}, used, attempt]), \
                    mock.patch.object(audit, "docker", side_effect=results) as docker:
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(audit.recover_create_attempt(grant_path, token), 0)
            self.assertEqual(docker.call_args.args[0][:3], ["rm", "--force", container_id])
            self.assertEqual(json.loads((run_dir / "cleanup-result.json").read_text(encoding="utf-8"))["status"],
                             "EXACT_OWNED_CONTAINER_REMOVED_AFTER_CREATE_RECOVERY")

    def test_run_writes_create_receipt_before_ambiguous_create_and_preserves_recovery_state(self):
        contract = audit.read_json(audit.CONTRACT_PATH)
        token, contract_hash = "f" * 24, "c" * 64
        grant_path = audit.ROOT / "docs/evidence/p02/legacy-audit/execution-grant.template.json"
        with tempfile.TemporaryDirectory(dir=audit.ROOT / "scripts" / "tests") as temporary:
            audit_dir = Path(temporary) / "legacy-audit"
            audit_dir.mkdir()
            expected_attempt = audit_dir / "runs" / token / "create-attempt.json"
            def fake_docker(args, **kwargs):
                if args[0] == "create":
                    self.assertTrue(expected_attempt.is_file(), "attempt receipt must exist before docker create")
                    raise audit.AuditError("mock CLI timeout")
                if args[0] == "ps":
                    return type("Completed", (), {"returncode": 0, "stdout": b"", "stderr": b""})()
                raise AssertionError(f"unexpected Docker command in mock: {args[0]}")
            with mock.patch.object(audit, "load_contract", return_value=(contract, contract_hash)), \
                    mock.patch.object(audit, "verify_input", return_value={"sha256": contract["input"]["sha256"]}), \
                    mock.patch.object(audit, "checked_repo_file", return_value=grant_path), \
                    mock.patch.object(audit, "verify_grant", return_value=token), \
                    mock.patch.object(audit, "docker_metadata", return_value=({"id": contract["runtime"]["image_id"]}, {"os": "linux"})), \
                    mock.patch.object(audit, "repo_path", return_value=audit_dir), \
                    mock.patch.object(audit, "create_args", return_value=["create", "mock"]), \
                    mock.patch.object(audit, "docker", side_effect=fake_docker), \
                    mock.patch.object(audit.time, "sleep"):
                with self.assertRaisesRegex(audit.AuditError, "create outcome is ambiguous"):
                    audit.run_audit(grant_path)
            attempt = json.loads(expected_attempt.read_text(encoding="utf-8"))
            execution = json.loads((expected_attempt.parent / "execution-result.json").read_text(encoding="utf-8"))
            self.assertEqual(attempt["status"], "AMBIGUOUS_CREATE_NO_MATCH_FOUND")
            self.assertEqual(attempt["ownership_labels"]["org.openai.codex.p02.run-token"], token)
            self.assertEqual(execution["status"], "AMBIGUOUS_CREATE_RECOVERY_AVAILABLE")
            self.assertFalse(execution["cleanup_completed"])

    def test_mocked_full_run_uses_frozen_contract_through_cleanup(self):
        # load_contract() and verify_input() remain real: this exercises the current
        # frozen pins and nested resource_caps from the actual repository contract.
        contract = audit.read_json(audit.CONTRACT_PATH)
        caps = contract["runtime"]["resource_caps"]
        self.assertNotIn("startup_timeout_seconds", contract["runtime"])
        self.assertEqual(caps["startup_timeout_seconds"], 120)
        self.assertEqual(caps["restore_timeout_seconds"], 2700)
        self.assertEqual(caps["profile_timeout_seconds"], 2700)
        token = "e" * 24
        container_id = "2" * 64
        grant_path = audit.ROOT / "docs/evidence/p02/legacy-audit/execution-grant.template.json"
        info = inspect_info_fixture(contract, token, audit.sha256_file(audit.CONTRACT_PATH), container_id)
        profile_bytes = json.dumps(safe_aggregate_profile_fixture()).encode("utf-8")
        mountinfo = "\n".join([
            "20 1 0:20 / /input/source.dump ro,relatime - 9p host rw",
            "21 1 0:21 / /var/lib/postgresql/data rw,nosuid,noexec,relatime - tmpfs tmpfs rw,size=10737418240",
            "22 1 0:22 / /run/postgresql rw,nosuid,noexec,relatime - tmpfs tmpfs rw,size=67108864",
            "23 1 0:23 / /tmp rw,nosuid,noexec,relatime - tmpfs tmpfs rw,size=536870912",
        ]).encode("utf-8")
        calls = []

        def fake_docker(args, **kwargs):
            calls.append((list(args), dict(kwargs)))
            if args[0] == "create":
                return type("Completed", (), {"returncode": 0, "stdout": (container_id + "\n").encode(), "stderr": b""})()
            if args[0] == "inspect":
                return type("Completed", (), {"returncode": 0, "stdout": json.dumps(info).encode(), "stderr": b""})()
            if args[0] == "start":
                return type("Completed", (), {"returncode": 0, "stdout": b"", "stderr": b""})()
            if args[0] == "exec" and len(args) > 2 and args[2] == "pg_isready":
                return type("Completed", (), {"returncode": 0, "stdout": b"", "stderr": b""})()
            if args[0] == "exec" and "readlink" in args:
                return type("Completed", (), {"returncode": 0, "stdout": b"/run/postgresql\n", "stderr": b""})()
            if args[0] == "exec" and args[-1] == "/proc/self/mountinfo":
                return type("Completed", (), {"returncode": 0, "stdout": mountinfo, "stderr": b""})()
            if args[0] == "exec" and "pg_restore" in args:
                return type("Completed", (), {"returncode": 0, "stdout": b"", "stderr": b""})()
            if args[0] == "exec" and "psql" in args:
                return type("Completed", (), {"returncode": 0, "stdout": profile_bytes, "stderr": b""})()
            if args[:2] == ["rm", "--force"]:
                return type("Completed", (), {"returncode": 0, "stdout": b"", "stderr": b""})()
            raise AssertionError("unexpected mocked Docker command")

        with tempfile.TemporaryDirectory(dir=audit.ROOT / "scripts" / "tests") as temporary:
            audit_dir = Path(temporary) / "legacy-audit"
            audit_dir.mkdir()
            real_repo_path = audit.repo_path

            def isolated_repo_path(relative):
                if relative == "docs/evidence/p02/legacy-audit":
                    return audit_dir
                return real_repo_path(relative)

            with mock.patch.object(audit, "verify_grant", return_value=token), \
                    mock.patch.object(audit, "docker_metadata", return_value=(
                        {"id": contract["runtime"]["image_id"]}, {"os": "linux", "architecture": "x86_64"})), \
                    mock.patch.object(audit, "repo_path", side_effect=isolated_repo_path), \
                    mock.patch.object(audit, "docker", side_effect=fake_docker):
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(audit.run_audit(grant_path), 0)

            execution_path = audit_dir / "runs" / token / "execution-result.json"
            execution = json.loads(execution_path.read_text(encoding="utf-8"))
            saved_profile = json.loads((execution_path.parent / "profile.json").read_text(encoding="utf-8"))
        self.assertEqual(execution["status"], "PROFILED_AND_CLEANED")
        self.assertTrue(execution["cleanup_completed"])
        self.assertEqual([phase["phase"] for phase in execution["phases"]], [
            "start_postgres", "postgres_ready", "verify_effective_mounts", "restore", "aggregate_profile",
        ])
        self.assertEqual(saved_profile, audit.assert_aggregate_only(safe_aggregate_profile_fixture()))
        restore_call = next(kwargs for args, kwargs in calls if "pg_restore" in args)
        profile_call = next(kwargs for args, kwargs in calls if "psql" in args)
        self.assertEqual(restore_call["timeout"], caps["restore_timeout_seconds"])
        self.assertEqual(profile_call["timeout"], caps["profile_timeout_seconds"])
        self.assertEqual(sum(args[:2] == ["rm", "--force"] for args, _ in calls), 1)
        mount_check_index = next(i for i, (args, _) in enumerate(calls) if args[-1] == "/proc/self/mountinfo")
        restore_index = next(i for i, (args, _) in enumerate(calls) if "pg_restore" in args)
        profile_index = next(i for i, (args, _) in enumerate(calls) if "psql" in args)
        cleanup_index = next(i for i, (args, _) in enumerate(calls) if args[:2] == ["rm", "--force"])
        self.assertLess(mount_check_index, restore_index)
        self.assertLess(restore_index, profile_index)
        self.assertLess(profile_index, cleanup_index)

    def test_aggregate_output_rejects_nested_identifiers_and_text_fields(self):
        segments = [
            {"property_type": p, "offer_type": o, "listing_count": 2}
            for p in ("APARTMENT", "HOUSE") for o in ("SALE", "RENT_DAILY", "RENT_MONTHLY")
        ]
        safe = {
            "profile_version": "p02-legacy-aggregate-v1", "target_claim": "aggregate only",
            "source_rows": 12, "six_segment_rows": 12,
            "versioned_observation_schema_present": False, "identity_review_schema_present": False,
            "legacy_current_rows_without_immutable_version_lineage": 12,
            "legacy_current_rows_without_immutable_version_lineage_percent": 100.0,
            "segments": segments, "source_currency_and_price_ranges": [],
            "first_date_proxy_counts_by_month": [], "linked_duplicate_group_summary": [],
            "legacy_history_tables": [], "parse_status_counts": [], "exclusion_reason_counts": [],
            "identity_review_status": "NOT_AVAILABLE_IN_LEGACY_SCHEMA", "privacy": "aggregate",
        }
        self.assertIs(audit.assert_aggregate_only(safe), safe)
        unsafe = dict(safe)
        unsafe["segments"] = [dict(item) for item in segments]
        unsafe["segments"][0]["source_listing_id"] = "x"
        with self.assertRaises(audit.AuditError):
            audit.assert_aggregate_only(unsafe)
        with self.assertRaises(audit.AuditError):
            audit.assert_aggregate_only({"profile_version": "wrong"})

    def test_sql_is_read_only_and_does_not_select_user_text(self):
        sql = audit.SQL_PATH.read_text(encoding="utf-8")
        without_comments = re.sub(r"--[^\n]*", "", sql).lower()
        self.assertIn("begin transaction read only", without_comments)
        self.assertIn("statement_timeout = '45min'", without_comments)
        for word in ("insert", "update", "delete", "truncate", "drop", "alter", "create", "grant", "revoke", "copy"):
            self.assertIsNone(re.search(rf"\b{word}\b", without_comments), word)
        for raw_field in ("p.address_raw", "p.title", "p.description_sanitized", "p.canonical_url", "p.raw_location"):
            self.assertNotIn(raw_field, without_comments)
        self.assertIn("'segments'", without_comments)
        self.assertIn("'exclusion_reason_counts'", without_comments)
        self.assertIn("'legacy_history_tables'", without_comments)

    def test_sql_lexical_syntax_is_balanced_and_statement_terminated(self):
        sql = audit.SQL_PATH.read_text(encoding="utf-8")
        self.assertEqual(sql_lexical_summary(sql), 10)
        self.assertTrue(sql.rstrip().endswith(";"))

    def test_source_database_container_is_never_a_cleanup_target(self):
        contract = {"runtime": {"image_id": "sha256:" + "b" * 64}}
        with mock.patch.object(audit, "docker", side_effect=AssertionError("must reject before Docker")):
            with self.assertRaises(audit.AuditError):
                audit.inspect_owned(audit.SOURCE_CONTAINER_ID, "f" * 24, contract, "c" * 64)

    def test_cleanup_refuses_wrong_ownership_labels_before_remove(self):
        container_id = "1" * 64
        contract = {"runtime": {"image_id": "sha256:" + "b" * 64}, "input": {"path": "archive.dump", "sha256": "a" * 64}}
        fake = {"Id": container_id, "Image": contract["runtime"]["image_id"], "Config": {"Labels": {} }}
        completed = type("Completed", (), {"returncode": 0, "stdout": json.dumps(fake).encode(), "stderr": b""})()
        with mock.patch.object(audit, "docker", return_value=completed) as docker:
            with self.assertRaises(audit.AuditError):
                audit.cleanup_exact(container_id, "f" * 24, contract, "c" * 64)
        self.assertEqual(docker.call_count, 1)
        self.assertIn("inspect", docker.call_args.args[0])

    def test_tmpfs_size_parser_accepts_docker_units_and_bytes(self):
        self.assertEqual(audit.tmpfs_size_bytes("rw,noexec,nosuid,size=14g,mode=0700"), 14 * 1024**3)
        self.assertEqual(audit.tmpfs_size_bytes("rw,size=536870912,mode=1777"), 512 * 1024**2)
        self.assertIsNone(audit.tmpfs_size_bytes("rw,noexec"))


if __name__ == "__main__":
    unittest.main()
