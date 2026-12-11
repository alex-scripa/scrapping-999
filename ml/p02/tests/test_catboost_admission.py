"""Offline signed-admission prototype tests; no trust service is provisioned."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import base64
import json
import threading
import unittest
from unittest import mock

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from ml.p02 import catboost_admission as admission
from ml.p02 import catboost_win32_supervisor as supervisor


class FixtureAtomicLedger:
    """In-memory test fixture only; it is not an authenticated production ledger."""

    def __init__(self):
        self.lock = threading.Lock()
        self.consumed = {}
        self.calls = 0

    def consume_once(self, run_id: str, expires_at_utc: str, payload_sha256: str) -> bool:
        with self.lock:
            self.calls += 1
            if run_id in self.consumed:
                return False
            self.consumed[run_id] = (expires_at_utc, payload_sha256)
            return True


class UnavailableLedger:
    def consume_once(self, *_args):
        raise ConnectionError("fixture ledger unavailable")


class CatBoostAdmissionOfflineTests(unittest.TestCase):
    def setUp(self):
        self.private = Ed25519PrivateKey.generate()
        self.public = self.private.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        self.now = datetime(2026, 11, 8, 12, 0, 0, tzinfo=timezone.utc)
        self.plan = "a" * 64
        self.runner = "b" * 64
        self.review = "c" * 64
        self.run_id = "d" * 24
        self.ledger = FixtureAtomicLedger()

    def _envelope(self, **changes):
        payload = {
            "record_version": 1,
            "scope": admission.SCOPE,
            "plan_sha256": self.plan,
            "runner_sha256": self.runner,
            "independent_admission_review_sha256": self.review,
            "independent_admission_review_verdict": "APPROVE",
            "run_id": self.run_id,
            "issued_at_utc": "2026-11-08T11:59:00Z",
            "expires_at_utc": "2026-11-08T12:05:00Z",
        }
        payload.update(changes)
        canonical_payload = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                                       ensure_ascii=False, allow_nan=False).encode("utf-8")
        signature = base64.urlsafe_b64encode(self.private.sign(canonical_payload)).decode("ascii").rstrip("=")
        envelope = {"payload": payload, "signature": signature}
        return json.dumps(envelope, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=False, allow_nan=False).encode("utf-8")

    def _verify(self, envelope=None, *, ledger=None, **expected):
        return admission.verify_and_consume(
            self._envelope() if envelope is None else envelope,
            issuer_public_key=self.public,
            expected_plan_sha256=expected.get("plan", self.plan),
            expected_runner_sha256=expected.get("runner", self.runner),
            independent_admission_review_sha256=expected.get("review", self.review),
            independent_admission_review_verdict=expected.get("verdict", "APPROVE"),
            run_id=expected.get("run_id", self.run_id),
            ledger=self.ledger if ledger is None else ledger, now=self.now)

    def test_valid_synthetic_permit_binds_pins_review_scope_and_consumes_once(self):
        result = self._verify()
        self.assertEqual(result.scope, "P02_CATBOOST_SYNTHETIC_WIN32_CANARY")
        self.assertEqual(result.run_id, self.run_id)
        self.assertEqual(result.plan_sha256, self.plan)
        self.assertEqual(result.runner_sha256, self.runner)
        self.assertEqual(result.independent_admission_review_sha256, self.review)
        self.assertEqual(len(result.payload_sha256), 64)
        self.assertEqual(self.ledger.calls, 1)
        with self.assertRaisesRegex(admission.AdmissionError, "ADMISSION_REPLAY_OR_TOKEN_CONFLICT"):
            self._verify()

    def test_wrong_scope_plan_runner_review_verdict_and_run_id_fail_before_ledger(self):
        cases = [
            (self._envelope(scope="P02_R24_COUNT_ONLY"), {}, "ADMISSION_BINDING_MISMATCH"),
            (self._envelope(), {"plan": "e" * 64}, "ADMISSION_BINDING_MISMATCH"),
            (self._envelope(), {"runner": "f" * 64}, "ADMISSION_BINDING_MISMATCH"),
            (self._envelope(), {"review": "1" * 64}, "ADMISSION_BINDING_MISMATCH"),
            (self._envelope(independent_admission_review_verdict="CHANGES_REQUIRED"), {},
             "ADMISSION_BINDING_MISMATCH"),
            (self._envelope(), {"verdict": "CHANGES_REQUIRED"}, "ADMISSION_EXPECTED_BINDING_INVALID"),
            (self._envelope(), {"run_id": "2" * 24}, "ADMISSION_BINDING_MISMATCH"),
        ]
        for raw, expected, error in cases:
            with self.subTest(expected=expected, scope=raw[:35]):
                with self.assertRaisesRegex(admission.AdmissionError, error):
                    self._verify(raw, **expected)
        self.assertEqual(self.ledger.calls, 0)

    def test_expired_future_issued_and_overlong_permits_fail_before_ledger(self):
        cases = [
            self._envelope(expires_at_utc="2026-11-08T11:59:59Z"),
            self._envelope(issued_at_utc="2026-11-08T12:00:01Z"),
            self._envelope(expires_at_utc="2026-11-08T12:20:00Z"),
        ]
        for raw in cases:
            with self.subTest(envelope=raw[-60:]):
                with self.assertRaisesRegex(admission.AdmissionError, "ADMISSION_EXPIRED_OR_INVALID_WINDOW"):
                    self._verify(raw)
        self.assertEqual(self.ledger.calls, 0)

    def test_signed_fullwidth_utc_digit_is_rejected_before_ledger(self):
        raw = self._envelope(expires_at_utc="2026-11-08T12:0５:00Z")
        with self.assertRaisesRegex(admission.AdmissionError, "ADMISSION_TIME_INVALID"):
            self._verify(raw)
        self.assertEqual(self.ledger.calls, 0)

    def test_duplicate_keys_noncanonical_json_and_nonfinite_values_fail_closed(self):
        valid = self._envelope()
        duplicate = valid[:-1] + b',"signature":"' + json.loads(valid)["signature"].encode() + b'"}'
        pretty = json.dumps(json.loads(valid), indent=2).encode("utf-8")
        noncanonical_wrong_binding = self._envelope(record_version=2) + b" "
        for raw, error in (
            (duplicate, "ADMISSION_JSON_INVALID"),
            (pretty, "ADMISSION_JSON_NOT_CANONICAL"),
            (noncanonical_wrong_binding, "ADMISSION_JSON_NOT_CANONICAL"),
            (b'{"payload":NaN,"signature":"' + b"A" * 86 + b'"}', "ADMISSION_JSON_INVALID"),
        ):
            with self.subTest(raw_prefix=raw[:30], expected=error):
                with self.assertRaisesRegex(admission.AdmissionError, error):
                    self._verify(raw)
        self.assertEqual(self.ledger.calls, 0)

    def test_bad_signature_and_unavailable_ledger_fail_closed(self):
        raw = self._envelope()
        malformed_signature = json.loads(raw)
        malformed_signature["signature"] = "A" * 86
        bad_signature = json.dumps(malformed_signature, sort_keys=True, separators=(",", ":")).encode()
        with self.assertRaisesRegex(admission.AdmissionError, "ADMISSION_SIGNATURE_INVALID"):
            self._verify(bad_signature)
        modified = bytearray(raw)
        offset = modified.find(self.plan.encode("ascii"))
        modified[offset] = ord("e")
        with self.assertRaisesRegex(admission.AdmissionError, "ADMISSION_BINDING_MISMATCH"):
            self._verify(bytes(modified))
        with self.assertRaisesRegex(admission.AdmissionError, "AUTHENTICATED_ATOMIC_LEDGER_UNAVAILABLE"):
            self._verify(raw, ledger=UnavailableLedger())
        self.assertEqual(self.ledger.calls, 0)

    def test_concurrent_consumers_reserve_exactly_once(self):
        raw = self._envelope()
        def consume(_index):
            try:
                return self._verify(raw)
            except admission.AdmissionError:
                return None
        with ThreadPoolExecutor(max_workers=16) as pool:
            results = list(pool.map(consume, range(32)))
        self.assertEqual(sum(result is not None for result in results), 1)
        self.assertEqual(self.ledger.calls, 32)
        self.assertEqual(len(self.ledger.consumed), 1)

    def test_fixture_permit_never_opens_production_win32_gate(self):
        verified = self._verify()
        self.assertEqual(verified.run_id, self.run_id)
        with mock.patch.object(supervisor, "_plan", return_value={"plan_sha256": self.plan}), \
                mock.patch.object(supervisor, "_win_dlls") as win32:
            with self.assertRaisesRegex(supervisor.SupervisorError,
                                        "TRUSTED_ISSUER_AND_REPLAY_LEDGER_UNCONFIGURED"):
                supervisor.run_synthetic_canary(self.run_id)
        win32.assert_not_called()


if __name__ == "__main__":
    unittest.main()
