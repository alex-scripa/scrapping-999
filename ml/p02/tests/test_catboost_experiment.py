"""Synthetic-only tests for the actual preflight CLI entrypoint."""
from __future__ import annotations

import contextlib
from datetime import datetime, timedelta, timezone
import hashlib
import io
import json
import math
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from ml.p02 import catboost_experiment as app
from ml.p02 import experiment_engine as engine
from ml.p02 import catboost_supervisor as supervisor
from scripts import p02_r8_research_export_r5 as export_rules


class PreflightCliTests(unittest.TestCase):
    def setUp(self):
        # Keep fixture files inside the writable repository sandbox; Windows
        # AppContainer temp paths may be readable but deny file creation.
        self.temp = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[3])
        self.root = Path(self.temp.name)
        self.run_id = "d" * 24
        self.run_dir = self.root / self.run_id
        self.run_dir.mkdir()
        # Existing R7 self-check fixture is synthetic in-memory data only.
        self.document = export_rules.build_research_export(
            export_rules.synthetic_fixture(), b"local-test-secret-not-real"
        )
        self.export_path = self.run_dir / "research-export.json"
        self.receipt_path = self.run_dir / "manifest.json"
        self.fingerprint = "a" * 64
        self.real_runtime_snapshot = app._runtime_snapshot
        self.synthetic_runtime_hash = hashlib.sha256(b"synthetic runtime image").hexdigest()
        self.synthetic_runtime = {"root": str(Path(app.sys.prefix).resolve()),
                                  "python_executable": str(Path(app.sys.executable).resolve()),
                                  "file_count": 2, "total_bytes": 1234}
        self.runtime_patch = mock.patch.object(app, "_runtime_snapshot",
                                               return_value=(self.synthetic_runtime_hash, self.synthetic_runtime))
        self.runtime_patch.start()
        self._write()

    def tearDown(self):
        self.runtime_patch.stop()
        self.temp.cleanup()

    def _write(self):
        raw = export_rules.canonical_json(self.document)
        self.export_path.write_bytes(raw)
        self.export_hash = hashlib.sha256(raw).hexdigest()
        self.receipt_path.write_text(json.dumps({
            "output_sha256": self.export_hash,
            "key_fingerprint_sha256": self.fingerprint,
            "final_holdout_rows_exported": False,
        }), encoding="utf-8")

    def _invoke(self, extra=()):
        expected = self.export_hash if not extra else extra[-1]
        try:
            receipt_hash = hashlib.sha256(self.receipt_path.read_bytes()).hexdigest()
            report = app.preflight(self.export_path, self.receipt_path, expected, receipt_hash, self.fingerprint)
            return 0, json.dumps(report), ""
        except app.PreflightError as exc:
            return 2, "", str(exc)

    def test_synthetic_preflight_function_accepts_closed_export_without_cli_bypass(self):
        code, stdout, _ = self._invoke()
        self.assertEqual(code, 0)
        report = json.loads(stdout)
        self.assertEqual(report["status"], "PREFLIGHT_VALIDATED_NO_TRAINING")
        self.assertEqual(len(report["counts_by_segment"]), 6)
        self.assertTrue(report["review_status_policy"].startswith("UNKNOWN_LEGACY_RESEARCH_ONLY"))
        serialized = json.dumps(report)
        self.assertNotIn(self.document["primary_rows"][0]["row_key"], serialized)
        self.assertNotIn(self.document["primary_rows"][0]["group_key"], serialized)
        self.assertNotIn("row_key", report["numeric_predictors"])
        self.assertNotIn("group_key", report["numeric_predictors"])
        self.assertFalse(report["training"])
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
            app.main(["--validate-only", "--export", str(self.export_path), "--receipt", str(self.receipt_path),
                      "--expected-export-sha256", self.export_hash,
                      "--expected-key-fingerprint-sha256", self.fingerprint])
        self.assertEqual(caught.exception.code, 2)

    def test_actual_catboost_synthetic_smoke_fits_predicts_and_reports_all_six_strata(self):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = app.main(["--synthetic-smoke"])
        self.assertEqual(code, 0, stderr.getvalue())
        report = json.loads(stdout.getvalue())
        self.assertEqual(report["status"], "SYNTHETIC_SMOKE_PASS")
        self.assertTrue(report["synthetic"])
        self.assertEqual(set(report["segments"]), set(engine.SEGMENTS))
        self.assertFalse(report["pooled_metrics"])
        self.assertFalse(report["final_holdout_used"])
        self.assertIsNone(report["runtime"]["scratch_files"])
        self.assertFalse(report["runtime"]["scratch_usage_enforced"])
        self.assertEqual(report["runtime"]["os_isolation"], "NOT_PROVEN_BY_IN_PROCESS_RUNNER")
        for result in report["segments"].values():
            self.assertIn("ordinary_full_cohort_no_geo", result)
            self.assertIn("ordinary_matched_geo_pair", result)
            self.assertIn("spatial_stress_matched_pair", result)
            self.assertEqual(result["ordinary_full_cohort_no_geo"]["status"], "COMPUTED")
            self.assertEqual(result["ordinary_matched_geo_pair"]["geo_minus_no_geo"]["status"], "COMPUTED")
            self.assertEqual(result["spatial_stress_matched_pair"]["geo_minus_no_geo"]["status"], "COMPUTED")
        serialized = stdout.getvalue()
        for row in engine.synthetic_rows():
            self.assertNotIn(row["row_key"], serialized)
            self.assertNotIn(row["group_key"], serialized)

    def test_nulls_and_missing_geo_are_handled_without_changing_paired_rows(self):
        rows = [row for row in engine.synthetic_rows() if row["segment"] == "apartment_sale"]
        cohorts = engine.build_cohorts(rows)
        self.assertGreater(len(cohorts["ordinary_train"]), len(cohorts["paired_train"]))
        self.assertGreater(len(cohorts["ordinary_eval"]), len(cohorts["paired_eval"]))
        self.assertTrue(all(row["spatial_cell"] is not None for row in cohorts["paired_train"] + cohorts["paired_eval"]))
        x_geo = engine._feature_matrix(cohorts["paired_eval"], with_geo=True)
        x_no_geo = engine._feature_matrix(cohorts["paired_eval"], with_geo=False)
        self.assertEqual(len(x_geo), len(x_no_geo))
        self.assertTrue(any(math.isnan(row[2]) for row in engine._feature_matrix(rows, with_geo=False)))
        self.assertEqual(len(x_geo[0]), len(engine.NUMERIC_FEATURES) + 1)
        self.assertNotIn(rows[0]["row_key"], json.dumps(x_geo))

    def test_empty_support_and_single_group_are_reported(self):
        self.assertEqual(engine._supports([], [])[0], "INSUFFICIENT_SUPPORT")
        one_train = [row for row in engine.synthetic_rows()
                     if row["segment"] == "apartment_sale" and row["split"] == "train"][:2]
        one_eval = [row for row in engine.synthetic_rows()
                    if row["segment"] == "apartment_sale" and row["split"] == "validation"][:2]
        # Retain one independent train group but leave the evaluation target unit intact.
        one_train = [dict(row, group_key="f" * 64) for row in one_train]
        self.assertEqual(engine._supports(one_train, one_eval)[0], "INSUFFICIENT_SUPPORT")
        self.assertEqual(engine._group_bootstrap(one_eval, [1.0, 2.0], [2.0, 3.0],
                                                 samples=10, seed=5, deadline=time.monotonic()+2)["status"], "UNSTABLE")

    def test_group_leakage_is_rejected(self):
        rows = [row for row in engine.synthetic_rows() if row["segment"] == "apartment_sale"]
        train = [row for row in rows if row["split"] == "train"]
        evaluation = [row for row in rows if row["split"] == "validation"]
        leaked = [dict(evaluation[0], group_key=train[0]["group_key"])]
        with self.assertRaisesRegex(engine.ExperimentError, "GROUP_LEAKAGE_ACROSS_TRAIN_EVAL"):
            engine._assert_disjoint_groups(train, leaked)
        with self.assertRaisesRegex(engine.ExperimentError, "GROUP_CROSSES_SEGMENT_OR_SPLIT"):
            engine._check_group_integrity([train[0], dict(evaluation[0], group_key=train[0]["group_key"])])

    def test_same_group_may_span_strata_when_exporter_split_assignments_match(self):
        export_document = self.document
        export_primary = export_document["primary_rows"]
        first_export = next(row for row in export_primary if row["segment"] == "apartment_sale")
        second_export = dict(first_export)
        second_export["row_key"] = "f" * 64
        second_export["segment"] = "house_sale"
        export_primary.append(second_export)
        export_rules.validate_research_export(export_document)
        engine._check_group_integrity(engine.normalize_export_rows(export_document))
        bad_document = json.loads(json.dumps(export_document))
        cross_stratum = bad_document["primary_rows"][-1]
        cross_stratum["split"] = "validation"
        with self.assertRaises(export_rules.ExportRuleError):
            export_rules.validate_research_export(bad_document)
        with self.assertRaisesRegex(engine.ExperimentError, "GROUP_CROSSES_SEGMENT_OR_SPLIT"):
            engine._check_group_integrity(engine.normalize_export_rows(bad_document))

        rows = engine.synthetic_rows()
        first = next(row for row in rows if row["segment"] == "apartment_sale" and row["split"] == "train")
        second = next(row for row in rows if row["segment"] == "house_sale" and row["split"] == "train"
                      and row["spatial_split"] == first["spatial_split"])
        second["group_key"] = first["group_key"]
        engine._check_group_integrity(rows)
        report = engine.run_experiment(rows, model_config={"iterations": 5, "depth": 2,
                                    "learning_rate": 0.1, "loss_function": "MAE",
                                    "random_seed": 7, "thread_count": 2,
                                    "allow_writing_files": False}, bootstrap_samples=5,
                                    wall_seconds=30, synthetic=True)
        self.assertEqual(set(report["segments"]), set(engine.SEGMENTS))
        self.assertEqual(report["status"], "SYNTHETIC_SMOKE_PASS")
        for result in report["segments"].values():
            self.assertEqual(set(result["ordinary_full_cohort_no_geo"]["geography_missingness_subgroups"]),
                             {"geo_present", "geo_missing"})

    def test_full_cohort_reports_distinct_geo_present_and_missing_errors(self):
        rows = [row for row in engine.synthetic_rows() if row["segment"] == "apartment_sale"]
        cohorts = engine.build_cohorts(rows)
        controlled_eval = []
        for row in cohorts["ordinary_eval"]:
            changed = dict(row)
            changed["target"] = 1000.0 if row["spatial_cell"] is not None else 5000.0
            controlled_eval.append(changed)
        with mock.patch.object(engine, "_fit_predict", side_effect=lambda train, ev, **kw: [900.0] * len(ev)):
            result = engine._run_full_nogeo(cohorts["ordinary_train"], controlled_eval,
                                            config={}, samples=20, seed=1,
                                            deadline=time.monotonic()+5, max_ram_bytes=8*1024**3)
        subgroups = result["geography_missingness_subgroups"]
        self.assertEqual(subgroups["geo_present"]["evaluation_rows"], 8)
        self.assertEqual(subgroups["geo_missing"]["evaluation_rows"], 4)
        self.assertEqual(subgroups["geo_present"]["candidate_metrics"]["mae"], 100.0)
        self.assertEqual(subgroups["geo_missing"]["candidate_metrics"]["mae"], 4100.0)
        self.assertIn("evaluation_groups", subgroups["geo_missing"])

    def test_bounded_json_reader_rejects_oversized_input_before_unbounded_read(self):
        path = self.root / "oversized.json"
        path.write_bytes(b"12345")
        with mock.patch.object(app, "MAX_INPUT_BYTES", 4):
            with self.assertRaisesRegex(app.PreflightError, "INPUT_SIZE_LIMIT"):
                app._read_json(path, app.MAX_INPUT_BYTES)

    def test_plan_snapshot_uses_bounded_chunk_reader(self):
        with mock.patch.object(app, "_read_json", wraps=app._read_json) as reader:
            plan, raw, digest = app._load_plan_snapshot()
        reader.assert_called_once_with(app.PLAN_PATH, app.MAX_PLAN_BYTES)
        self.assertEqual(hashlib.sha256(raw).hexdigest(), digest)
        self.assertEqual(plan["status"], "READY_FOR_EXPERIMENT_REVIEW")
        with mock.patch.object(app, "MAX_PLAN_BYTES", 32):
            with self.assertRaisesRegex(app.PreflightError, "EXPERIMENT_PLAN_SIZE_LIMIT"):
                app._load_plan_snapshot()

    def test_runtime_snapshot_hashes_bounded_exact_fixture_tree(self):
        runtime_root = self.root / "synthetic-python-runtime"
        runtime_root.mkdir()
        base_root = self.root / "synthetic-base-python-runtime"
        base_root.mkdir()
        executable = runtime_root / "python.exe"
        package = runtime_root / "site-packages" / "catboost" / "core.pyd"
        base_module = base_root / "DLLs" / "python314.dll"
        package.parent.mkdir(parents=True)
        base_module.parent.mkdir(parents=True)
        executable.write_bytes(b"synthetic interpreter bytes")
        package.write_bytes(b"synthetic package bytes")
        base_module.write_bytes(b"synthetic base runtime bytes")
        initial_total = executable.stat().st_size + package.stat().st_size + base_module.stat().st_size
        with mock.patch.object(app.sys, "prefix", str(runtime_root)), \
             mock.patch.object(app.sys, "base_prefix", str(base_root)), \
             mock.patch.object(app.sys, "executable", str(executable)), \
             mock.patch.object(app, "MAX_RUNTIME_HASH_SECONDS", 3):
            first, summary = self.real_runtime_snapshot()
            package.write_bytes(b"changed synthetic package bytes")
            second, _ = self.real_runtime_snapshot()
            base_module.write_bytes(b"changed base runtime bytes")
            third, _ = self.real_runtime_snapshot()
        self.assertNotEqual(first, second)
        self.assertNotEqual(second, third)
        self.assertEqual(summary["file_count"], 3)
        self.assertEqual(summary["base_root"], str(base_root.resolve()))
        self.assertEqual(summary["total_bytes"], initial_total)

    def test_runtime_snapshot_stops_at_configured_file_count_bound(self):
        runtime_root = self.root / "runtime-file-count-bound"
        runtime_root.mkdir()
        executable = runtime_root / "python.exe"
        executable.write_bytes(b"python")
        (runtime_root / "one.pyd").write_bytes(b"one")
        (runtime_root / "two.pyd").write_bytes(b"two")
        with mock.patch.object(app.sys, "prefix", str(runtime_root)), \
             mock.patch.object(app.sys, "base_prefix", str(runtime_root)), \
             mock.patch.object(app.sys, "executable", str(executable)), \
             mock.patch.object(app, "MAX_RUNTIME_FILES", 2):
            with self.assertRaisesRegex(app.PreflightError, "RUNTIME_SNAPSHOT_LIMIT"):
                self.real_runtime_snapshot()

    def test_supervisor_stage_is_synthetic_offline_and_exclusive(self):
        stage_repo = self.root / "synthetic-stage-repo"
        for relative in supervisor.SOURCES:
            target = stage_repo / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((supervisor.ROOT / relative).read_bytes())
        stage_root = stage_repo / "docs/evidence/p02/catboost-experiment/reviews/r4/staging/synthetic-canary-001"
        report = stage_repo / "docs/evidence/p02/catboost-experiment/reviews/r4/canary-evidence/synthetic-probe.json"
        with mock.patch.object(supervisor, "ROOT", stage_repo), \
             mock.patch.object(supervisor, "STAGING_ROOT", stage_root), \
             mock.patch.object(supervisor, "CANARY_REPORT", report), \
             mock.patch.object(supervisor.experiment, "_runtime_snapshot",
                               return_value=("a" * 64, {"root": "C:/synthetic/venv", "file_count": 2,
                                                        "total_bytes": 12})):
            manifest = supervisor.prepare_synthetic_stage()
            self.assertFalse(manifest["os_probe_executed"])
            self.assertEqual(len(manifest["source_records"]), len(supervisor.SOURCES))
            self.assertFalse(report.exists())
            self.assertEqual(len(manifest["commands"]), 7)
            self.assertEqual(manifest["deny_canaries"]["host_positive_control"],
                             "parent must read both unchanged synthetic files before child launch")
            with self.assertRaisesRegex(supervisor.SupervisorPreparationError, "SUPERVISOR_STAGE_ALREADY_EXISTS"):
                supervisor.prepare_synthetic_stage()

    def test_wall_and_process_ram_caps_stop_catboost_callback(self):
        expired = engine._BudgetCallback(time.monotonic() - 1, 8 * 1024**3)
        self.assertFalse(expired.after_iteration(None))
        self.assertEqual(expired.stop_reason, "WALL_TIME_LIMIT")
        tiny_ram = engine._BudgetCallback(time.monotonic() + 10, 1)
        self.assertFalse(tiny_ram.after_iteration(None))
        self.assertEqual(tiny_ram.stop_reason, "RAM_LIMIT")

    def test_bootstrap_checks_ram_and_catboost_predict_has_two_threads(self):
        rows = [row for row in engine.synthetic_rows()
                if row["segment"] == "apartment_sale" and row["split"] == "validation"]
        with mock.patch.object(engine, "_current_rss_bytes", return_value=9 * 1024**3):
            with self.assertRaisesRegex(engine.ExperimentError, "RAM_LIMIT"):
                engine._group_bootstrap(rows, [1.0] * len(rows), [2.0] * len(rows),
                                        samples=10, seed=1, deadline=time.monotonic()+5,
                                        max_ram_bytes=8 * 1024**3)
        seen = {}
        class FakeModel:
            def __init__(self, **kwargs): pass
            def fit(self, *args, **kwargs): pass
            def predict(self, matrix, *, thread_count):
                seen["thread_count"] = thread_count
                return [1.0] * len(matrix)
        train = [row for row in engine.synthetic_rows()
                 if row["segment"] == "apartment_sale" and row["split"] == "train"]
        with mock.patch.dict("sys.modules", {"catboost": mock.Mock(CatBoostRegressor=FakeModel)}), \
             mock.patch.object(engine, "_current_rss_bytes", return_value=1):
            engine._fit_predict(train, rows, with_geo=False, model_config={},
                                deadline=time.monotonic()+5, max_ram_bytes=8*1024**3)
        self.assertEqual(seen["thread_count"], 2)

    def test_evaluation_targets_do_not_change_catboost_fit_or_predictions(self):
        rows = [row for row in engine.synthetic_rows() if row["segment"] == "apartment_sale"]
        cohorts = engine.build_cohorts(rows)
        config = app._model_config(app._load_plan(), smoke=True)
        deadline = time.monotonic() + 60
        before = engine._fit_predict(cohorts["paired_train"], cohorts["paired_eval"], with_geo=False,
                                     model_config=config, deadline=deadline, max_ram_bytes=8*1024**3)
        changed_eval = [dict(row, target=row["target"] * 1000) for row in cohorts["paired_eval"]]
        after = engine._fit_predict(cohorts["paired_train"], changed_eval, with_geo=False,
                                    model_config=config, deadline=deadline, max_ram_bytes=8*1024**3)
        self.assertEqual(before, after)

    def test_real_training_requires_exact_grant_before_export_read(self):
        args = ["--train", "--export", str(self.root / "not-opened.json"),
                "--receipt", str(self.root / "not-opened-receipt.json"),
                "--expected-export-sha256", "a" * 64,
                "--expected-receipt-sha256", "c" * 64,
                "--expected-key-fingerprint-sha256", "b" * 64]
        read_json = app._read_json
        def guard_export(path, max_bytes, **kwargs):
            if Path(path) in {self.export_path, self.receipt_path} or Path(path).name in {"not-opened.json", "not-opened-receipt.json"}:
                raise AssertionError("export read before grant")
            return read_json(path, max_bytes, **kwargs)
        with mock.patch.object(app, "_read_json", side_effect=guard_export), \
             contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
            app.main(args)
        self.assertEqual(caught.exception.code, 2)

    def _grant_fixture(self, *, verdict="APPROVE"):
        fixture_slug = hashlib.sha256(verdict.encode("utf-8")).hexdigest()[:10]
        fixture_root = self.root / f"grant-root-{fixture_slug}"
        governance = fixture_root / "docs/governance-reviews"
        governance.mkdir(parents=True)
        consumed = fixture_root / "trusted/consumed-grants"
        consumed.mkdir(parents=True)
        export_dir = fixture_root / "runtime/exports/p02-r8" / self.run_id
        export_dir.mkdir(parents=True)
        fixture_export = export_dir / "research-export.json"
        fixture_receipt = export_dir / "manifest.json"
        fixture_export.write_bytes(self.export_path.read_bytes())
        fixture_receipt.write_bytes(self.receipt_path.read_bytes())
        for relative in (*app.ARTIFACT_PATHS, "ml/p02/experiment-plan.json"):
            destination = fixture_root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes((app.ROOT / relative).read_bytes())
        review_reference = "docs/governance-reviews/synthetic-review.md"
        review_path = fixture_root / review_reference
        review_path.write_text(f"VERDICT: {verdict}\nSynthetic only.\n", encoding="utf-8")
        with mock.patch.object(app, "ROOT", fixture_root):
            _, _, plan_hash = app._load_plan_snapshot()
            artifact_hashes = app._artifact_snapshot_sha256(plan_hash)
        runtime_hash, runtime = app._runtime_snapshot()
        review_hash = hashlib.sha256(review_path.read_bytes()).hexdigest()
        decision = {"verdict": "APPROVE", "scope": "P02_CATBOOST_R8_RESEARCH_ONLY",
                    "review_reference": review_reference, "review_sha256": review_hash,
                    "artifact_sha256": artifact_hashes}
        decision_reference = "docs/governance-reviews/synthetic-decision.json"
        decision_path = fixture_root / decision_reference
        decision_path.write_text(json.dumps(decision), encoding="utf-8")
        decision_hash = hashlib.sha256(decision_path.read_bytes()).hexdigest()
        now = datetime.now(timezone.utc)
        run_id = self.run_id
        grant = {"status": "AUTHORIZED", "decision": "APPROVE", "scope": "P02_CATBOOST_R8_RESEARCH_ONLY",
                 "experiment_plan_sha256": plan_hash, "export_sha256": self.export_hash,
                 "receipt_sha256": hashlib.sha256(self.receipt_path.read_bytes()).hexdigest(),
                 "key_fingerprint_sha256": self.fingerprint, "limits": app.EXPECTED_GRANT_LIMITS,
                 "review_reference": review_reference, "review_sha256": review_hash,
                 "review_decision_reference": decision_reference,
                 "review_decision_sha256": decision_hash,
                 "artifact_sha256": artifact_hashes, "environment": app._environment_pins(),
                 "issued_utc": now.isoformat(), "expires_utc": (now + timedelta(hours=1)).isoformat(),
                 "grant_id": run_id,
                 "run_id": run_id,
                 "export_path": str(fixture_export.resolve()),
                 "receipt_path": str(fixture_receipt.resolve()),
                 "report_path": str((fixture_root / "docs/evidence/p02/catboost-experiment/reports/pending.json").resolve()),
                 "launcher_path": str(Path(app.sys.executable).resolve()),
                 "launcher_sha256": hashlib.sha256(Path(app.sys.executable).read_bytes()).hexdigest(),
                 "runtime_root": runtime["root"], "runtime_snapshot_sha256": runtime_hash}
        grant["report_path"] = str((fixture_root / f"docs/evidence/p02/catboost-experiment/reports/catboost-{grant['run_id']}.json").resolve())
        grant_path = fixture_root / "trusted/pending-grant.json"
        grant_path.write_text(json.dumps(grant), encoding="utf-8")
        return fixture_root, grant_path, grant

    def test_positive_grant_pins_approved_exact_snapshot_and_is_consumed_once(self):
        fixture_root, grant_path, grant = self._grant_fixture()
        grant_hash = hashlib.sha256(grant_path.read_bytes()).hexdigest()
        with mock.patch.object(app, "ROOT", fixture_root), \
             mock.patch.object(app, "TRUSTED_ADMISSION_ROOT", fixture_root / "trusted"), \
             mock.patch.object(app, "TRUSTED_GRANT_PATH", grant_path), \
             mock.patch.object(app, "TRUSTED_CONSUMED_PATH", fixture_root / "trusted/consumed-grants"), \
             mock.patch.object(app, "_verify_trusted_admission_acl"):
            verified, verified_hash = app._verify_execution_grant(
                expected_export_sha256=self.export_hash,
                expected_receipt_sha256=grant["receipt_sha256"],
                expected_key_fingerprint_sha256=self.fingerprint,
                plan_sha256=grant["experiment_plan_sha256"], expected_export_path=Path(grant["export_path"]),
                expected_receipt_path=Path(grant["receipt_path"]),
                expected_report_path=Path(grant["report_path"]))
            self.assertEqual(verified, grant)
            self.assertEqual(verified_hash, grant_hash)
            app._reserve_one_use_grant(verified, verified_hash)
            with self.assertRaisesRegex(app.PreflightError, "EXECUTION_GRANT_ALREADY_CONSUMED"):
                app._reserve_one_use_grant(verified, verified_hash)

    def test_reservation_rejects_changed_parsed_grant_id_even_when_bytes_hash_is_replayed(self):
        fixture_root, grant_path, grant = self._grant_fixture()
        changed = dict(grant)
        changed_id = "b" * 24 if grant["grant_id"] != "b" * 24 else "c" * 24
        changed["grant_id"] = changed["run_id"] = changed_id
        raw = grant_path.read_bytes()
        expected_hash = hashlib.sha256(raw).hexdigest()
        with mock.patch.object(app, "TRUSTED_ADMISSION_ROOT", fixture_root / "trusted"), \
             mock.patch.object(app, "TRUSTED_GRANT_PATH", grant_path), \
             mock.patch.object(app, "TRUSTED_CONSUMED_PATH", fixture_root / "trusted/consumed-grants"), \
             mock.patch.object(app, "_verify_trusted_admission_acl"), \
             mock.patch.object(app, "_read_json", return_value=(changed, raw)):
            with self.assertRaisesRegex(app.PreflightError, "TRUSTED_GRANT_CHANGED_BEFORE_RESERVATION"):
                app._reserve_one_use_grant(grant, expected_hash)
        self.assertFalse((fixture_root / "trusted/consumed-grants" / f"{changed_id}.json").exists())

    def test_trusted_store_acl_requires_caller_read_and_create_only_reservation(self):
        fixture_root = self.root / "protected-store-fixture"
        root = fixture_root / "store"; root.mkdir(parents=True)
        grant = root / "pending-grant.json"; grant.write_text("{}", encoding="utf-8")
        consumed = root / "consumed-grants"; consumed.mkdir()
        caller, system, admins = "S-1-5-21-100", "S-1-5-18", "S-1-5-32-544"
        def path_record(path, caller_rights):
            return {"path": str(path), "owner": system, "protected": True, "rules": [
                {"sid": system, "allow": True, "rights": 0x1F01FF, "inherited": False},
                {"sid": admins, "allow": True, "rights": 0x1F01FF, "inherited": False},
                {"sid": caller, "allow": True, "rights": caller_rights, "inherited": False},
            ]}
        expected = {"caller": caller, "paths": [path_record(root, 0x200A9),
                    path_record(grant, 0x200A9), path_record(consumed, 0x200AB)]}
        completed = mock.Mock(returncode=0, stdout=json.dumps(expected))
        with mock.patch.object(app, "TRUSTED_ADMISSION_ROOT", root), \
             mock.patch.object(app, "TRUSTED_ADMISSION_ANCHOR", fixture_root), \
             mock.patch.object(app, "TRUSTED_GRANT_PATH", grant), \
             mock.patch.object(app, "TRUSTED_CONSUMED_PATH", consumed), \
             mock.patch.object(app.os, "name", "nt"), mock.patch.object(app.subprocess, "run", return_value=completed):
            app._verify_trusted_admission_acl()
            expected["paths"][2]["rules"][2]["rights"] = 0x1F01FF
            completed.stdout = json.dumps(expected)
            with self.assertRaisesRegex(app.PreflightError, "TRUSTED_ADMISSION_ACL_UNVERIFIED"):
                app._verify_trusted_admission_acl()

    def test_fail_verdict_changed_snapshot_and_missing_grant_fail_closed(self):
        fixture_root, fail_path, fail_grant = self._grant_fixture(verdict="FAIL")
        with mock.patch.object(app, "ROOT", fixture_root), \
             mock.patch.object(app, "TRUSTED_ADMISSION_ROOT", fixture_root / "trusted"), \
             mock.patch.object(app, "TRUSTED_GRANT_PATH", fail_path), \
             mock.patch.object(app, "TRUSTED_CONSUMED_PATH", fixture_root / "trusted/consumed-grants"), \
             mock.patch.object(app, "_verify_trusted_admission_acl"):
            with self.assertRaisesRegex(app.PreflightError, "EXECUTION_REVIEW_NOT_APPROVED"):
                app._verify_execution_grant(expected_export_sha256=self.export_hash,
                                            expected_receipt_sha256=fail_grant["receipt_sha256"],
                                            expected_key_fingerprint_sha256=self.fingerprint,
                                            plan_sha256=fail_grant["experiment_plan_sha256"],
                                            expected_export_path=Path(fail_grant["export_path"]),
                                            expected_receipt_path=Path(fail_grant["receipt_path"]),
                                            expected_report_path=Path(fail_grant["report_path"]))
        approved_root, approved_path, approved = self._grant_fixture()
        changed = approved_root / "ml/p02/experiment_engine.py"
        changed.write_bytes(changed.read_bytes() + b"# changed after review\n")
        with mock.patch.object(app, "ROOT", approved_root), \
             mock.patch.object(app, "TRUSTED_ADMISSION_ROOT", approved_root / "trusted"), \
             mock.patch.object(app, "TRUSTED_GRANT_PATH", approved_path), \
             mock.patch.object(app, "TRUSTED_CONSUMED_PATH", approved_root / "trusted/consumed-grants"), \
             mock.patch.object(app, "_verify_trusted_admission_acl"):
            with self.assertRaisesRegex(app.PreflightError, "EXECUTION_GRANT_SCOPE_OR_PIN_MISMATCH"):
                app._verify_execution_grant(expected_export_sha256=self.export_hash,
                                            expected_receipt_sha256=approved["receipt_sha256"],
                                            expected_key_fingerprint_sha256=self.fingerprint,
                                            plan_sha256=approved["experiment_plan_sha256"],
                                            expected_export_path=Path(approved["export_path"]),
                                            expected_receipt_path=Path(approved["receipt_path"]),
                                            expected_report_path=Path(approved["report_path"]))
            approved_path.unlink()
            with self.assertRaises(app.PreflightError):
                app._verify_execution_grant(expected_export_sha256=self.export_hash,
                                             expected_receipt_sha256=approved["receipt_sha256"],
                                             expected_key_fingerprint_sha256=self.fingerprint,
                                             plan_sha256=approved["experiment_plan_sha256"],
                                             expected_export_path=Path(approved["export_path"]),
                                             expected_receipt_path=Path(approved["receipt_path"]),
                                             expected_report_path=Path(approved["report_path"]))

    def test_verdict_parser_rejects_lookalikes_and_contradictory_lines_after_rehash(self):
        for verdict in ("APPROVE-NOT-AUTHORIZED", "FAIL\nVERDICT: APPROVE", "APPROVE — authorized"):
            with self.subTest(verdict=verdict):
                fixture_root, trusted_path, grant = self._grant_fixture(verdict=verdict)
                with mock.patch.object(app, "ROOT", fixture_root), \
                     mock.patch.object(app, "TRUSTED_ADMISSION_ROOT", fixture_root / "trusted"), \
                     mock.patch.object(app, "TRUSTED_GRANT_PATH", trusted_path), \
                     mock.patch.object(app, "TRUSTED_CONSUMED_PATH", fixture_root / "trusted/consumed-grants"), \
                     mock.patch.object(app, "_verify_trusted_admission_acl"):
                    with self.assertRaisesRegex(app.PreflightError, "EXECUTION_REVIEW_NOT_APPROVED"):
                        app._verify_execution_grant(expected_export_sha256=self.export_hash,
                            expected_receipt_sha256=grant["receipt_sha256"],
                            expected_key_fingerprint_sha256=self.fingerprint,
                            plan_sha256=grant["experiment_plan_sha256"], expected_export_path=Path(grant["export_path"]),
                            expected_receipt_path=Path(grant["receipt_path"]),
                            expected_report_path=Path(grant["report_path"]))

    def test_trusted_grant_cannot_be_rebound_to_caller_selected_run_or_runtime(self):
        fixture_root, trusted_path, grant = self._grant_fixture()
        altered = dict(grant)
        altered_id = "a" * 24
        altered["grant_id"] = altered["run_id"] = altered_id
        altered["runtime_snapshot_sha256"] = "0" * 64
        trusted_path.write_text(json.dumps(altered), encoding="utf-8")
        with mock.patch.object(app, "ROOT", fixture_root), \
             mock.patch.object(app, "TRUSTED_ADMISSION_ROOT", fixture_root / "trusted"), \
             mock.patch.object(app, "TRUSTED_GRANT_PATH", trusted_path), \
             mock.patch.object(app, "TRUSTED_CONSUMED_PATH", fixture_root / "trusted/consumed-grants"), \
             mock.patch.object(app, "_verify_trusted_admission_acl"):
            with self.assertRaisesRegex(app.PreflightError, "EXECUTION_GRANT_SCOPE_OR_PIN_MISMATCH"):
                app._verify_execution_grant(expected_export_sha256=self.export_hash,
                    expected_receipt_sha256=grant["receipt_sha256"],
                    expected_key_fingerprint_sha256=self.fingerprint,
                    plan_sha256=grant["experiment_plan_sha256"],
                    expected_export_path=Path(grant["export_path"]),
                    expected_receipt_path=Path(grant["receipt_path"]),
                    expected_report_path=Path(grant["report_path"]))

    def test_train_without_supervisor_does_not_read_export(self):
        args = ["--train", "--export", str(self.root / "not-opened.json"),
                "--receipt", str(self.root / "not-opened-receipt.json"),
                "--expected-export-sha256", "a" * 64,
                "--expected-receipt-sha256", "c" * 64,
                "--expected-key-fingerprint-sha256", "b" * 64,
                "--output",
                "docs/evidence/p02/catboost-experiment/reports/should-not-exist.json"]
        stderr = io.StringIO()
        read_json = app._read_json
        def guard_export(path, max_bytes, **kwargs):
            if Path(path) in {self.export_path, self.receipt_path} or Path(path).name in {"not-opened.json", "not-opened-receipt.json"}:
                raise AssertionError("input read before supervisor")
            return read_json(path, max_bytes, **kwargs)
        with mock.patch.object(app, "_read_json", side_effect=guard_export), \
             contextlib.redirect_stderr(stderr):
            code = app.main(args)
        self.assertEqual(code, 2)
        self.assertIn("SUPERVISOR_ISOLATION_REVIEW_REQUIRED", stderr.getvalue())

    def test_cli_does_not_accept_caller_selected_grant_path(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
            app.main(["--train", "--grant", str(self.root / "attacker-grant.json")])
        self.assertEqual(caught.exception.code, 2)

    def test_rejects_changed_export_hash_and_schema_extension(self):
        code, _, _ = self._invoke(("--expected-export-sha256", "0" * 64))
        self.assertEqual(code, 2)
        self.document["primary_rows"][0]["extra"] = "must fail closed"
        self._write()
        code, _, _ = self._invoke()
        self.assertEqual(code, 2)

    def test_research_provenance_is_aggregated_without_group_identifiers(self):
        report = app.research_provenance(self.document)
        self.assertEqual(report["research_mode"], "R8_CROSS_SECTION_RESEARCH")
        self.assertIn("UNKNOWN_LEGACY_RESEARCH_ONLY", report["review_status_policy"])
        self.assertEqual(report["sensitivity_rows_excluded_from_fit"],
                         len(self.document["provisional_singleton_sensitivity_rows"]))
        serialized = json.dumps(report)
        self.assertNotIn(self.document["primary_rows"][0]["group_key"], serialized)
        self.assertNotIn("row_key", serialized)

    def test_training_switch_is_closed_before_any_ml_import(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
            app.main(["--train"])
        self.assertEqual(caught.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
