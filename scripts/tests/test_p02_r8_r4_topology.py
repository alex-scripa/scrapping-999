from __future__ import annotations

import contextlib
import itertools
import json
import tempfile
from pathlib import Path
import unittest

from scripts import p02_r8_research_export_r4 as bounded_export
from scripts import p02_r8_export_worker_r4 as worker
from scripts import p02_r8_research_export_controller_r4 as controller


PACKAGE = controller.PACKAGE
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
        self.output_dir = output_dir
        self.key_file = key_file
        self.events = []
        self.net_id = "a" * 64
        self.pg_id = "b" * 64
        self.worker_id = "c" * 64
        self.labels = None
        self.network_name = None
        self.members = {}
        self.status = {self.pg_id: "created", self.worker_id: "created"}
        self.rows_connection = FakeConnection()
        self.worker_status = 0

    def verify_pinned_input(self, contract):
        self.events.append("verify_input_pin")

    def prepare_protected_output(self, output_dir, key_file):
        self.events.append("prepare_acl_key_custody")
        output_dir.mkdir(parents=True)

    def verify_host_firewall(self):
        self.events.append("verify_firewall_profiles")

    def create_internal_network(self, name, labels):
        self.events.append("network_create_internal")
        self.network_name, self.labels = name, labels
        return self.net_id

    def inspect_network(self, network_id):
        self.events.append("network_inspect")
        return {"Id": self.net_id, "Name": self.network_name, "Driver": "bridge", "Internal": True,
                "Labels": self.labels,
                "Containers": {cid: {"Name": role, "Aliases": [role]} for cid, role in self.members.items()}}

    def create_postgres(self, contract, labels):
        self.events.append("postgres_create_exact_image")
        self.assert_label(labels)
        return self.pg_id

    def create_worker(self, contract, labels, output_dir, key_file):
        self.events.append("worker_create_exact_image")
        self.assert_label(labels)
        return self.worker_id

    def assert_label(self, labels):
        if labels != self.labels:
            raise AssertionError("ownership labels must be exact")

    def _source(self, destination):
        sources = {
            "/input/source.dump": controller.ROOT / "runtime/backups/scrapping999-p02-20261104T100405Z-fb37d0e4.dump",
            "/runner/p02_r8_research_export_r4.py": controller.ROOT / "scripts/p02_r8_research_export_r4.py",
            "/runner/p02_r8_export_worker_r4.py": controller.ROOT / "scripts/p02_r8_export_worker_r4.py",
            "/runner/r8_schema_guard_select.sql": PACKAGE / "r8_schema_guard_select.sql",
            "/runner/r8_candidate_projection_select.sql": PACKAGE / "r8_candidate_projection_select.sql",
            "/run/secrets/r8-hmac-key": self.key_file,
            "/output": self.output_dir,
        }
        return sources[destination].resolve(strict=True).as_posix()

    def inspect_container(self, cid):
        self.events.append("container_inspect")
        role = "postgres" if cid == self.pg_id else "worker"
        image = controller.POSTGRES_ID if role == "postgres" else controller.WORKER_ID
        caps = controller.load_contract()["resource_caps"]
        mem = caps["postgres_memory_bytes"] if role == "postgres" else caps["worker_memory_bytes"]
        cpu = caps["postgres_cpus"] if role == "postgres" else caps["worker_cpus"]
        pids = caps["postgres_pids"] if role == "postgres" else caps["worker_pids"]
        mount_destinations = ({"/input/source.dump": False, "/var/lib/postgresql/data": True,
                               "/var/run/postgresql": True, "/tmp": True} if role == "postgres" else {
            "/runner/p02_r8_research_export_r4.py": False, "/runner/p02_r8_export_worker_r4.py": False,
            "/runner/r8_schema_guard_select.sql": False, "/runner/r8_candidate_projection_select.sql": False,
            "/run/secrets/r8-hmac-key": False, "/output": True, "/tmp": True})
        mounts = []
        for destination, writable in mount_destinations.items():
            if destination in {"/tmp", "/var/lib/postgresql/data", "/var/run/postgresql"}:
                mounts.append({"Type": "tmpfs", "Destination": destination, "RW": True, "Source": ""})
            else:
                mounts.append({"Type": "bind", "Source": self._source(destination),
                               "Destination": destination, "RW": writable})
        networks = ({self.network_name: {"Aliases": ["postgres" if role == "postgres" else "worker"]}}
                    if cid in self.members else {"none": {}})
        env = (["POSTGRES_USER=p02_export", "POSTGRES_DB=p02_export", "POSTGRES_HOST_AUTH_METHOD=trust"]
               if role == "postgres" else ["P02_R8_CONTRACT_SHA256=" + controller.sha256_file(controller.CONTRACT_PATH),
                                             "P02_R8_INPUT_SHA256=" + controller.load_contract()["input"]["sha256"]])
        return {
            "Id": cid, "Image": image, "State": {"Status": self.status[cid]}, "Mounts": mounts,
            "NetworkSettings": {"Networks": networks},
            "Config": {"Labels": self.labels, "User": "" if role == "postgres" else "65534:65534",
                       "Entrypoint": ["docker-entrypoint.sh"] if role == "postgres" else ["python"],
                       "Cmd": (["postgres", "-c", "listen_addresses=*", "-c", "max_connections=5"] if role == "postgres"
                               else ["-u", "/runner/p02_r8_export_worker_r4.py", "--run"]),
                       "Env": env, "Volumes": {"/var/lib/postgresql/data": {}} if role == "postgres" else None,
                       "Healthcheck": {"Test": ["NONE"]}},
            "HostConfig": {"NetworkMode": "none", "PortBindings": None, "ReadonlyRootfs": True,
                           "Memory": mem, "MemorySwap": mem, "NanoCpus": int(cpu * 1_000_000_000),
                           "PidsLimit": pids, "RestartPolicy": {"Name": "no"}, "LogConfig": {"Type": "none"},
                           "CapDrop": ["ALL"], "SecurityOpt": ["no-new-privileges:true"],
                           "Tmpfs": ({"/var/lib/postgresql/data": "rw,noexec,nosuid,nodev,size=10737418240",
                                      "/var/run/postgresql": "rw,noexec,nosuid,nodev,size=67108864",
                                      "/tmp": "rw,noexec,nosuid,nodev,size=536870912"} if role == "postgres" else
                                     {"/tmp": "rw,noexec,nosuid,nodev,size=536870912"})}}

    def connect_network(self, network_id, cid, alias):
        self.events.append("network_connect_" + alias)
        self.members[cid] = alias

    def verify_postgres_route(self, pg_id):
        self.events.append("verify_postgres_no_default_route")

    def start_postgres(self, cid):
        self.events.append("postgres_start")
        self.status[cid] = "running"

    def wait_postgres(self, cid, seconds):
        self.events.append("postgres_socket_ready")

    def start_worker(self, cid):
        self.events.append("worker_start")
        self.status[cid] = "running"

    def wait_worker_canary(self, cid, output_dir, seconds, contract_hash, input_hash):
        self.events.append("python_psycopg_server_canary")
        return {"status": "CANARY_PASS", "contract_sha256": contract_hash,
                "input_sha256": input_hash, "server_version_num": 170011}

    def restore_once(self, cid, source, seconds):
        self.events.append("restore_pinned_dump_once")

    def authorize_export(self, output_dir, contract_hash, input_hash):
        self.events.append("host_authorizes_export_after_restore")
        self.rows_connection = FakeConnection()
        self.worker_metadata = worker.run_export(lambda: self.rows_connection, SYNTHETIC_KEY,
                                                 SCHEMA_SQL, PROJECTION_SQL, output_dir)

    def wait_worker(self, cid, seconds):
        self.events.append("worker_wait_exit")
        self.status[cid] = "exited"
        return self.worker_status

    def validate_output(self, output_dir, contract):
        self.events.append("validate_closed_output_counts_hash")
        return controller.DockerRuntime.validate_output(self, output_dir, contract)

    def verify_owned_container(self, cid, role, labels):
        self.events.append("verify_cleanup_owner_" + role)
        if cid not in {self.pg_id, self.worker_id} or labels != self.labels:
            raise controller.ControllerError("OWNER_MISMATCH")

    def remove_container(self, cid):
        role = self.members.pop(cid, None)
        self.events.append("remove_exact_" + (role or ("worker" if cid == self.worker_id else "postgres")))
        self.status[cid] = "removed"
        return "REMOVED"

    def remove_network(self, network_id):
        self.events.append("remove_exact_empty_network")
        return "REMOVED"

    def remove_control_files(self, output_dir):
        self.events.append("remove_exact_control_files")


class R4TopologyTests(unittest.TestCase):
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
            self.assertEqual(result["status"], "EXPORT_STAGED_LOCAL_ONLY")
            self.assertEqual(result["source_counts"], worker.EXPECTED_SEGMENT_ROWS)
            self.assertEqual(result["cleanup"], {"worker": "REMOVED", "postgres": "REMOVED", "network": "REMOVED"})
            self.assertEqual(runtime.worker_metadata["source_rows"], 74698)
            self.assertEqual(runtime.worker_metadata["candidate_pairs"], 0)
            self.assertTrue(runtime.rows_connection.projection_was_read_only)
            self.assertEqual(runtime.rows_connection.commits, 2)
            self.assertEqual((output / "research-export.json").stat().st_size,
                             runtime.worker_metadata["output_bytes"])
            self.assertLessEqual(runtime.worker_metadata["output_bytes"], 64 * 1024 * 1024)
            self.assertLess(runtime.events.index("python_psycopg_server_canary"),
                            runtime.events.index("restore_pinned_dump_once"))
            self.assertLess(runtime.events.index("restore_pinned_dump_once"),
                            runtime.events.index("host_authorizes_export_after_restore"))
            self.assertLess(runtime.events.index("host_authorizes_export_after_restore"),
                            runtime.events.index("validate_closed_output_counts_hash"))
            self.assertEqual(runtime.events[-1], "remove_exact_control_files")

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

    def test_private_network_rejects_extra_member(self):
        labels = {"a": "b"}
        with self.assertRaisesRegex(controller.ControllerError, "NETWORK_INSPECTION_MISMATCH"):
            controller._check_network_view({"Id": "a" * 64, "Name": "n", "Driver": "bridge",
                                            "Internal": True, "Labels": labels,
                                            "Containers": {"b" * 64: {"Aliases": ["postgres"]},
                                                           "e" * 64: {"Aliases": ["unknown"]}}},
                                           "a" * 64, "n", labels, {"b" * 64: "postgres"})

    def test_owner_policy_open_prevents_runtime_even_if_run_flag_is_passed(self):
        result = controller.offline_preflight()
        self.assertEqual(result["status"], "READY_FOR_ISOLATION_REVIEW")
        self.assertFalse(result["runtime_authorized"])
        self.assertTrue(result["docker_called"] is False)


if __name__ == "__main__":
    unittest.main()
