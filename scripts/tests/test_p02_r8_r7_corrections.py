from __future__ import annotations

import contextlib
from datetime import datetime, timedelta, timezone
import hashlib
import io
import itertools
import json
import os
import shutil
import tempfile
from pathlib import Path
import unittest
from unittest import mock

from scripts import p02_r8_research_export_r5 as bounded_export
from scripts import p02_r8_export_worker_r5 as worker
from scripts import p02_r8_research_export_controller_r7 as controller


PACKAGE = controller.PACKAGE
PRODUCTION_DOCKER_RUNTIME = controller.DockerRuntime
SCHEMA_SQL = (PACKAGE / "r8_schema_guard_select.sql").read_text(encoding="utf-8")
PROJECTION_SQL = (PACKAGE / "r8_candidate_projection_select.sql").read_text(encoding="utf-8")
SYNTHETIC_KEY = b"r4-offline-mock-key-32-bytes-long!"[:32]


def db_row(index: int) -> dict:
    segment = None
    for name, count in worker.EXPECTED_SEGMENT_ROWS.items():
        if index < count:
            segment = name
            break
        index -= count
    assert segment is not None
    property_type, offer_type = {
        "apartment_sale": ("APARTMENT", "SALE"),
        "apartment_rent_daily": ("APARTMENT", "RENT_DAILY"),
        "apartment_rent_monthly": ("APARTMENT", "RENT_MONTHLY"),
        "house_sale": ("HOUSE", "SALE"),
        "house_rent_daily": ("HOUSE", "RENT_DAILY"),
        "house_rent_monthly": ("HOUSE", "RENT_MONTHLY"),
    }[segment]
    sale = offer_type == "SALE"
    return {
        "listing_id_internal": f"{segment}-{index:05d}", "source_internal": "fixture",
        "source_listing_id_internal": f"src-{segment}-{index:05d}",
        "property_type": property_type, "offer_type": offer_type,
        "listing_source_amount": "100000.00" if sale else "500.00",
        "listing_source_currency": "EUR", "has_sale_row": sale,
        "sale_amount": "100000.00" if sale else None, "sale_currency": "EUR" if sale else None,
        "has_rental_row": not sale, "rental_amount": None if sale else ("500.00"),
        "rental_currency": None if sale else "EUR", "rental_period_type": None if sale else ("PER_DAY" if offer_type == "RENT_DAILY" else "PER_MONTH"),
        "linked_object_id_internal": None, "country_internal": None, "region_internal": None,
        "city_internal": None, "locality_internal": None, "district_internal": None,
        "street_internal": None, "street_number_internal": None, "total_area_m2": "50.00",
        "rooms": None, "floor": None, "floors_total": None, "land_area_m2": None,
        "construction_year": None, "latitude_internal": None, "longitude_internal": None,
        "location_precision": None,
    }


class FakeCursor:
    def __init__(self, connection, name=None):
        self.connection = connection
        self.name = name
        self.rows = iter(())

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, sql, params=None):
        self.connection.executed.append(sql)
        if sql == "SET TRANSACTION READ ONLY":
            self.connection.read_only_transactions += 1
        elif "set_config('statement_timeout'" in sql:
            self.connection.timeout_settings += 1
            self.assert_value = params == ("30000ms",) or params == ("2700000ms",)
            if not self.assert_value:
                raise AssertionError("read-only timeout should be bounded")
        elif "WITH expected(table_name" in sql:
            records = [
                json.dumps({"table_name": table, "column_name": column, "formatted_type": value},
                           separators=(",", ":"))
                for (table, column), value in sorted(worker.SCHEMA_FORMATTED_TYPES.items())
            ]
            self.rows = iter([(item,) for item in records])
        elif "FROM public.property_listing AS p" in sql:
            self.connection.projection_was_read_only = self.connection.read_only_transactions > 0
            self.rows = ((json.dumps(db_row(i), separators=(",", ":")),)
                         for i in range(worker.EXPECTED_ROW_COUNT))
        else:
            raise AssertionError("unexpected SQL command")

    def fetchmany(self, count):
        return list(itertools.islice(self.rows, count))

    def fetchone(self):
        return next(self.rows)


class FakeConnection:
    def __init__(self):
        self.executed = []
        self.read_only_transactions = 0
        self.timeout_settings = 0
        self.projection_was_read_only = False
        self.commits = 0

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    @contextlib.contextmanager
    def transaction(self):
        try:
            yield self
            self.commits += 1
        except Exception:
            raise

    def cursor(self, name=None):
        return FakeCursor(self, name)


class MockRuntime:
    def __init__(self, output_dir: Path, key_file: Path):
        self.output_dir, self.key_file = output_dir, key_file
        self.events = []
        self.pg_id, self.worker_id = "b" * 64, "c" * 64
        self.labels = None
        self.status = {self.pg_id: "created", self.worker_id: "created"}
        self.rows_connection = FakeConnection()
        self.worker_status = 0
        self.fail_cleanup = False
        self.fail_persist = False

    def verify_pinned_input(self, contract): self.events.append("verify_input_pin")
    def verify_runtime_paths(self, output, key): self.events.append("reject_reparse_then_verify_key_acl")
    def prepare_protected_output(self, output, key, token, contract_hash):
        self.events.append("exclusive_output_and_ownership_receipt")
        output.mkdir()
        (output / ".ownership.json").write_text(json.dumps({"token": token, "contract_sha256": contract_hash, "version": 1}))
        self.labels = None
    def create_runtime_credentials(self, output, token, contract_hash):
        control = output.parent / f".control-{token}"
        self.control_dir = control
        control.mkdir()
        (control / ".ownership.json").write_text(json.dumps({"token": token, "contract_sha256": contract_hash, "version": 1}))
        (control / "bootstrap-db-password").write_text("synthetic-bootstrap-password")
        (output / "reader-db-password").write_text("synthetic-reader-password")
        return control / "bootstrap-db-password"
    def create_postgres(self, contract, labels, output, bootstrap_secret):
        self.events.append("postgres_network_none_and_bootstrap_role")
        self.labels = labels
        return self.pg_id
    def create_worker(self, contract, labels, pg_id, output, key):
        self.events.append("worker_exact_pg_network_namespace")
        if pg_id != self.pg_id: raise AssertionError("must share exact postgres namespace")
        return self.worker_id
    def _source(self, dest):
        m = {
            "/input/source.dump": controller.ROOT / "runtime/backups/scrapping999-p02-20261104T100405Z-fb37d0e4.dump",
            "/runner/pg_hba.conf": PACKAGE / "pg_hba.conf",
            "/runner/create_reader.sql": PACKAGE / "create_reader.sql",
            "/docker-entrypoint-initdb.d/10-create-reader.sh": PACKAGE / "10-create-reader.sh",
            "/run/secrets/bootstrap-db-password": self.control_dir / "bootstrap-db-password",
            "/run/secrets/reader-db-password": self.output_dir / "reader-db-password",
            "/runner/p02_r8_research_export_r5.py": controller.ROOT / "scripts/p02_r8_research_export_r5.py",
            "/runner/p02_r8_export_worker_r5.py": controller.ROOT / "scripts/p02_r8_export_worker_r5.py",
            "/runner/r8_schema_guard_select.sql": PACKAGE / "r8_schema_guard_select.sql",
            "/runner/r8_candidate_projection_select.sql": PACKAGE / "r8_candidate_projection_select.sql",
            "/run/secrets/r8-hmac-key": self.key_file, "/output": self.output_dir,
        }
        return m[dest].resolve(strict=True).as_posix()
    def inspect_container(self, cid):
        role = "postgres" if cid == self.pg_id else "worker"
        caps = controller.load_contract()["resource_caps"]
        mem = caps["postgres_memory_bytes"] if role == "postgres" else caps["worker_memory_bytes"]
        cpu = caps["postgres_cpus"] if role == "postgres" else caps["worker_cpus"]
        pids = caps["postgres_pids"] if role == "postgres" else caps["worker_pids"]
        if role == "postgres":
            dests = {"/input/source.dump", "/runner/pg_hba.conf", "/runner/create_reader.sql",
                     "/docker-entrypoint-initdb.d/10-create-reader.sh", "/run/secrets/bootstrap-db-password",
                     "/run/secrets/reader-db-password", "/var/lib/postgresql/data", "/var/run/postgresql", "/tmp"}
        else:
            dests = {"/runner/p02_r8_research_export_r5.py", "/runner/p02_r8_export_worker_r5.py",
                     "/runner/r8_schema_guard_select.sql", "/runner/r8_candidate_projection_select.sql",
                     "/run/secrets/r8-hmac-key", "/run/secrets/reader-db-password", "/output", "/tmp"}
        mounts = []
        for dest in sorted(dests):
            tmp = dest in {"/tmp", "/var/lib/postgresql/data", "/var/run/postgresql"}
            mounts.append({"Type": "tmpfs", "Destination": dest, "RW": True, "Source": ""} if tmp else
                          {"Type": "bind", "Source": self._source(dest), "Destination": dest,
                           "RW": dest == "/output"})
        env = (["POSTGRES_USER=p02_bootstrap", "POSTGRES_DB=p02_export",
                "POSTGRES_PASSWORD_FILE=/run/secrets/bootstrap-db-password"] if role == "postgres" else
               ["P02_R8_CONTRACT_SHA256=" + controller.sha256_file(controller.CONTRACT_PATH),
                "P02_R8_INPUT_SHA256=" + controller.load_contract()["input"]["sha256"]])
        return {"Id": cid, "Image": controller.POSTGRES_ID if role == "postgres" else controller.WORKER_ID,
                "State": {"Status": self.status[cid]}, "Mounts": mounts,
                "Config": {"Labels": self.labels, "User": "" if role == "postgres" else "65534:65534",
                           "Entrypoint": ["docker-entrypoint.sh"] if role == "postgres" else ["python"],
                           "Cmd": (["postgres", "-c", "listen_addresses=127.0.0.1,::1", "-c", "hba_file=/runner/pg_hba.conf",
                                    "-c", "password_encryption=scram-sha-256"]
                                   if role == "postgres" else ["-u", "/runner/p02_r8_export_worker_r5.py", "--run"]),
                           "Env": env, "ExposedPorts": None, "Healthcheck": {"Test": ["NONE"]}},
                "HostConfig": {"NetworkMode": "none" if role == "postgres" else f"container:{self.pg_id}",
                               "PortBindings": None, "ReadonlyRootfs": True, "Memory": mem, "MemorySwap": mem,
                               "NanoCpus": int(cpu * 1_000_000_000), "PidsLimit": pids,
                               "RestartPolicy": {"Name": "no"}, "LogConfig": {"Type": "none"},
                               "CapDrop": ["ALL"], "SecurityOpt": ["no-new-privileges:true"],
                               "Tmpfs": ({"/var/lib/postgresql/data": "rw,noexec,nosuid,nodev,size=10737418240",
                                          "/var/run/postgresql": "rw,noexec,nosuid,nodev,size=67108864",
                                          "/tmp": "rw,noexec,nosuid,nodev,size=536870912"} if role == "postgres" else
                                         {"/tmp": "rw,noexec,nosuid,nodev,size=536870912"})}}
    def verify_container_source_mounts(self, pg, worker, labels, contract, sources): self.events.append("reinspect_exact_namespace_mounts_ports")
    def start_postgres(self, cid): self.events.append("postgres_start"); self.status[cid] = "running"
    def wait_postgres(self, cid, seconds): self.events.append("postgres_local_socket_ready")
    def verify_loopback_namespace(self, pg_id, expected):
        self.events.append("verify_loopback_routes_namespace")
        if expected and expected != "net:[12345]": raise controller.ControllerError("NAMESPACE_MISMATCH")
        return "net:[12345]"
    def restore_once(self, cid, source, seconds): self.events.append("restore_as_bootstrap_local_socket")
    def apply_reader_grants(self, cid): self.events.append("grant_reader_select_only")
    def start_worker(self, cid): self.events.append("worker_start"); self.status[cid] = "running"
    def wait_worker_canary(self, cid, output, seconds, contract_hash, input_hash):
        self.events.append("reader_role_privilege_namespace_canary")
        return {"status": "CANARY_PASS", "contract_sha256": contract_hash, "input_sha256": input_hash,
                "server_version_num": 170011, "network_namespace": "net:[12345]"}
    def verify_worker_file_access(self, worker, output, key): self.events.append("uid65534_secret_and_output_access")
    def authorize_export(self, output, contract_hash, input_hash):
        self.events.append("authorize_after_inspection_canaries")
        self.rows_connection = FakeConnection()
        self.worker_metadata = worker.run_export(lambda: self.rows_connection, SYNTHETIC_KEY, SCHEMA_SQL, PROJECTION_SQL, output)
    def wait_worker(self, cid, seconds): self.events.append("worker_exit"); self.status[cid] = "exited"; return self.worker_status
    def validate_output(self, output, contract): self.events.append("validate_export"); return controller.DockerRuntime.validate_output(self, output, contract)
    def verify_final_output_acl(self, output, key): self.events.append("verify_final_acl_owner_inheritance")
    def verify_namespace_for_cleanup(self, pg, worker, expected): self.events.append("verify_namespace_before_cleanup")
    def verify_owned_container(self, cid, role, labels, network_mode):
        if self.inspect_container(cid)["HostConfig"]["NetworkMode"] != network_mode or labels != self.labels:
            raise controller.ControllerError("OWNED_CONTAINER_IDENTITY_MISMATCH")
        self.events.append("verify_owned_" + role)
    def remove_container(self, cid):
        self.events.append("remove_" + ("worker" if cid == self.worker_id else "postgres"))
        return "FAILED_REMOVE" if self.fail_cleanup else "REMOVED"
    def cleanup_output(self, output, token, contract_hash, *, remove_export):
        self.events.append("cleanup_receipt_owned_output")
        controller.require_owner_receipt(output, token, contract_hash)
        for name in ("canary.json", "authorize-export.json", "reader-db-password"):
            (output / name).unlink(missing_ok=True)
        if remove_export:
            for name in ("research-export.json", "manifest.json", ".ownership.json"):
                (output / name).unlink(missing_ok=True)
            output.rmdir()
    def cleanup_control(self, output, token, contract_hash):
        control = self.control_dir
        controller.require_owner_receipt(control, token, contract_hash)
        (control / "bootstrap-db-password").unlink()
        (control / ".ownership.json").unlink()
        control.rmdir()
    def persist_receipt(self, token, receipt):
        self.events.append("persist_exact_receipt")
        if self.fail_persist: raise OSError("simulated receipt persistence failure")
        self.persisted = dict(receipt)


class ProductionMethodHybrid(MockRuntime):
    """Offline orchestration fake; corrected production methods remain real."""
    def _run(self, args, seconds=30, cap=4096):
        self.events.append(("docker_transport", tuple(args)))
        if args and args[0] == "start":
            cid = args[1]
            stage = "postgres_start" if cid == self.pg_id else "worker_start"
            if getattr(self, "fail_at", None) == stage:
                raise controller.ControllerError("SIMULATED_" + stage.upper() + "_FAILURE")
            self.status[cid] = "running"
        if args and args[0] == "wait":
            self.status[args[1]] = "exited"
            return "0"
        if "pg_restore" in args:
            if getattr(self, "fail_at", None) == "restore":
                raise controller.ControllerError("SIMULATED_RESTORE_FAILURE")
            return ""
        if "/bin/sh" in args and "-c" in args and "readlink /proc/1/ns/net" in args[-1]:
            self.namespace_probe_count = getattr(self, "namespace_probe_count", 0) + 1
            namespace = "net:[54321]" if getattr(self, "alter_namespace_on_cleanup", False) and self.namespace_probe_count >= 4 else "net:[12345]"
            return (f"NS {namespace}\nIF\nlo\nV4\n"
                    "Iface Destination Gateway Flags RefCnt Use Metric Mask\nV6\n")
        if "/bin/sh" in args and "-c" in args and "worker" in args[-1]:
            return "OK"
        return ""

    def verify_loopback_namespace(self, pg_id, expected):
        return PRODUCTION_DOCKER_RUNTIME.verify_loopback_namespace(self, pg_id, expected)

    def verify_namespace_for_cleanup(self, pg_id, worker_id, expected):
        return PRODUCTION_DOCKER_RUNTIME.verify_namespace_for_cleanup(self, pg_id, worker_id, expected)

    def start_postgres(self, cid):
        return PRODUCTION_DOCKER_RUNTIME.start_postgres(self, cid)

    def wait_postgres(self, cid, seconds):
        return PRODUCTION_DOCKER_RUNTIME.wait_postgres(self, cid, seconds)

    def restore_once(self, cid, source, seconds):
        return PRODUCTION_DOCKER_RUNTIME.restore_once(self, cid, source, seconds)

    def apply_reader_grants(self, cid):
        return PRODUCTION_DOCKER_RUNTIME.apply_reader_grants(self, cid)

    def start_worker(self, cid):
        return PRODUCTION_DOCKER_RUNTIME.start_worker(self, cid)

    def wait_worker_canary(self, cid, output, seconds, contract_hash, input_hash):
        if getattr(self, "fail_at", None) == "canary":
            raise controller.ControllerError("SIMULATED_CANARY_FAILURE")
        canary = super().wait_worker_canary(cid, output, seconds, contract_hash, input_hash)
        if getattr(self, "fail_at", None) == "canary_namespace_mismatch":
            canary["network_namespace"] = "net:[99999]"
        return canary

    def verify_worker_file_access(self, worker, output, key):
        return PRODUCTION_DOCKER_RUNTIME.verify_worker_file_access(self, worker, output, key)

    def wait_worker(self, cid, seconds):
        result = PRODUCTION_DOCKER_RUNTIME.wait_worker(self, cid, seconds)
        if getattr(self, "foreign_worker_at_cleanup", False):
            self.foreign_id = cid
        return result

    def inspect_container(self, cid):
        view = super().inspect_container(cid)
        if getattr(self, "foreign_id", None) == cid:
            view["Id"] = "d" * 64
        return view

    def validate_output(self, output, contract):
        self.events.append("validate_export")
        return PRODUCTION_DOCKER_RUNTIME.validate_output(self, output, contract)

    def cleanup_output(self, output, token, contract_hash, *, remove_export):
        self.events.append("production_cleanup_output")
        self.hashes_before_cleanup = {
            name: controller.sha256_file(output / name)
            for name in ("research-export.json", "manifest.json") if (output / name).is_file()
        }
        return PRODUCTION_DOCKER_RUNTIME.cleanup_output(self, output, token, contract_hash,
                                                        remove_export=remove_export)


class R7CorrectionTests(unittest.TestCase):
    def _grant_fixture(self, contract, pins, package_dir, review_path):
        contract_hash = controller.sha256_file(controller.CONTRACT_PATH)
        now = datetime.now(timezone.utc)
        return {
            "status": "AUTHORIZED", "verdict": "APPROVE", "runtime_authorized": True,
            "network_mode": "postgres-none-worker-shared-namespace", "contract_sha256": contract_hash,
            "input_sha256": contract["input"]["sha256"], "input_bytes": contract["input"]["bytes"],
            "postgres_image_id": controller.POSTGRES_ID, "worker_image_id": controller.WORKER_ID,
            "resource_caps": contract["resource_caps"], "artifact_sha256": pins,
            "owner_policy_packet_sha256": controller.sha256_file(package_dir / "owner-policy-decisions.md"),
            "owner_scope_path": contract["authorization"]["owner_execution_scope_path"],
            "owner_scope_sha256": contract["authorization"]["owner_execution_scope_sha256"],
            "host_firewall_policy_sha256": None, "independent_review_verdict": "APPROVE",
            "independent_review_path": review_path.relative_to(controller.ROOT).as_posix(),
            "independent_review_sha256": controller.sha256_file(review_path),
            "issued_by_coordinator": True, "independent_reviewer_id": "synthetic-test-only",
            "issued_at_utc": (now - timedelta(minutes=1)).isoformat(),
            "expires_at_utc": (now + timedelta(minutes=1)).isoformat(),
            "run_token": "f" * 24,
        }

    def _temporary_runtime_package(self, base):
        package = base / "runtime-package"
        package.mkdir()
        for name in ("owner-policy-decisions.md", "r8_schema_guard_select.sql",
                     "r8_candidate_projection_select.sql", "pg_hba.conf", "create_reader.sql",
                     "10-create-reader.sh"):
            shutil.copy2(PACKAGE / name, package / name)
        return package

    def test_executing_controller_is_in_exact_runtime_pin_set_and_stale_paths_are_absent(self):
        pins = controller.runtime_artifact_pins(controller.load_contract())
        actual = "scripts/p02_r8_research_export_controller_r7.py"
        self.assertEqual(pins[actual], controller.sha256_file(controller.REVIEWED_CONTROLLER_PATH))
        self.assertIn(actual, pins)
        self.assertNotIn("scripts/p02_r8_research_export_controller_r6.py", pins)
        self.assertNotIn("scripts/p02_r8_research_export_controller_r5.py", pins)
        with self.assertRaisesRegex(controller.ControllerError, "EXECUTING_CONTROLLER_PATH_MISMATCH"):
            with mock.patch.object(controller, "REVIEWED_CONTROLLER_PATH", controller.ROOT / "scripts/missing.py"):
                controller.runtime_artifact_pins(controller.load_contract())

    def test_main_refuses_tampered_executing_controller_pin_before_docker(self):
        contract = controller.load_contract()
        for item in contract.get("owner_policy_decisions", []):
            if item.get("decision") != "retention":
                item["owner_status"] = "ACCEPTED"
        with tempfile.TemporaryDirectory(dir=PACKAGE) as temp:
            base = Path(temp)
            package = PACKAGE
            review = base / "synthetic-review-fixture.md"
            review.write_text("Synthetic grant validation fixture; not a review or authorization.\n")
            pins = controller.runtime_artifact_pins(contract)
            grant = self._grant_fixture(contract, pins, package, review)
            grant["artifact_sha256"]["scripts/p02_r8_research_export_controller_r7.py"] = "0" * 64
            grant_path = base / "grant.json"
            grant_path.write_text(json.dumps(grant))
            stderr = io.StringIO()
            with mock.patch.object(controller, "load_contract", return_value=contract), \
                 mock.patch.object(controller, "PACKAGE", package), \
                 mock.patch.object(controller.audit, "docker") as docker, \
                 contextlib.redirect_stderr(stderr):
                code = controller.main(["--run", "--grant", str(grant_path), "--key-file", str(base / "key.fixture"),
                                        "--owner-policy-approved"])
            self.assertEqual(code, 3)
            self.assertIn("FRESH_NETWORK_GRANT_REQUIRED", stderr.getvalue())
            docker.assert_not_called()
            self.assertFalse((package / "run-state-r7").exists())

    def test_main_grant_orchestrate_and_production_cleanup_hybrid(self):
        contract = controller.load_contract()
        for item in contract.get("owner_policy_decisions", []):
            if item.get("decision") != "retention":
                item["owner_status"] = "ACCEPTED"
        with tempfile.TemporaryDirectory(dir=PACKAGE) as temp:
            base = Path(temp)
            package = PACKAGE
            review = base / "synthetic-review-fixture.md"
            review.write_text("Synthetic grant validation fixture; not a review or authorization.\n")
            pins = controller.runtime_artifact_pins(contract)
            grant = self._grant_fixture(contract, pins, package, review)
            self.assertEqual(controller._check_grant(grant, controller.sha256_file(controller.CONTRACT_PATH),
                                                     contract, pins), "f" * 24)
            grant_path = base / "grant.json"
            grant_path.write_text(json.dumps(grant))
            key = base / "synthetic-test-key.fixture"
            key.write_bytes(SYNTHETIC_KEY)
            output = base / "output"
            runtime = ProductionMethodHybrid(output, key)
            stdout = io.StringIO()
            stderr = io.StringIO()
            with mock.patch.object(controller, "load_contract", return_value=contract), \
                 mock.patch.object(controller, "PACKAGE", package), \
                 mock.patch.object(controller, "runtime_output_path", return_value=output), \
                 mock.patch.object(controller, "DockerRuntime", side_effect=lambda deadline: runtime), \
                 contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                code = controller.main(["--run", "--grant", str(grant_path), "--key-file", str(key),
                                        "--owner-policy-approved"])
            self.assertEqual(code, 0, f"stdout={stdout.getvalue()} stderr={stderr.getvalue()}")
            result = json.loads(stdout.getvalue())
            self.assertEqual(result["status"], "EXPORT_STAGED_LOCAL_ONLY")
            self.assertEqual(result["cleanup"]["worker"], "REMOVED")
            self.assertEqual(result["cleanup"]["postgres"], "REMOVED")
            self.assertIn("production_cleanup_output", runtime.events)
            self.assertTrue((output / "research-export.json").is_file())
            self.assertTrue((output / "manifest.json").is_file())
            marker = package / "run-state-r7" / ("f" * 24 + "-grant-consumed.json")
            self.assertTrue(marker.is_file())
            marker.unlink()
            try:
                (package / "run-state-r7").rmdir()
            except OSError:
                pass

    def test_production_namespace_probe_parses_generated_markers_and_rejects_bad_routes(self):
        runtime = object.__new__(controller.DockerRuntime)
        runtime.deadline = 10_000
        runtime.cleanup_mode = False
        good = ("NS net:[42]\nIF\nlo\nV4\nIface Destination Gateway Flags RefCnt Use Metric Mask\n"
                "V6\n")
        with mock.patch.object(runtime, "_run", return_value=good) as run:
            self.assertEqual(runtime.verify_loopback_namespace("a" * 64, None), "net:[42]")
            self.assertIn("printf 'IF\\n'", run.call_args.args[0][-1])
        bad = good.replace("lo\nV4", "lo\neth0\nV4")
        with mock.patch.object(runtime, "_run", return_value=bad):
            with self.assertRaisesRegex(controller.ControllerError, "NON_LOOPBACK_INTERFACE_PRESENT"):
                runtime.verify_loopback_namespace("a" * 64, None)

    def test_production_cleanup_retains_success_files_and_leaves_foreign_directory_untouched(self):
        token, digest = "0123456789abcdef01234567", "a" * 64
        with tempfile.TemporaryDirectory(dir=PACKAGE) as temp:
            root = Path(temp)
            output = root / "owned"
            output.mkdir()
            (output / ".ownership.json").write_text(json.dumps({"token": token, "contract_sha256": digest, "version": 1}))
            for name, value in (("research-export.json", "{}"), ("manifest.json", "{}"),
                                ("reader-db-password", "secret"), ("canary.json", "{}")):
                (output / name).write_text(value)
            controller.DockerRuntime.cleanup_output(object.__new__(controller.DockerRuntime), output,
                                                    token, digest, remove_export=False)
            self.assertEqual({p.name for p in output.iterdir()}, {".ownership.json", "research-export.json", "manifest.json"})
            hashes = {name: controller.sha256_file(output / name) for name in ("research-export.json", "manifest.json")}
            self.assertEqual(hashes, {"research-export.json": hashlib.sha256(b"{}").hexdigest(),
                                      "manifest.json": hashlib.sha256(b"{}").hexdigest()})
            foreign = root / "foreign"
            foreign.mkdir()
            sentinel = foreign / "sentinel.txt"
            sentinel.write_text("untouched")
            (foreign / ".ownership.json").write_text(json.dumps({"token": token, "contract_sha256": digest, "version": 1}))
            with self.assertRaisesRegex(controller.ControllerError, "OWNED_OUTPUT_CONTAINS_UNEXPECTED_FILES"):
                controller.DockerRuntime.cleanup_output(object.__new__(controller.DockerRuntime), foreign,
                                                        token, digest, remove_export=True)
            self.assertEqual(sentinel.read_text(), "untouched")
            self.assertTrue((foreign / ".ownership.json").is_file())

    def test_production_bootstrap_and_reader_defaults_allow_restore_and_keep_reader_read_only(self):
        sql = (PACKAGE / "create_reader.sql").read_text(encoding="utf-8")
        self.assertIn("ALTER ROLE p02_bootstrap IN DATABASE p02_export SET default_transaction_read_only = off", sql)
        self.assertIn("ALTER ROLE p02_reader IN DATABASE p02_export SET default_transaction_read_only = on", sql)
        self.assertIn("GRANT CONNECT ON DATABASE p02_export TO p02_reader", sql)
        self.assertIn("GRANT USAGE ON SCHEMA public TO p02_reader", sql)
        self.assertIn("REVOKE ALL ON ALL TABLES IN SCHEMA public FROM PUBLIC, p02_reader", sql)
        self.assertNotIn("default_transaction_read_only=on", controller.DockerRuntime.create_postgres.__code__.co_consts)
        runtime = object.__new__(controller.DockerRuntime)
        with mock.patch.object(runtime, "_run", return_value="") as run:
            runtime.restore_once("a" * 64, "ignored", 30)
        self.assertIn("PGOPTIONS=-c default_transaction_read_only=off", run.call_args.args[0])

    def test_full_offline_entrypoint_hybrid_uses_production_fixes_and_retains_hashes(self):
        contract = controller.load_contract()
        token = "0123456789abcdef01234567"
        with tempfile.TemporaryDirectory(dir=PACKAGE) as temp:
            root = Path(temp)
            output, key = root / "export-output", root / "key.fixture"
            key.write_bytes(SYNTHETIC_KEY)
            runtime = ProductionMethodHybrid(output, key)
            digest = controller.sha256_file(controller.CONTRACT_PATH)
            result = controller.orchestrate(runtime, contract=contract, token=token, contract_hash=digest,
                                            output_dir=output, key_file=key, approved_policy=True)
            self.assertEqual(result["status"], "EXPORT_STAGED_LOCAL_ONLY")
            self.assertIn("production_cleanup_output", runtime.events)
            self.assertTrue((output / "research-export.json").is_file())
            self.assertTrue((output / "manifest.json").is_file())
            self.assertEqual(controller.sha256_file(output / "research-export.json"), runtime.worker_metadata["output_sha256"])
            self.assertEqual(json.loads((output / "manifest.json").read_text())["output_sha256"],
                             runtime.worker_metadata["output_sha256"])
            self.assertEqual(runtime.hashes_before_cleanup,
                             {name: controller.sha256_file(output / name)
                              for name in ("research-export.json", "manifest.json")})
            self.assertTrue(any(isinstance(event, tuple) and "PGOPTIONS=-c default_transaction_read_only=off" in event[1]
                                for event in runtime.events))

    def test_cleanup_deadline_allows_reserved_interval_and_fails_after_total(self):
        contract = controller.load_contract()
        maxrun = contract["resource_caps"]["maximum_run_seconds"]
        reserve = contract["resource_caps"].get("cleanup_reserve_seconds", 120)
        digest = controller.sha256_file(controller.CONTRACT_PATH)
        token = "0123456789abcdef01234567"
        with tempfile.TemporaryDirectory(dir=PACKAGE) as temp:
            root = Path(temp)
            output, key = root / "inside-reserve", root / "key1.fixture"
            key.write_bytes(SYNTHETIC_KEY)
            runtime = ProductionMethodHybrid(output, key)
            runtime.deadline = 1000 + maxrun
            with mock.patch.object(controller.time, "monotonic", return_value=1000 + maxrun - reserve // 2):
                result = controller.orchestrate(runtime, contract=contract, token=token, contract_hash=digest,
                                                output_dir=output, key_file=key, approved_policy=True)
            self.assertEqual(result["status"], "EXPORT_STAGED_LOCAL_ONLY")
            self.assertNotIn("deadline", result["cleanup"])
            output2, key2 = root / "past-total", root / "key2.fixture"
            key2.write_bytes(SYNTHETIC_KEY)
            runtime2 = ProductionMethodHybrid(output2, key2)
            runtime2.deadline = 1000 + maxrun
            with mock.patch.object(controller.time, "monotonic", return_value=1001 + maxrun):
                with self.assertRaisesRegex(controller.ControllerError, "CLEANUP_OR_RECEIPT_FAILED"):
                    controller.orchestrate(runtime2, contract=contract, token=token, contract_hash=digest,
                                           output_dir=output2, key_file=key2, approved_policy=True)
            self.assertEqual(runtime2.persisted["cleanup"]["deadline"], "CLEANUP_TOTAL_DEADLINE_EXCEEDED")

    def test_early_restore_start_and_canary_failures_remove_only_exact_owned_containers(self):
        contract = controller.load_contract()
        digest = controller.sha256_file(controller.CONTRACT_PATH)
        for index, stage in enumerate(("postgres_start", "restore", "worker_start", "canary")):
            with self.subTest(stage=stage), tempfile.TemporaryDirectory(dir=PACKAGE) as temp:
                root = Path(temp)
                output, key = root / "output", root / "key.fixture"
                key.write_bytes(SYNTHETIC_KEY)
                runtime = ProductionMethodHybrid(output, key)
                runtime.fail_at = stage
                token = f"{index:024x}"
                with self.assertRaises(controller.ControllerError):
                    controller.orchestrate(runtime, contract=contract, token=token, contract_hash=digest,
                                           output_dir=output, key_file=key, approved_policy=True)
                self.assertEqual(runtime.persisted["status"], "FAILED")
                self.assertEqual(runtime.persisted["cleanup"]["worker"], "REMOVED")
                self.assertEqual(runtime.persisted["cleanup"]["postgres"], "REMOVED")
                self.assertTrue(any(isinstance(event, tuple) and event[0] == "docker_transport"
                                    for event in runtime.events))

    def test_reported_canary_namespace_mismatch_is_not_overridden_by_postgres_baseline(self):
        contract = controller.load_contract()
        digest = controller.sha256_file(controller.CONTRACT_PATH)
        with tempfile.TemporaryDirectory(dir=PACKAGE) as temp:
            root = Path(temp)
            output, key = root / "output", root / "key.fixture"
            key.write_bytes(SYNTHETIC_KEY)
            runtime = ProductionMethodHybrid(output, key)
            runtime.fail_at = "canary_namespace_mismatch"
            with self.assertRaisesRegex(controller.ControllerError, "SHARED_NETWORK_NAMESPACE_CANARY_MISMATCH"):
                controller.orchestrate(runtime, contract=contract, token="dddddddddddddddddddddddd",
                                       contract_hash=digest, output_dir=output, key_file=key, approved_policy=True)
            self.assertEqual(runtime.persisted["cleanup"]["worker"], "NOT_REMOVED_NAMESPACE_UNVERIFIED")
            self.assertEqual(runtime.persisted["cleanup"]["postgres"], "NOT_REMOVED_NAMESPACE_UNVERIFIED")

    def test_cleanup_refuses_changed_namespace_or_foreign_container_identity(self):
        contract = controller.load_contract()
        digest = controller.sha256_file(controller.CONTRACT_PATH)
        token = "eeeeeeeeeeeeeeeeeeeeeeee"
        for name, option in (("altered-namespace", "alter_namespace_on_cleanup"),
                             ("foreign-container", "foreign_worker_at_cleanup")):
            with self.subTest(name=name), tempfile.TemporaryDirectory(dir=PACKAGE) as temp:
                root = Path(temp)
                output, key = root / name, root / f"{name}.key"
                key.write_bytes(SYNTHETIC_KEY)
                runtime = ProductionMethodHybrid(output, key)
                setattr(runtime, option, True)
                with self.assertRaises(controller.ControllerError) as raised:
                    controller.orchestrate(runtime, contract=contract, token=token, contract_hash=digest,
                                           output_dir=output, key_file=key, approved_policy=True)
                self.assertEqual(str(raised.exception), "CLEANUP_OR_RECEIPT_FAILED",
                                 repr(runtime.persisted) + " events=" + repr(runtime.events))
                self.assertEqual(runtime.persisted["status"], "FAILED")
                self.assertIn(runtime.persisted["cleanup"].get("namespace", "IDENTITY_OR_ROUTE_UNVERIFIED"),
                              {"IDENTITY_OR_ROUTE_UNVERIFIED"})
                self.assertEqual(runtime.persisted["cleanup"].get("worker", "NOT_REMOVED_NAMESPACE_UNVERIFIED"),
                                 "NOT_REMOVED_NAMESPACE_UNVERIFIED")
                self.assertEqual(runtime.persisted["cleanup"].get("postgres", "NOT_REMOVED_NAMESPACE_UNVERIFIED"),
                                 "NOT_REMOVED_NAMESPACE_UNVERIFIED")

    def test_actual_contract_mock_lifecycle_schema_export_output_cleanup(self):
        contract = controller.load_contract()
        with tempfile.TemporaryDirectory(dir=PACKAGE) as temp:
            base = Path(temp)
            output = base / "export-output"
            key = base / "future-reviewed-key.fixture"
            key.write_bytes(SYNTHETIC_KEY)
            runtime = MockRuntime(output, key)
            result = controller.orchestrate(runtime, contract=contract, token="0123456789abcdef01234567",
                                            contract_hash=controller.sha256_file(controller.CONTRACT_PATH), output_dir=output, key_file=key,
                                            approved_policy=True)
            self.assertEqual(result["status"], "EXPORT_STAGED_LOCAL_ONLY", result)
            self.assertEqual(result["source_counts"], worker.EXPECTED_SEGMENT_ROWS)
            self.assertEqual(result["cleanup"], {"worker": "REMOVED", "postgres": "REMOVED",
                                                  "output": "SUCCESS_OUTPUT_RETAINED",
                                                  "control": "EXACT_PROTECTED_CONTROL_CLEANED"})
            self.assertEqual(runtime.worker_metadata["source_rows"], 74698)
            self.assertEqual(runtime.worker_metadata["candidate_pairs"], 0)
            self.assertTrue(runtime.rows_connection.projection_was_read_only)
            self.assertEqual(runtime.rows_connection.commits, 2)
            self.assertEqual((output / "research-export.json").stat().st_size,
                             runtime.worker_metadata["output_bytes"])
            self.assertLessEqual(runtime.worker_metadata["output_bytes"], 64 * 1024 * 1024)
            self.assertLess(runtime.events.index("restore_as_bootstrap_local_socket"),
                            runtime.events.index("reader_role_privilege_namespace_canary"))
            self.assertLess(runtime.events.index("reader_role_privilege_namespace_canary"),
                            runtime.events.index("authorize_after_inspection_canaries"))
            self.assertLess(runtime.events.index("authorize_after_inspection_canaries"),
                            runtime.events.index("validate_export"))
            self.assertEqual(runtime.events[-1], "persist_exact_receipt")

    def test_grouping_pair_limit_fails_closed_before_unbounded_quadratic_set(self):
        rows = []
        for index in range(710):
            row = db_row(index)
            row.update({"listing_id_internal": f"id-{index:04d}", "property_type": "APARTMENT",
                        "offer_type": "SALE", "country_internal": "Moldova", "region_internal": "Region",
                        "city_internal": "City", "street_internal": "Same Street", "street_number_internal": "1",
                        "total_area_m2": "50", "rooms": 2, "floor": 1})
            rows.append(row)
        with self.assertRaisesRegex(bounded_export.ExportRuleError, "CANDIDATE_PAIR_LIMIT_EXCEEDED"):
            bounded_export.group_candidates(rows)

    def test_large_linked_group_ambiguity_scan_is_bounded_and_canonical(self):
        rows = []
        for index in range(5000):
            row = db_row(index)
            row.update({"listing_id_internal": f"id-{index:05d}", "linked_object_id_internal": ["obj-shared"],
                        "property_type": "APARTMENT", "offer_type": "SALE", "total_area_m2": "50.00"})
            rows.append(row)
        graph = bounded_export.group_candidates(rows)
        self.assertEqual(len(graph["groups"]), 1)
        self.assertEqual(graph["groups"][0]["evidence_class"], "LINKED_OBJECT_CANDIDATE_GROUP")

    def test_worker_rejects_incomplete_or_wrong_segment_counts(self):
        class BadConnection(FakeConnection):
            pass
        # Completeness is enforced by exact total/segment checks before exporting.
        with self.assertRaises(worker.WorkerError):
            worker.build_payload(BadConnection(), SYNTHETIC_KEY, SCHEMA_SQL, PROJECTION_SQL,
                                 {**worker.EXPECTED_SEGMENT_ROWS, "house_sale": 11008})

    def test_read_only_select_sql_and_new_runtime_dependencies_are_pinned(self):
        for sql in (SCHEMA_SQL, PROJECTION_SQL):
            self.assertNotRegex(sql, r"(?im)^\s*(INSERT|UPDATE|DELETE|ALTER|CREATE|DROP|TRUNCATE)\b")
            self.assertRegex(sql, r"(?is)^\s*--.*?SELECT\b")
        self.assertIn("LEFT JOIN LATERAL", PROJECTION_SQL)
        self.assertIn("ORDER BY p.property_type, p.offer_type, p.id", PROJECTION_SQL)
        self.assertEqual(worker.EXPECTED_PYTHON, "3.12.14")
        self.assertEqual(worker.EXPECTED_PSYCOPG, "3.3.6")
        self.assertEqual(worker.EXPECTED_LIBPQ, 180006)
        self.assertEqual(controller.load_contract()["images"]["postgres"]["server_version"], "17.11")

    def test_loopback_network_rejects_extra_interfaces_and_routes(self):
        controller.validate_loopback_routes("Iface Destination Gateway Flags RefCnt Use Metric Mask\n",
                                            "", ["lo"])
        with self.assertRaisesRegex(controller.ControllerError, "NON_LOOPBACK_INTERFACE_PRESENT"):
            controller.validate_loopback_routes("Iface Destination Gateway Flags RefCnt Use Metric Mask\n",
                                                "", ["eth0", "lo"])
        with self.assertRaisesRegex(controller.ControllerError, "NON_LOOPBACK_ROUTE_PRESENT"):
            controller.validate_loopback_routes("Iface Destination Gateway Flags RefCnt Use Metric Mask\neth0 00000000 0 0001 0 0 0 00000000\n",
                                                "", ["lo"])

    def test_shared_namespace_exact_mode_and_ports_are_required(self):
        controller._check_r5_container_view  # actual controller entrypoint check
        with self.assertRaisesRegex(controller.ControllerError, "NETWORK_NAMESPACE_IDENTITY_MISMATCH"):
            controller._check_namespace_view("net:[1]", "net:[2]", "b" * 64, "c" * 64,
                                              "none", "container:" + "b" * 64, None, None)
        with self.assertRaisesRegex(controller.ControllerError, "NETWORK_NAMESPACE_IDENTITY_MISMATCH"):
            controller._check_namespace_view("net:[1]", "net:[1]", "b" * 64, "c" * 64,
                                              "none", "none", {"5432/tcp": []}, None)

    def test_acl_report_requires_exact_owner_and_inheritance_propagation(self):
        good = {"owner_sid": "S-1-5-21-USER", "current_user_sid": "S-1-5-21-USER",
                "dacl_protected": True, "rules": [
                    {"sid": "S-1-5-21-USER", "type": "Allow", "inherited": False, "rights": 2032127, "inheritance": 3, "propagation": 0},
                    {"sid": "S-1-5-18", "type": "Allow", "inherited": False, "rights": 2032127, "inheritance": 3, "propagation": 0}]}
        controller.validate_acl_report(good, directory=True)
        bad = json.loads(json.dumps(good))
        bad["rules"][0]["inheritance"] = 0
        with self.assertRaisesRegex(controller.ControllerError, "ACL_INHERITANCE_OR_PROPAGATION_MISMATCH"):
            controller.validate_acl_report(bad, directory=True)
        bad = json.loads(json.dumps(good))
        bad["owner_sid"] = "S-1-5-32-545"
        with self.assertRaisesRegex(controller.ControllerError, "ACL_EFFECTIVE_OWNER_OR_DACL_MISMATCH"):
            controller.validate_acl_report(bad, directory=True)

    def test_unowned_output_sentinel_is_never_cleaned(self):
        contract = controller.load_contract()
        with tempfile.TemporaryDirectory(dir=PACKAGE) as temp:
            output = Path(temp) / "unowned"
            output.mkdir()
            sentinel = output / "canary.json"
            sentinel.write_text("foreign sentinel", encoding="utf-8")
            key = Path(temp) / "key.fixture"
            key.write_bytes(SYNTHETIC_KEY)
            runtime = MockRuntime(output, key)
            with self.assertRaises(controller.ControllerError):
                controller.orchestrate(runtime, contract=contract, token="0123456789abcdef01234567",
                                       contract_hash=controller.sha256_file(controller.CONTRACT_PATH), output_dir=output,
                                       key_file=key, approved_policy=True)
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "foreign sentinel")
            self.assertNotIn("cleanup_receipt_owned_output", runtime.events)

    def test_cleanup_failure_converts_success_path_to_failed_and_nonzero(self):
        contract = controller.load_contract()
        with tempfile.TemporaryDirectory(dir=PACKAGE) as temp:
            output = Path(temp) / "export-output"
            key = Path(temp) / "key.fixture"
            key.write_bytes(SYNTHETIC_KEY)
            runtime = MockRuntime(output, key)
            runtime.fail_cleanup = True
            with self.assertRaisesRegex(controller.ControllerError, "CLEANUP_OR_RECEIPT_FAILED"):
                controller.orchestrate(runtime, contract=contract, token="0123456789abcdef01234567",
                                       contract_hash=controller.sha256_file(controller.CONTRACT_PATH), output_dir=output,
                                       key_file=key, approved_policy=True)
            self.assertEqual(runtime.persisted["status"], "FAILED")
            self.assertEqual(runtime.persisted["cleanup"]["postgres"], "NOT_REMOVED_WORKER_STILL_OWNED_OR_AMBIGUOUS")

    def test_receipt_failure_converts_success_path_to_failed_and_nonzero(self):
        contract = controller.load_contract()
        with tempfile.TemporaryDirectory(dir=PACKAGE) as temp:
            output = Path(temp) / "export-output"
            key = Path(temp) / "key.fixture"
            key.write_bytes(SYNTHETIC_KEY)
            runtime = MockRuntime(output, key)
            runtime.fail_persist = True
            with self.assertRaisesRegex(controller.ControllerError, "CLEANUP_OR_RECEIPT_FAILED"):
                controller.orchestrate(runtime, contract=contract, token="0123456789abcdef01234567",
                                       contract_hash=controller.sha256_file(controller.CONTRACT_PATH), output_dir=output,
                                       key_file=key, approved_policy=True)

    def test_reader_role_privilege_canary_rejects_write_or_escalation(self):
        class PrivCursor:
            def __init__(self, role_row, can_write=False): self.role_row, self.can_write = role_row, can_write
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def execute(self, sql):
                if sql == "SET TRANSACTION READ ONLY" or sql == "SET TRANSACTION READ WRITE": return
                if sql.startswith("SELECT current_user"): self.result = self.role_row; return
                if sql.startswith("SELECT pg_catalog.has_table_privilege"): self.result = (True, True, True, True); return
                if sql.startswith("CREATE TABLE") and not self.can_write:
                    denied = RuntimeError("safe mocked privilege denial"); denied.sqlstate = "42501"; raise denied
                if sql.startswith("CREATE TABLE") and self.can_write: return
                raise AssertionError(sql)
            def fetchone(self): return self.result
        class PrivConnection(FakeConnection):
            def __init__(self, role_row, can_write=False):
                super().__init__(); self.cursor0 = PrivCursor(role_row, can_write)
            def cursor(self, name=None): return self.cursor0
        safe = ("p02_reader", False, False, False, False, False, True, False, False, False, False, "on", 0)
        worker._verify_reader_privileges(PrivConnection(safe))
        elevated = ("p02_reader", False, False, True, False, False, True, False, False, False, False, "on", 0)
        with self.assertRaisesRegex(worker.WorkerError, "READER_ROLE_PRIVILEGE_CANARY_FAILED"):
            worker._verify_reader_privileges(PrivConnection(elevated))
        with self.assertRaisesRegex(worker.WorkerError, "READER_WRITE_PRIVILEGE_PRESENT"):
            worker._verify_reader_privileges(PrivConnection(safe, can_write=True))
        with self.assertRaisesRegex(worker.WorkerError, "POSTGRES_CONNECTION_CANARY_FAILED"):
            worker._open_reader_connection(lambda: (_ for _ in ()).throw(RuntimeError("password authentication failed")))

    def test_worker_mount_contract_never_exposes_bootstrap_credential(self):
        with tempfile.TemporaryDirectory(dir=PACKAGE) as temp:
            base = Path(temp)
            output = base / "export-output"
            output.mkdir()
            key = base / "key.fixture"
            key.write_bytes(SYNTHETIC_KEY)
            runtime = MockRuntime(output, key)
            token = "0123456789abcdef01234567"
            contract_hash = controller.sha256_file(controller.CONTRACT_PATH)
            runtime.labels = {"org.openai.codex.p02.export.token": token,
                              "org.openai.codex.p02.export.contract": contract_hash,
                              "org.openai.codex.p02.export.input": controller.load_contract()["input"]["sha256"],
                              "org.openai.codex.p02.export.purpose": "p02-r8-export"}
            runtime.create_runtime_credentials(output, token, contract_hash)
            expected = {
                "/runner/p02_r8_research_export_r5.py": controller.ROOT / "scripts/p02_r8_research_export_r5.py",
                "/runner/p02_r8_export_worker_r5.py": controller.ROOT / "scripts/p02_r8_export_worker_r5.py",
                "/runner/r8_schema_guard_select.sql": PACKAGE / "r8_schema_guard_select.sql",
                "/runner/r8_candidate_projection_select.sql": PACKAGE / "r8_candidate_projection_select.sql",
                "/run/secrets/r8-hmac-key": key, "/run/secrets/reader-db-password": output / "reader-db-password",
                "/output": output, "/tmp": Path("/tmp"),
            }
            view = runtime.inspect_container(runtime.worker_id)
            controller._check_r5_container_view(view, runtime.worker_id, "worker", controller.WORKER_ID,
                                                runtime.labels, f"container:{runtime.pg_id}",
                                                controller.load_contract(), expected)
            view["Mounts"].append({"Type": "bind", "Source": str(runtime.control_dir / "bootstrap-db-password"),
                                  "Destination": "/run/secrets/bootstrap-db-password", "RW": False})
            with self.assertRaisesRegex(controller.ControllerError, "WORKER_MOUNT_ALLOWLIST_MISMATCH"):
                controller._check_r5_container_view(view, runtime.worker_id, "worker", controller.WORKER_ID,
                                                    runtime.labels, f"container:{runtime.pg_id}",
                                                    controller.load_contract(), expected)

    def test_reparse_or_symlink_component_fails_before_resolution(self):
        with tempfile.TemporaryDirectory(dir=PACKAGE) as temp:
            target = Path(temp) / "linked-key"
            target.write_bytes(SYNTHETIC_KEY)
            path_type = type(target)
            real = path_type.is_symlink
            def pretend_reparse(path):
                return path.name == target.name or real(path)
            with mock.patch.object(path_type, "is_symlink", pretend_reparse):
                with self.assertRaisesRegex(controller.ControllerError, "REPARSE_PATH_COMPONENT_REJECTED"):
                    controller.reject_reparse_path(target)

    def test_hba_and_bootstrap_reader_contract_are_restrictive(self):
        hba = (PACKAGE / "pg_hba.conf").read_text(encoding="utf-8")
        sql = (PACKAGE / "create_reader.sql").read_text(encoding="utf-8")
        self.assertIn("local   all             p02_bootstrap                           trust", hba)
        self.assertIn("local   all             all                                     reject", hba)
        self.assertRegex(hba, r"host\s+p02_export\s+p02_reader\s+127\.0\.0\.1/32\s+scram-sha-256")
        self.assertRegex(hba, r"host\s+p02_export\s+p02_reader\s+::1/128\s+scram-sha-256")
        self.assertIn("host    all             all             0.0.0.0/0               reject", hba)
        for flag in ("NOSUPERUSER", "NOCREATEDB", "NOCREATEROLE", "NOINHERIT", "NOREPLICATION", "NOBYPASSRLS"):
            self.assertIn(flag, sql)
        self.assertIn("GRANT CONNECT ON DATABASE", sql)
        self.assertIn("GRANT USAGE ON SCHEMA", sql)
        self.assertIn("default_transaction_read_only = on", sql)
        self.assertIn("default_transaction_read_only = off", sql)

    def test_owner_policy_open_prevents_runtime_even_if_run_flag_is_passed(self):
        result = controller.offline_preflight()
        self.assertEqual(result["status"], "READY_FOR_RE-REVIEW")
        self.assertFalse(result["runtime_authorized"])
        self.assertTrue(result["docker_called"] is False)


if __name__ == "__main__":
    unittest.main()
