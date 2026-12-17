"""Offline signed one-use admission verifier for the synthetic P-02 canary.

This module is deliberately not wired into ``run_synthetic_canary``. A real
trust anchor and an external authenticated atomic ledger do not exist here.
"""
from __future__ import annotations

import base64
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import json
import re
from typing import Protocol


SCOPE = "P02_CATBOOST_SYNTHETIC_WIN32_CANARY"
RECORD_VERSION = 1
MAX_ENVELOPE_BYTES = 64 * 1024
MAX_PERMIT_LIFETIME = timedelta(minutes=15)
HASH_RE = re.compile(r"[a-f0-9]{64}\Z")
RUN_ID_RE = re.compile(r"[a-f0-9]{24}\Z")
UTC_TIMESTAMP_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z\Z")
SIGNATURE_RE = re.compile(r"[A-Za-z0-9_-]{86}\Z")
PAYLOAD_FIELDS = frozenset({
    "record_version", "scope", "plan_sha256", "runner_sha256",
    "independent_admission_review_sha256", "independent_admission_review_verdict",
    "run_id", "issued_at_utc", "expires_at_utc",
})
ENVELOPE_FIELDS = frozenset({"payload", "signature"})


class AdmissionError(RuntimeError):
    """Closed, stable error codes from offline admission validation."""


class AuthenticatedAtomicLedger(Protocol):
    """Injected client for a separately authenticated, atomic consume service.

    Implementations must authenticate using a machine/service identity that is
    independent of the workspace SID and must atomically reserve ``run_id``.
    A local file, callback backed by workspace storage, or same-SID directory
    is not a production implementation.
    """

    def consume_once(self, run_id: str, expires_at_utc: str,
                     payload_sha256: str) -> bool:
        """Return literal True for the single reservation, False on replay."""


@dataclass(frozen=True)
class VerifiedAdmission:
    scope: str
    run_id: str
    plan_sha256: str
    runner_sha256: str
    independent_admission_review_sha256: str
    payload_sha256: str
    issued_at_utc: str
    expires_at_utc: str


def _fail(code: str) -> None:
    raise AdmissionError(code)


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _reject_number(_value):
    raise ValueError("non-integer JSON number")


def _canonical_json(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def _parse_utc(value: object) -> datetime:
    if type(value) is not str or not UTC_TIMESTAMP_RE.fullmatch(value):
        _fail("ADMISSION_TIME_INVALID")
    try:
        parsed = datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        _fail("ADMISSION_TIME_INVALID")
    return parsed.replace(tzinfo=timezone.utc)


def verify_and_consume(envelope_bytes: bytes, *, issuer_public_key: bytes,
                       expected_plan_sha256: str, expected_runner_sha256: str,
                       independent_admission_review_sha256: str,
                       independent_admission_review_verdict: str,
                       run_id: str, ledger: AuthenticatedAtomicLedger,
                       now: datetime | None = None) -> VerifiedAdmission:
    """Verify exact synthetic-canary authority and atomically consume its ID.

    This function is an offline prototype only. Callers must source the public
    key from machine-protected configuration and provide a remotely authenticated
    ledger client before any native runtime could be considered.
    """
    if type(envelope_bytes) is not bytes or not envelope_bytes or len(envelope_bytes) > MAX_ENVELOPE_BYTES:
        _fail("ADMISSION_SIZE_INVALID")
    try:
        envelope = json.loads(envelope_bytes.decode("utf-8", "strict"),
                              object_pairs_hook=_unique_object,
                              parse_float=_reject_number, parse_constant=_reject_number)
    except Exception:
        _fail("ADMISSION_JSON_INVALID")
    try:
        # Canonical wire validation precedes schema and binding validation.
        if _canonical_json(envelope) != envelope_bytes:
            _fail("ADMISSION_JSON_NOT_CANONICAL")
    except AdmissionError:
        raise
    except Exception:
        _fail("ADMISSION_JSON_INVALID")
    if type(envelope) is not dict or set(envelope) != ENVELOPE_FIELDS:
        _fail("ADMISSION_ENVELOPE_INVALID")
    payload = envelope["payload"]
    if type(payload) is not dict or set(payload) != PAYLOAD_FIELDS:
        _fail("ADMISSION_PAYLOAD_INVALID")
    if (type(issuer_public_key) is not bytes or len(issuer_public_key) != 32
            or type(expected_plan_sha256) is not str or not HASH_RE.fullmatch(expected_plan_sha256)
            or type(expected_runner_sha256) is not str or not HASH_RE.fullmatch(expected_runner_sha256)
            or type(independent_admission_review_sha256) is not str
            or not HASH_RE.fullmatch(independent_admission_review_sha256)
            or independent_admission_review_verdict != "APPROVE"
            or type(run_id) is not str or not RUN_ID_RE.fullmatch(run_id)):
        _fail("ADMISSION_EXPECTED_BINDING_INVALID")
    if (type(payload["record_version"]) is not int or payload["record_version"] != RECORD_VERSION
            or payload["scope"] != SCOPE
            or payload["plan_sha256"] != expected_plan_sha256
            or payload["runner_sha256"] != expected_runner_sha256
            or payload["independent_admission_review_sha256"] != independent_admission_review_sha256
            or payload["independent_admission_review_verdict"] != "APPROVE"
            or payload["independent_admission_review_verdict"] != independent_admission_review_verdict
            or payload["run_id"] != run_id
            or any(type(payload[key]) is not str or not HASH_RE.fullmatch(payload[key])
                   for key in ("plan_sha256", "runner_sha256", "independent_admission_review_sha256"))
            or type(payload["run_id"]) is not str or not RUN_ID_RE.fullmatch(payload["run_id"])):
        _fail("ADMISSION_BINDING_MISMATCH")
    issued = _parse_utc(payload["issued_at_utc"])
    expires = _parse_utc(payload["expires_at_utc"])
    current = now if now is not None else datetime.now(timezone.utc)
    if type(current) is not datetime or current.tzinfo is None:
        _fail("ADMISSION_CLOCK_INVALID")
    current = current.astimezone(timezone.utc)
    if (issued > current or expires <= current or expires <= issued
            or expires - issued > MAX_PERMIT_LIFETIME):
        _fail("ADMISSION_EXPIRED_OR_INVALID_WINDOW")
    signature_text = envelope["signature"]
    if type(signature_text) is not str or not SIGNATURE_RE.fullmatch(signature_text):
        _fail("ADMISSION_SIGNATURE_INVALID")
    try:
        signature = base64.urlsafe_b64decode(signature_text + "==")
        if base64.urlsafe_b64encode(signature).decode("ascii").rstrip("=") != signature_text:
            _fail("ADMISSION_SIGNATURE_INVALID")
        canonical_payload = _canonical_json(payload)
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        try:
            Ed25519PublicKey.from_public_bytes(issuer_public_key).verify(signature, canonical_payload)
        except InvalidSignature:
            _fail("ADMISSION_SIGNATURE_INVALID")
    except AdmissionError:
        raise
    except Exception:
        _fail("ADMISSION_SIGNATURE_INVALID")
    payload_digest = hashlib.sha256(canonical_payload).hexdigest()
    consume = getattr(ledger, "consume_once", None)
    if not callable(consume):
        _fail("AUTHENTICATED_ATOMIC_LEDGER_UNAVAILABLE")
    try:
        consumed = consume(run_id, payload["expires_at_utc"], payload_digest)
    except Exception:
        _fail("AUTHENTICATED_ATOMIC_LEDGER_UNAVAILABLE")
    if consumed is not True:
        _fail("ADMISSION_REPLAY_OR_TOKEN_CONFLICT")
    return VerifiedAdmission(
        scope=SCOPE, run_id=run_id, plan_sha256=expected_plan_sha256,
        runner_sha256=expected_runner_sha256,
        independent_admission_review_sha256=independent_admission_review_sha256,
        payload_sha256=payload_digest, issued_at_utc=payload["issued_at_utc"],
        expires_at_utc=payload["expires_at_utc"],
    )
