"""R24 count-only runtime controller; exact R23 isolation and cleanup primitives."""
from __future__ import annotations

import argparse
import base64
import ctypes
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time

try:
    import msvcrt
except ImportError:
    msvcrt = None

try:
    from scripts import p02_r8_pair_count_controller_r1 as package
    from scripts import p02_r8_research_export_controller_r23 as r23
except ModuleNotFoundError:
    import p02_r8_pair_count_controller_r1 as package
    import p02_r8_research_export_controller_r23 as r23

ROOT = package.ROOT
PACKAGE = package.PACKAGE
CONTRACT_PATH = package.CONTRACT
R24_EVIDENCE = PACKAGE
OUTPUT_ROOT_REL = Path("runtime/exports/p02-r8-count")
POSTGRES_ID = r23.POSTGRES_ID
WORKER_ID = r23.WORKER_ID
TOKEN_RE = re.compile(r"[a-f0-9]{24}\Z")
ID_RE = re.compile(r"[a-f0-9]{64}\Z")
WORKING_DATABASE_ID = "cb5e08bf74615e5069315a9d8d6116cb50d638014c2757805a2437a155d8e5d7"
DOCKER_EXE = Path(r"C:\Program Files\Docker\Docker\resources\bin\docker.exe")
POWERSHELL_EXE = Path(r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe")
SEGMENT_COUNTS = {
    "apartment_sale": 42541, "apartment_rent_daily": 3203, "apartment_rent_monthly": 16463,
    "house_sale": 11009, "house_rent_daily": 230, "house_rent_monthly": 1252,
}
COUNT_RESULT_NAME = "candidate-pair-count.json"
FAILURE_NAME = "worker-failure.json"
MAX_RESULT_BYTES = 4096
MAX_FAILURE_BYTES = 512
WORKER_SHM_BYTES = 67_108_864
TRUSTED_COORDINATOR_ISSUER_CONFIGURED = False
# FileSystemRights that permit changing/replacing the executable or its path.
HOST_MUTATION_RIGHTS_MASK = (0x00000002 | 0x00000004 | 0x00000010 | 0x00000100 |
                            0x00000040 | 0x00010000 | 0x00040000 | 0x00080000 |
                            0x10000000 | 0x40000000)
COUNT_SEMANTICS = "R6_ADDRESS_AND_COORDINATE_BLOCK_UNION_BEFORE_REASON_FILTER"
COUNT_PHASES = frozenset({"count_authorize", "worker_count_wait", "count_result_validate",
                          "count_result_publish", "count_failure_diagnostic",
                          "count_source_mounts_precount", "postgres_tmpfs_precount", "worker_tmpfs_precount"})
r23.DOCKER_PHASES = r23.DOCKER_PHASES | COUNT_PHASES


class RuntimeControllerError(RuntimeError):
    pass


def _error(code: str) -> None:
    raise RuntimeControllerError(code)


def _require_trusted_issuance_boundary() -> None:
    # No Coordinator signature trust anchor or externally protected replay store
    # is provisioned in this scope. Workspace JSON provenance is not authority.
    if not TRUSTED_COORDINATOR_ISSUER_CONFIGURED:
        _error("TRUSTED_COORDINATOR_ISSUANCE_BOUNDARY_UNCONFIGURED")


SIGNED_ADMISSION_FIELDS = {"record_version", "scope", "contract_sha256", "artifact_sha256",
                           "independent_review_sha256", "independent_review_verdict",
                           "run_token", "issued_at_utc", "expires_at_utc"}


def _unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def verify_signed_one_use_admission(envelope_bytes: bytes, *, issuer_public_key: bytes,
                                    contract_sha256: str, artifact_sha256: dict,
                                    independent_review_sha256: str, run_token: str,
                                    consume_once, now: datetime | None = None) -> dict:
    """Verify a signed R24 permit and atomically consume it in an injected ledger.

    This is a verifiable offline boundary. Production wiring intentionally remains
    disabled until a protected machine trust anchor and external ledger are provisioned.
    """
    if not isinstance(envelope_bytes, bytes) or len(envelope_bytes) > 256 * 1024:
        _error("SIGNED_ADMISSION_SIZE_INVALID")
    try:
        envelope = json.loads(envelope_bytes.decode("utf-8", "strict"),
                              object_pairs_hook=_unique_json_object)
    except Exception:
        _error("SIGNED_ADMISSION_JSON_INVALID")
    if not isinstance(envelope, dict) or set(envelope) != {"payload", "signature"}:
        _error("SIGNED_ADMISSION_ENVELOPE_INVALID")
    payload = envelope["payload"]
    if not isinstance(payload, dict) or set(payload) != SIGNED_ADMISSION_FIELDS:
        _error("SIGNED_ADMISSION_PAYLOAD_INVALID")
    if (type(payload.get("record_version")) is not int or payload.get("record_version") != 1
            or payload.get("scope") != "P02_R24_COUNT_ONLY"
            or payload.get("contract_sha256") != contract_sha256
            or payload.get("artifact_sha256") != artifact_sha256
            or payload.get("independent_review_sha256") != independent_review_sha256
            or payload.get("independent_review_verdict") != "APPROVE"
            or payload.get("run_token") != run_token or not TOKEN_RE.fullmatch(run_token)):
        _error("SIGNED_ADMISSION_SCOPE_OR_PROVENANCE_MISMATCH")
    try:
        issued = datetime.fromisoformat(payload["issued_at_utc"].replace("Z", "+00:00"))
        expires = datetime.fromisoformat(payload["expires_at_utc"].replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError):
        _error("SIGNED_ADMISSION_TIME_INVALID")
    now = now or datetime.now(timezone.utc)
    if (issued.tzinfo is None or expires.tzinfo is None or now.tzinfo is None
            or issued > now or expires <= now or expires <= issued):
        _error("SIGNED_ADMISSION_EXPIRED_OR_NOT_YET_VALID")
    try:
        signature_text = envelope["signature"]
        if not isinstance(signature_text, str) or len(signature_text) > 256:
            raise ValueError("signature encoding")
        signature = base64.b64decode(signature_text + "=" * (-len(signature_text) % 4),
                                     altchars=b"-_", validate=True)
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                               ensure_ascii=False).encode("utf-8")
        Ed25519PublicKey.from_public_bytes(issuer_public_key).verify(signature, canonical)
    except Exception:
        _error("SIGNED_ADMISSION_SIGNATURE_INVALID")
    payload_digest = hashlib.sha256(canonical).hexdigest()
    try:
        consumed = consume_once(run_token, expires, payload_digest)
    except Exception:
        _error("PROTECTED_REPLAY_LEDGER_UNAVAILABLE")
    if consumed is not True:
        _error("SIGNED_ADMISSION_REPLAY_OR_TOKEN_CONFLICT")
    return payload


def host_acl_has_untrusted_mutation(owner_sid: str, rules: list[dict],
                                    protected_sids: set[str]) -> bool:
    """Return True if an effective allow ACE permits an untrusted mutation."""
    if owner_sid not in protected_sids:
        return True
    for rule in rules:
        try:
            rights = int(rule["rights"])
        except (KeyError, TypeError, ValueError):
            return True
        if (rule.get("type") == "Allow" and rule.get("sid") not in protected_sids
                and rights & HOST_MUTATION_RIGHTS_MASK):
            return True
    return False


def _docker_invocation(args: list[str], environment: dict[str, str] | None = None) -> tuple[list[str], dict[str, str]]:
    if (not isinstance(args, list) or any(not isinstance(x, str) or "\x00" in x for x in args)
            or any(WORKING_DATABASE_ID in x for x in args)):
        _error("DOCKER_ARGUMENT_OR_WORKING_DATABASE_DENIED")
    source = os.environ if environment is None else environment
    safe = {key: source[key] for key in ("SystemRoot", "WINDIR", "TEMP", "TMP", "USERPROFILE") if key in source}
    safe["PATH"] = r"C:\Program Files\Docker\Docker\resources\bin;C:\Windows\System32"
    for name in ("DOCKER_HOST", "DOCKER_CONTEXT", "DOCKER_CONFIG", "DOCKER_CLI_PLUGIN_EXTRA_DIRS"):
        safe.pop(name, None)
    return [str(DOCKER_EXE), "--host", r"npipe:////./pipe/dockerDesktopLinuxEngine", *args], safe


def validate_engine_mem_total(raw: str, minimum: int) -> int:
    if not isinstance(raw, str) or not re.fullmatch(r"[0-9]{1,14}", raw):
        _error("DOCKER_ENGINE_MEMORY_REPORT_INVALID")
    observed = int(raw)
    if observed < minimum:
        _error("DOCKER_ENGINE_MEMORY_BELOW_REVIEWED_MINIMUM")
    return observed


def _expected_sources(contract: dict, token: str, output_dir: Path) -> dict[str, dict[str, Path]]:
    control = output_dir.parent / f".control-{token}"
    return {
        "postgres": {
            "/input/source.dump": ROOT / contract["input"]["path"],
            "/runner/pg_hba.conf": PACKAGE / "pg_hba.conf",
            "/runner/create_reader.sql": PACKAGE / "create_reader.sql",
            "/docker-entrypoint-initdb.d/10-create-reader.sh": PACKAGE / "10-create-reader.sh",
            "/run/secrets/bootstrap-db-password": output_dir.parent / f".control-{token}" / "bootstrap-db-password",
            "/run/secrets/reader-db-password": control / "reader-db-password",
        },
        "worker": {
            "/runner/p02_r8_research_export_r6.py": ROOT / "scripts/p02_r8_research_export_r6.py",
            "/runner/p02_r8_candidate_pair_counter_r1.py": ROOT / "scripts/p02_r8_candidate_pair_counter_r1.py",
            "/runner/p02_r8_pair_count_worker_r1.py": ROOT / "scripts/p02_r8_pair_count_worker_r1.py",
            "/runner/p02_r8_export_worker_r8.py": ROOT / "scripts/p02_r8_export_worker_r8.py",
            "/runner/r8_schema_guard_select.sql": PACKAGE / "r8_schema_guard_select.sql",
            "/runner/r8_candidate_projection_select.sql": PACKAGE / "r8_candidate_projection_select.sql",
            "/run/secrets/reader-db-password": control / "reader-db-password",
            "/run/control": control / "worker-control",
            "/output": output_dir,
        },
    }


def _expected_mount_destinations(role: str) -> set[str]:
    if role == "postgres":
        return {"/input/source.dump", "/runner/pg_hba.conf", "/runner/create_reader.sql",
                "/docker-entrypoint-initdb.d/10-create-reader.sh", "/run/secrets/bootstrap-db-password",
                "/run/secrets/reader-db-password"}
    return {"/runner/p02_r8_research_export_r6.py", "/runner/p02_r8_candidate_pair_counter_r1.py",
            "/runner/p02_r8_pair_count_worker_r1.py", "/runner/p02_r8_export_worker_r8.py",
            "/runner/r8_schema_guard_select.sql", "/runner/r8_candidate_projection_select.sql",
            "/run/secrets/reader-db-password", "/run/control", "/output"}


def _check_container_view(view: dict, cid: str, role: str, labels: dict, network_mode: str,
                          contract: dict, sources: dict[str, Path], status: str = "created") -> None:
    config = view.get("Config") or {}
    host = view.get("HostConfig") or {}
    caps = contract["resource_caps"]
    memory = caps["postgres_memory_bytes"] if role == "postgres" else caps["worker_memory_bytes"]
    cpu = caps["postgres_cpus"] if role == "postgres" else caps["worker_cpus"]
    pids = caps["postgres_pids"] if role == "postgres" else caps["worker_pids"]
    shm_bytes = caps["shm_bytes"] if role == "postgres" else WORKER_SHM_BYTES
    entrypoint = ["docker-entrypoint.sh"] if role == "postgres" else ["python"]
    command = (["postgres", "-c", "listen_addresses=127.0.0.1,::1", "-c", "hba_file=/runner/pg_hba.conf",
                "-c", "password_encryption=scram-sha-256"] if role == "postgres" else
               ["-u", "/runner/p02_r8_pair_count_worker_r1.py", "--run"])
    mounts = view.get("Mounts") or []
    destinations = [m.get("Destination") for m in mounts if isinstance(m, dict)]
    network_ports = (view.get("NetworkSettings") or {}).get("Ports") or {}
    no_ports = (host.get("PortBindings") in (None, {})
                and all(value in (None, []) for value in network_ports.values()))
    expected_tmpfs = ({"/var/lib/postgresql/data": "rw,noexec,nosuid,nodev,size=10737418240",
                       "/var/run/postgresql": "rw,noexec,nosuid,nodev,size=67108864",
                       "/tmp": "rw,noexec,nosuid,nodev,size=536870912"} if role == "postgres" else
                      {"/tmp": "rw,noexec,nosuid,nodev,size=536870912"})
    if (view.get("Id") != cid or view.get("Image") != (POSTGRES_ID if role == "postgres" else WORKER_ID)
            or (view.get("State") or {}).get("Status") != status
            or not r23._labels_match(role, config.get("Labels"), labels)
            or host.get("NetworkMode") != network_mode or not no_ports
            or host.get("ReadonlyRootfs") is not True or host.get("Memory") != memory
            or host.get("MemorySwap") != memory or host.get("NanoCpus") != int(cpu * 1_000_000_000)
            or host.get("PidsLimit") != pids
            or host.get("ShmSize") != shm_bytes
            or config.get("User") != ("" if role == "postgres" else "65534:65534")
            or host.get("RestartPolicy", {}).get("Name") != "no"
            or host.get("LogConfig", {}).get("Type") != "none"
            or not r23._capability_contract_matches(view, role)
            or (host.get("SecurityOpt") or []) != ["no-new-privileges:true"]
            or config.get("Entrypoint") != entrypoint or config.get("Cmd") != command
            or host.get("Tmpfs") != expected_tmpfs
            or (config.get("Healthcheck") or {}).get("Test") != ["NONE"]
            or len(destinations) != len(set(destinations))
            or set(destinations) != _expected_mount_destinations(role)):
        _error("COUNT_CONTAINER_CONTRACT_MISMATCH")
    for mount in mounts:
        destination = mount.get("Destination")
        expected = sources.get(destination)
        should_write = role == "worker" and destination == "/output"
        if (mount.get("Type") != "bind" or mount.get("RW") is not should_write or expected is None
                or not r23._docker_source_matches(mount.get("Source", ""), expected)):
            _error("COUNT_MOUNT_SOURCE_OR_MODE_MISMATCH")
    env = config.get("Env") or []
    env_map = {}
    env_names = []
    for item in env:
        if not isinstance(item, str) or not item:
            _error("COUNT_ENVIRONMENT_INVALID")
        key, sep, value = item.partition("=")
        if not key or key in env_names or (sep and not value):
            _error("COUNT_ENVIRONMENT_INVALID")
        env_names.append(key)
        if sep:
            env_map[key] = value
    if role == "postgres":
        expected_env = {"POSTGRES_USER": "p02_bootstrap", "POSTGRES_DB": "p02_export",
                        "POSTGRES_PASSWORD_FILE": "/run/secrets/bootstrap-db-password"}
        allowed = r23.INSPECT_IMAGE_ENV_NAMES["postgres"] | set(expected_env)
    else:
        expected_env = {"P02_R8_CONTRACT_SHA256": labels["org.openai.codex.p02.count.contract"],
                        "P02_R8_INPUT_SHA256": labels["org.openai.codex.p02.count.input"]}
        allowed = r23.INSPECT_IMAGE_ENV_NAMES["worker"] | set(expected_env)
    if (any(env_names.count(k) != 1 or env_map.get(k) != v for k, v in expected_env.items())
            or set(env_names) - allowed
            or any(re.search(r"PASSWORD|SECRET|TOKEN|DATABASE_URL|HMAC", key, re.I)
                   and key != "POSTGRES_PASSWORD_FILE" for key in env_names)):
        _error("COUNT_ENVIRONMENT_CONTRACT_MISMATCH")


def validate_count_result(path: Path, contract: dict) -> dict:
    maximum = contract["input"]["expected_total_rows"]
    if not path.is_file() or path.is_symlink() or path.stat().st_size > MAX_RESULT_BYTES:
        _error("COUNT_RESULT_MISSING_OR_OVERSIZED")
    raw = path.read_bytes()
    try:
        value = json.loads(raw)
    except Exception:
        _error("COUNT_RESULT_INVALID_JSON")
    fields = {"record_version", "status", "count_semantics", "input_sha256", "source_rows",
              "source_bytes", "source_counts_by_segment", "candidate_pair_count", "exact_total",
              "count_elapsed_seconds", "resource_budgets_passed"}
    if (not isinstance(value, dict) or set(value) != fields
            or type(value.get("record_version")) is not int or value["record_version"] != 1
            or value.get("status") != "COUNT_RESULT_STAGED"
            or value.get("count_semantics") != COUNT_SEMANTICS
            or value.get("input_sha256") != contract["input"]["sha256"]
            or type(value.get("source_rows")) is not int or value["source_rows"] != maximum
            or type(value.get("source_bytes")) is not int or not 0 < value["source_bytes"] <= contract["resource_caps"]["maximum_raw_row_bytes_total"]
            or value.get("source_counts_by_segment") != contract["input"]["expected_segment_rows"]
            or type(value.get("candidate_pair_count")) is not int
            or not 0 <= value["candidate_pair_count"] <= maximum * (maximum - 1) // 2
            or value.get("exact_total") is not True
            or type(value.get("count_elapsed_seconds")) not in (float, int)
            or not 0 <= value["count_elapsed_seconds"] <= contract["count_budgets"]["maximum_count_stage_seconds"]
            or value.get("resource_budgets_passed") is not True):
        _error("COUNT_RESULT_SCHEMA_OR_COMPLETENESS_MISMATCH")
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii")
    if canonical != raw:
        _error("COUNT_RESULT_CANONICAL_FORM_MISMATCH")
    return value


class CountDockerRuntime(r23.DockerRuntime):
    """R23 fixed Docker, ACL and cleanup adapter with R24 count-only mounts."""

    def _run(self, args: list[str], seconds: int = 30, cap: int = 4096) -> str:
        if getattr(self, "host_execution_boundary", None) != "PASS_CURRENT_INVOCATION_ONLY":
            _error("HOST_EXECUTION_BOUNDARY_NOT_VERIFIED")
        command, child_env = _docker_invocation(args)
        started = time.monotonic()
        phase = r23._safe_phase(self.current_phase)
        effective_deadline = self.deadline if self.cleanup_mode else self.deadline - 120
        timeout = min(float(seconds), effective_deadline - started)
        if timeout <= 0:
            _error("TOTAL_RUNTIME_BUDGET_EXHAUSTED")
        try:
            process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                       stderr=subprocess.DEVNULL, env=child_env)
        except OSError:
            self._record_docker_failure(phase, started, "UNCLASSIFIED")
            _error("BOUNDED_DOCKER_OPERATION_FAILED")
        output = bytearray()
        overflow = threading.Event()
        reader_errors: list[BaseException] = []
        def drain() -> None:
            try:
                assert process.stdout is not None
                while True:
                    remaining = cap - len(output)
                    chunk = process.stdout.read(min(65536, max(1, remaining + 1)))
                    if not chunk:
                        break
                    if len(chunk) > remaining:
                        overflow.set(); process.kill(); break
                    output.extend(chunk)
            except BaseException as exc:
                reader_errors.append(exc); process.kill()
        reader = threading.Thread(target=drain, name="r24-docker-stdout", daemon=True)
        reader.start()
        deadline = min(started + timeout, effective_deadline)
        timed_out = False
        while process.poll() is None:
            if overflow.is_set():
                break
            if time.monotonic() >= deadline:
                timed_out = True; process.kill(); break
            time.sleep(0.01)
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill(); process.wait()
        reader.join(timeout=5)
        if reader.is_alive() or reader_errors:
            process.kill()
            self._record_docker_failure(phase, started, "OUTPUT_CAPTURE_FAILED", process.returncode)
            _error("DOCKER_OUTPUT_CAPTURE_FAILED")
        if timed_out or overflow.is_set():
            category = "TIMEOUT" if timed_out else "OUTPUT_LIMIT_EXCEEDED"
            self._record_docker_failure(phase, started, category, process.returncode)
            _error("BOUNDED_DOCKER_OPERATION_FAILED")
        if process.returncode != 0:
            self._record_docker_failure(phase, started, "NONZERO_UNCLASSIFIED", process.returncode)
            _error("BOUNDED_DOCKER_OPERATION_FAILED")
        try:
            return bytes(output).decode("utf-8", "strict").strip()
        except UnicodeError:
            self._record_docker_failure(phase, started, "OUTPUT_ENCODING_INVALID", process.returncode)
            _error("DOCKER_OUTPUT_ENCODING_INVALID")

    def verify_host_execution_boundary(self) -> None:
        if os.name != "nt":
            _error("WINDOWS_HOST_TRUST_CHECK_REQUIRED")
        trusted_paths = [DOCKER_EXE, POWERSHELL_EXE]
        for executable in (DOCKER_EXE, POWERSHELL_EXE):
            cursor = executable.parent
            while True:
                if cursor not in trusted_paths:
                    trusted_paths.append(cursor)
                parent = cursor.parent
                if parent == cursor:
                    break
                cursor = parent
        for path in trusted_paths:
            r23.reject_reparse_path(path)
            if not path.exists() or path.resolve(strict=True) != path:
                _error("HOST_EXECUTABLE_PATH_UNTRUSTED")
        encoded_paths = ",".join(base64.b64encode(str(path).encode("utf-16le")).decode("ascii")
                                   for path in trusted_paths)
        script = f"""
$ErrorActionPreference = 'Stop'
$paths = '{encoded_paths}'.Split(',') | ForEach-Object {{ [Text.Encoding]::Unicode.GetString([Convert]::FromBase64String($_)) }}
$protectedOwners = @('S-1-5-18','S-1-5-32-544',[Security.Principal.NTAccount]::new('NT SERVICE\\TrustedInstaller').Translate([Security.Principal.SecurityIdentifier]).Value)
$mutationMask = [int64](2 -bor 4 -bor 16 -bor 256 -bor 64 -bor 65536 -bor 262144 -bor 524288 -bor 268435456 -bor 1073741824)
foreach ($path in $paths) {{
  $acl = Get-Acl -LiteralPath $path -ErrorAction Stop
  $owner = $acl.GetOwner([Security.Principal.SecurityIdentifier]).Value
  if ($owner -notin $protectedOwners) {{ throw 'HOST_EXECUTABLE_OWNER_UNTRUSTED' }}
  foreach ($rule in $acl.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier])) {{
    $rights = [int64]$rule.FileSystemRights
    if ($rule.AccessControlType -eq [Security.AccessControl.AccessControlType]::Allow -and
        (($rights -band $mutationMask) -ne 0) -and
        ($rule.IdentityReference.Value -notin $protectedOwners)) {{ throw 'HOST_EXECUTABLE_MUTATION_ACL_UNTRUSTED' }}
  }}
}}
'HOST_TRUST_PASS'
"""
        safe_env = {key: os.environ[key] for key in ("SystemRoot", "WINDIR", "TEMP", "TMP", "USERPROFILE")
                    if key in os.environ}
        safe_env["PATH"] = r"C:\Windows\System32"
        try:
            result = subprocess.run([str(POWERSHELL_EXE), "-NoProfile", "-NonInteractive", "-Command", script],
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                timeout=10, check=False, env=safe_env)
        except Exception:
            _error("HOST_TRUST_PROBE_FAILED")
        if result.returncode != 0 or result.stdout.decode("utf-8", "replace").strip() != "HOST_TRUST_PASS":
            _error("HOST_EXECUTION_BOUNDARY_UNVERIFIED")
        self.host_execution_boundary = "PASS_CURRENT_INVOCATION_ONLY"

    def _run_acl(self, path: Path, *, set_acl: bool, directory: bool | None = None) -> None:
        r23.reject_reparse_path(path)
        if directory is None:
            directory = path.is_dir()
        encoded = base64.b64encode(str(Path(os.path.abspath(path))).encode("utf-16le")).decode("ascii")
        inherit = "$true" if directory else "$false"
        script = f"""
$ErrorActionPreference = 'Stop'
$p = [Text.Encoding]::Unicode.GetString([Convert]::FromBase64String('{encoded}'))
$currentSid = [Security.Principal.WindowsIdentity]::GetCurrent().User
$systemSid = [Security.Principal.SecurityIdentifier]::new('S-1-5-18')
function Get-AclSummary($acl) {{
  $rows = @($acl.GetAccessRules($true, $true, [Security.Principal.SecurityIdentifier]) | ForEach-Object {{
    [pscustomobject]@{{sid=$_.IdentityReference.Value; type=$_.AccessControlType.ToString(); inherited=$_.IsInherited; rights=[int]$_.FileSystemRights; inheritance=[int]$_.InheritanceFlags; propagation=[int]$_.PropagationFlags}}
  }})
  return [pscustomobject]@{{owner_sid=$acl.GetOwner([Security.Principal.SecurityIdentifier]).Value; current_user_sid=$currentSid.Value; dacl_protected=$acl.AreAccessRulesProtected; rules=$rows}}
}}
function Assert-ExactAcl($acl) {{
  $report = Get-AclSummary $acl; $rows = @($report.rules)
  $sids = @($rows | ForEach-Object {{$_.sid}} | Sort-Object)
  $expectedSids = @($currentSid.Value, $systemSid.Value) | Sort-Object
  if ($report.owner_sid -ne $currentSid.Value -or -not $report.dacl_protected -or $rows.Count -ne 2 -or (($sids -join ',') -ne ($expectedSids -join ','))) {{ throw 'ACL_ALLOWLIST_MISMATCH' }}
  foreach ($row in $rows) {{ if ($row.type -ne 'Allow' -or $row.inherited -or $row.rights -ne 2032127 -or $row.inheritance -ne ({'3' if directory else '0'}) -or $row.propagation -ne 0) {{ throw 'ACL_RULE_MISMATCH' }} }}
  return $report
}}
$acl = Get-Acl -LiteralPath $p -ErrorAction Stop
"""
        if set_acl:
            script += f"""
$acl.SetAccessRuleProtection($true, $false)
foreach ($rule in @($acl.Access)) {{ $acl.RemoveAccessRuleSpecific($rule) | Out-Null }}
$inheritance = [Security.AccessControl.InheritanceFlags]::None
if ({inherit}) {{ $inheritance = [Security.AccessControl.InheritanceFlags]'ContainerInherit, ObjectInherit' }}
$propagation = [Security.AccessControl.PropagationFlags]::None
$allow = [Security.AccessControl.AccessControlType]::Allow
$acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new($currentSid, 'FullControl', $inheritance, $propagation, $allow))
$acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new($systemSid, 'FullControl', $inheritance, $propagation, $allow))
$null = Assert-ExactAcl $acl
Set-Acl -LiteralPath $p -AclObject $acl -ErrorAction Stop
$acl = Get-Acl -LiteralPath $p -ErrorAction Stop
"""
        script += "$report = Assert-ExactAcl $acl\n$report | ConvertTo-Json -Compress -Depth 4\n"
        safe_env = {key: os.environ[key] for key in ("SystemRoot", "WINDIR", "TEMP", "TMP", "USERPROFILE")
                    if key in os.environ}
        safe_env["PATH"] = r"C:\Windows\System32"
        module_root = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/WindowsPowerShell/v1.0/Modules"
        safe_env["PSModulePath"] = str(module_root)
        try:
            result = subprocess.run([str(POWERSHELL_EXE), "-NoProfile", "-NonInteractive", "-Command", script],
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                timeout=10, check=False, env=safe_env)
        except Exception:
            _error("ACL_PREFLIGHT_FAILED")
        if result.returncode != 0:
            _error("ACL_VERIFICATION_FAILED")
        try:
            r23.validate_acl_report(json.loads(result.stdout.decode("utf-8")), directory=bool(directory))
        except (UnicodeError, json.JSONDecodeError):
            _error("ACL_VERIFICATION_REPORT_INVALID")

    def inspect_container(self, cid: str) -> dict:
        view = super().inspect_container(cid)
        raw = self._run(["inspect", "--format", "{{.HostConfig.ShmSize}}", cid], 10, 32)
        if not re.fullmatch(r"[0-9]{1,12}", raw):
            _error("COUNT_SHM_INSPECT_INVALID")
        view.setdefault("HostConfig", {})["ShmSize"] = int(raw)
        return view

    def verify_pinned_input(self, contract: dict) -> None:
        r23.DockerRuntime.verify_pinned_input(self, contract)
        source = ROOT / contract["input"]["path"]
        try:
            if msvcrt is None:
                _error("PINNED_INPUT_READ_LOCK_UNAVAILABLE")
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            create_file = kernel32.CreateFileW
            create_file.restype = ctypes.c_void_p
            create_file.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32,
                                    ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p]
            handle = create_file(str(source), 0x80000000, 0x00000001, None, 3, 0x80, None)
            if handle in (None, ctypes.c_void_p(-1).value):
                _error("PINNED_INPUT_READ_LOCK_UNAVAILABLE")
            fd = msvcrt.open_osfhandle(handle, os.O_RDONLY)
            self.source_lock = os.fdopen(fd, "rb")
            self.source_lock_stat = os.fstat(fd)
            self.source_lock_expected = {"path": source, "size": contract["input"]["bytes"],
                                         "sha256": contract["input"]["sha256"]}
            self._verify_locked_input()
            self.source_identity_status = "READ_LOCKED_AND_HASH_MATCHED"
        except RuntimeControllerError:
            raise
        except Exception:
            _error("PINNED_INPUT_READ_LOCK_UNAVAILABLE")

    def _verify_locked_input(self) -> None:
        stream = getattr(self, "source_lock", None)
        expected = getattr(self, "source_lock_expected", None)
        if stream is None or expected is None:
            _error("PINNED_INPUT_READ_LOCK_MISSING")
        try:
            current = os.fstat(stream.fileno())
            if current.st_size != expected["size"] or current.st_ino != self.source_lock_stat.st_ino:
                _error("PINNED_INPUT_FILE_IDENTITY_CHANGED")
            digest = hashlib.sha256()
            stream.seek(0)
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
            stream.seek(0)
            if digest.hexdigest() != expected["sha256"]:
                _error("PINNED_INPUT_LOCKED_BYTES_MISMATCH")
        except RuntimeControllerError:
            raise
        except Exception:
            _error("PINNED_INPUT_LOCKED_READ_FAILED")

    def close_source_lock(self) -> None:
        stream = getattr(self, "source_lock", None)
        if stream is not None:
            stream.close()
            self.source_lock = None

    def restore_once(self, cid: str, source_path: str, seconds: int) -> None:
        try:
            self._verify_locked_input()
            expected_hash = self.source_lock_expected["sha256"]
            restore_view = self._run(["exec", cid, "sha256sum", "--", "/input/source.dump"], 15, 256)
            match = re.fullmatch(r"([a-f0-9]{64})\s+\s*/input/source\.dump", restore_view)
            if match is None or match.group(1) != expected_hash:
                _error("RESTORE_SIDE_SOURCE_BYTES_MISMATCH")
            self.restore_side_source_status = "RESTORE_CONTAINER_BYTES_HASH_MATCHED_BEFORE_RESTORE"
            r23.DockerRuntime.restore_once(self, cid, source_path, seconds)
            self._verify_locked_input()
            self.source_restore_status = "RESTORE_SIDE_AND_HOST_BYTES_MATCHED_BEFORE_AFTER_RESTORE"
        finally:
            self.close_source_lock()

    def _recover_named_create(self, name: str, role: str, labels: dict, contract: dict,
                              sources: dict[str, Path]) -> str:
        if not re.fullmatch(r"p02-r8-count-(?:pg|worker)-[a-f0-9]{24}", name):
            _error("COUNT_CREATE_RECOVERY_NAME_INVALID")
        try:
            raw = self._run(["ps", "--all", "--no-trunc", "--quiet", "--filter", f"name=^{name}$"], 10, 256)
            ids = raw.splitlines()
            if not ids:
                # A Docker create request may still complete after this query. An empty
                # snapshot is not proof that the daemon has abandoned the request.
                self.create_recovery[role] = {"status": "CREATE_OUTCOME_UNKNOWN_RETAINED"}
                self.ambiguous_create = True
                _error("COUNT_CREATE_OUTCOME_STILL_AMBIGUOUS")
            if len(ids) != 1 or not ID_RE.fullmatch(ids[0]) or ids[0] == WORKING_DATABASE_ID:
                self.create_recovery[role] = {"status": "IDENTITY_AMBIGUOUS"}
                self.ambiguous_create = True
                _error("COUNT_CREATE_RECOVERY_ID_AMBIGUOUS")
            cid = ids[0]
            observed_name = self._run(["inspect", "--format", "{{.Name}}", cid], 10, 256).removeprefix("/")
            view = self.inspect_container(cid)
            _check_container_view(view, cid, role, labels,
                "none" if role == "postgres" else "container:" + self.create_recovery["postgres"]["id"],
                contract, sources, "created")
            if observed_name != name:
                self.create_recovery[role] = {"status": "NAME_MISMATCH"}
                self.ambiguous_create = True
                _error("COUNT_CREATE_RECOVERY_NAME_MISMATCH")
            self.create_recovery[role] = {"status": "RECOVERED_BY_EXACT_NAME", "id": cid}
            return cid
        except Exception:
            if not getattr(self, "create_recovery", {}).get(role):
                self.create_recovery[role] = {"status": "OUTCOME_AMBIGUOUS"}
            if self.create_recovery[role]["status"] not in {"ABSENCE_CONFIRMED", "RECOVERED_BY_EXACT_NAME"}:
                self.ambiguous_create = True
            raise

    def create_worker(self, contract: dict, labels: dict, pg_id: str, output_dir: Path) -> str:
        caps = contract["resource_caps"]
        control = output_dir.parent / f".control-{labels['org.openai.codex.p02.count.token']}"
        mounts = [
            (ROOT / "scripts/p02_r8_research_export_r6.py", "/runner/p02_r8_research_export_r6.py", True),
            (ROOT / "scripts/p02_r8_candidate_pair_counter_r1.py", "/runner/p02_r8_candidate_pair_counter_r1.py", True),
            (ROOT / "scripts/p02_r8_pair_count_worker_r1.py", "/runner/p02_r8_pair_count_worker_r1.py", True),
            (ROOT / "scripts/p02_r8_export_worker_r8.py", "/runner/p02_r8_export_worker_r8.py", True),
            (PACKAGE / "r8_schema_guard_select.sql", "/runner/r8_schema_guard_select.sql", True),
            (PACKAGE / "r8_candidate_projection_select.sql", "/runner/r8_candidate_projection_select.sql", True),
            (control / "reader-db-password", "/run/secrets/reader-db-password", True),
            (control / "worker-control", "/run/control", True),
            (output_dir, "/output", False),
        ]
        mount_args = [item for src, dst, readonly in mounts for item in
                      ("--mount", f"type=bind,src={src},dst={dst}" + (",readonly" if readonly else ""))]
        args = ["create", "--pull=never", "--name", "p02-r8-count-worker-" + labels["org.openai.codex.p02.count.token"],
                *self._label_args(labels), "--network=container:" + pg_id, "--no-healthcheck", "--restart=no",
                "--log-driver=none", "--memory", str(caps["worker_memory_bytes"]), "--memory-swap",
                str(caps["worker_memory_bytes"]), "--cpus", str(caps["worker_cpus"]), "--pids-limit",
                str(caps["worker_pids"]), "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges:true",
                "--user", "65534:65534", "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=536870912",
                "--shm-size", str(WORKER_SHM_BYTES),
                "--env", "P02_R8_CONTRACT_SHA256=" + package.sha256_file(CONTRACT_PATH),
                "--env", "P02_R8_INPUT_SHA256=" + contract["input"]["sha256"], *mount_args,
                "--entrypoint", "python", WORKER_ID, "-u", "/runner/p02_r8_pair_count_worker_r1.py", "--run"]
        name = "p02-r8-count-worker-" + labels["org.openai.codex.p02.count.token"]
        self.create_recovery = getattr(self, "create_recovery", {"postgres": {"id": pg_id}})
        self.ambiguous_create = getattr(self, "ambiguous_create", False)
        try:
            raw = self._run(args, 30, 256)
            if not ID_RE.fullmatch(raw) or raw == WORKING_DATABASE_ID:
                _error("COUNT_WORKER_CREATE_ID_INVALID")
            self.create_recovery["worker"] = {"status": "CREATE_ID_RETURNED", "id": raw}
            return raw
        except Exception:
            recovered = self._recover_named_create(name, "worker", labels, contract,
                                                    _expected_sources(contract, labels["org.openai.codex.p02.count.token"], output_dir)["worker"])
            if recovered:
                return recovered
            _error("COUNT_WORKER_CREATE_ID_INVALID")

    def create_postgres(self, contract: dict, labels: dict, output_dir: Path, bootstrap_secret: Path) -> str:
        caps = contract["resource_caps"]
        source = ROOT / contract["input"]["path"]
        control = output_dir.parent / f".control-{labels['org.openai.codex.p02.count.token']}"
        args = ["create", "--pull=never", "--name", "p02-r8-count-pg-" + labels["org.openai.codex.p02.count.token"],
                *self._label_args(labels), "--network=none", "--no-healthcheck", "--restart=no", "--log-driver=none",
                "--memory", str(caps["postgres_memory_bytes"]), "--memory-swap", str(caps["postgres_memory_bytes"]),
                "--cpus", str(caps["postgres_cpus"]), "--pids-limit", str(caps["postgres_pids"]), "--read-only",
                "--cap-drop=ALL", *[item for cap in r23.POSTGRES_BOOTSTRAP_CAP_ADD for item in ("--cap-add", cap)],
                "--security-opt=no-new-privileges:true", "--tmpfs", "/var/lib/postgresql/data:rw,noexec,nosuid,nodev,size=10737418240",
                "--tmpfs", "/var/run/postgresql:rw,noexec,nosuid,nodev,size=67108864",
                "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=536870912", "--shm-size", str(caps["shm_bytes"]),
                "--mount", f"type=bind,src={source},dst=/input/source.dump,readonly",
                "--mount", f"type=bind,src={PACKAGE / 'pg_hba.conf'},dst=/runner/pg_hba.conf,readonly",
                "--mount", f"type=bind,src={PACKAGE / 'create_reader.sql'},dst=/runner/create_reader.sql,readonly",
                "--mount", f"type=bind,src={PACKAGE / '10-create-reader.sh'},dst=/docker-entrypoint-initdb.d/10-create-reader.sh,readonly",
                "--mount", f"type=bind,src={bootstrap_secret},dst=/run/secrets/bootstrap-db-password,readonly",
                "--mount", f"type=bind,src={control / 'reader-db-password'},dst=/run/secrets/reader-db-password,readonly",
                "--env", "POSTGRES_USER=p02_bootstrap", "--env", "POSTGRES_DB=p02_export",
                "--env", "POSTGRES_PASSWORD_FILE=/run/secrets/bootstrap-db-password",
                "--entrypoint", "docker-entrypoint.sh", POSTGRES_ID, "postgres", "-c",
                "listen_addresses=127.0.0.1,::1", "-c", "hba_file=/runner/pg_hba.conf", "-c",
                "password_encryption=scram-sha-256"]
        name = "p02-r8-count-pg-" + labels["org.openai.codex.p02.count.token"]
        self.create_recovery = {"postgres": {"name": name}}
        self.ambiguous_create = False
        try:
            raw = self._run(args, 30, 256)
            if not ID_RE.fullmatch(raw) or raw == WORKING_DATABASE_ID:
                _error("COUNT_POSTGRES_CREATE_ID_INVALID")
            self.create_recovery["postgres"] = {"status": "CREATE_ID_RETURNED", "id": raw}
            return raw
        except Exception:
            recovered = self._recover_named_create(name, "postgres", labels, contract,
                _expected_sources(contract, labels["org.openai.codex.p02.count.token"], output_dir)["postgres"])
            if recovered:
                return recovered
            _error("COUNT_POSTGRES_CREATE_ID_INVALID")

    def verify_runtime_paths(self, output_dir: Path) -> None:
        r23.reject_reparse_path(output_dir)
        if os.name != "nt":
            _error("WINDOWS_ACL_VERIFIER_REQUIRED")
        self.verify_host_execution_boundary()
        raw_memory = self._run(["info", "--format", "{{.MemTotal}}"], 10, 32)
        minimum = package._load_contract()["resource_caps"]["engine_minimum_bytes"]
        self.docker_engine_memory_bytes = validate_engine_mem_total(raw_memory, minimum)

    def create_runtime_credentials(self, output_dir: Path, token: str, contract_hash: str) -> Path:
        import secrets
        control = output_dir.parent / f".control-{token}"
        worker_control = control / "worker-control"
        self.control_creation_state = {"directory_created": False, "receipt_written": False,
                                       "credentials_created": 0}
        r23.reject_reparse_path(control)
        if control.exists() or control.is_symlink():
            _error("CONTROL_PATH_NOT_EXCLUSIVE")
        os.mkdir(control)
        self.control_creation_state["directory_created"] = True
        worker_control.mkdir()
        owner = json.dumps({"token": token, "contract_sha256": contract_hash, "version": 1},
                           sort_keys=True, separators=(",", ":")).encode()
        for path in (control / ".ownership.json", worker_control / ".ownership.json"):
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(owner); stream.flush(); os.fsync(stream.fileno())
        self.control_creation_state["receipt_written"] = True
        self._run_acl(control, set_acl=True, directory=True)
        self._run_acl(control / ".ownership.json", set_acl=True, directory=False)
        self._run_acl(worker_control, set_acl=True, directory=True)
        self._run_acl(worker_control / ".ownership.json", set_acl=True, directory=False)
        for name in ("bootstrap-db-password", "reader-db-password"):
            path = control / name
            value = secrets.token_urlsafe(48).encode("ascii")
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(value); stream.flush(); os.fsync(stream.fileno())
            self.control_creation_state["credentials_created"] += 1
            self._run_acl(path, set_acl=True, directory=False)
        return control / "bootstrap-db-password"

    def prepare_protected_output(self, output_dir: Path, token: str, contract_hash: str) -> None:
        self.output_creation_state = {"directory_created": False, "receipt_written": False,
                                      "directory_acl_verified": False, "receipt_acl_verified": False,
                                      "owner_receipt_verified": False}
        if os.name != "nt":
            _error("WINDOWS_ACL_VERIFIER_REQUIRED")
        r23.reject_reparse_path(output_dir)
        expected_root = Path(getattr(self, "output_root", runtime_output_root()))
        target = Path(os.path.abspath(output_dir))
        if target.parent != Path(os.path.abspath(expected_root)) or target.name != token or target.exists() or target.is_symlink():
            _error("OUTPUT_PATH_NOT_EXCLUSIVE")
        expected_root.mkdir(parents=True, exist_ok=True)
        r23.reject_reparse_path(expected_root)
        expected_root.resolve(strict=True)
        os.mkdir(target)
        self.output_creation_state["directory_created"] = True
        payload = json.dumps({"token": token, "contract_sha256": contract_hash, "version": 1},
                             sort_keys=True, separators=(",", ":")).encode()
        fd = os.open(target / ".ownership.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload); stream.flush(); os.fsync(stream.fileno())
        self.output_creation_state["receipt_written"] = True
        self._run_acl(target, set_acl=True, directory=True)
        self.output_creation_state["directory_acl_verified"] = True
        self._run_acl(target / ".ownership.json", set_acl=True, directory=False)
        self.output_creation_state["receipt_acl_verified"] = True
        r23.require_owner_receipt(target, token, contract_hash)
        self.output_creation_state["owner_receipt_verified"] = True

    def verify_worker_file_access(self, worker_id: str, output_dir: Path) -> None:
        command = ("test -r /run/secrets/reader-db-password && "
                   "test -r /run/control && test ! -w /run/control && "
                   "test ! -e /run/control/authorize-count.json && "
                   "test -r /runner/p02_r8_research_export_r6.py && "
                   "test -r /runner/p02_r8_candidate_pair_counter_r1.py && "
                   "test -r /runner/p02_r8_pair_count_worker_r1.py && "
                   "test -r /runner/p02_r8_export_worker_r8.py && "
                   "test -r /runner/r8_schema_guard_select.sql && "
                   "test -r /runner/r8_candidate_projection_select.sql && test -w /output && "
                   "printf worker >/output/.worker-acl-canary && rm /output/.worker-acl-canary && echo OK")
        if self._run(["exec", worker_id, "/bin/sh", "-c", command], 10, 32) != "OK":
            _error("WORKER_UID_BIND_ACCESS_FAILED")

    def verify_container_source_mounts(self, pg_id: str, worker_id: str, labels: dict,
                                       contract: dict, expected: dict[str, dict[str, Path]]) -> None:
        pg = self.inspect_container(pg_id)
        worker = self.inspect_container(worker_id)
        for role, cid, view, image, mode in (("postgres", pg_id, pg, POSTGRES_ID, "none"),
                                             ("worker", worker_id, worker, WORKER_ID, f"container:{pg_id}")):
            status = (view.get("State") or {}).get("Status")
            if status not in {"created", "running", "exited"}:
                _error("COUNT_SOURCE_MOUNT_REINSPECTION_FAILED")
            _check_container_view(view, cid, role, labels, mode, contract, expected[role], status)

    def authorize_count(self, output_dir: Path, contract_hash: str, input_hash: str) -> None:
        record = {"authorize": True, "contract_sha256": contract_hash, "input_sha256": input_hash}
        token = output_dir.name
        gate_dir = output_dir.parent / f".control-{token}" / "worker-control"
        path = gate_dir / "authorize-count.json"
        temporary = gate_dir / f".authorize-count.{os.getpid()}.tmp"
        payload = json.dumps(record, sort_keys=True, separators=(",", ":")).encode("ascii")
        if len(payload) > 512 or path.exists() or path.is_symlink() or temporary.exists() or temporary.is_symlink():
            _error("COUNT_AUTHORIZATION_GATE_PATH_INVALID")
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(payload); stream.flush(); os.fsync(stream.fileno())
            # Set and verify the exact ACL while the worker-visible filename is absent.
            self._run_acl(temporary, set_acl=True, directory=False)
            os.rename(temporary, path)
            self._run_acl(path, set_acl=False, directory=False)
        except Exception:
            temporary.unlink(missing_ok=True)
            raise

    def read_count_failure(self, output_dir: Path) -> dict:
        path = output_dir / FAILURE_NAME
        if not path.is_file() or path.is_symlink() or path.stat().st_size > MAX_FAILURE_BYTES:
            _error("COUNT_FAILURE_DIAGNOSTIC_UNAVAILABLE")
        try:
            value = json.loads(path.read_text(encoding="ascii"))
        except Exception:
            _error("COUNT_FAILURE_DIAGNOSTIC_INVALID")
        required = {"record_version", "status", "stage", "code", "exact_total_available"}
        allowed_stages = {"runtime_canary", "runtime_inputs", "connection_canary", "count_authorization", "count_scan", "persist_result"}
        if (not isinstance(value, dict) or set(value) != required or value.get("record_version") != 1
                or value.get("status") != "COUNT_FAILED" or value.get("stage") not in allowed_stages
                or value.get("exact_total_available") is not False
                or value.get("code") not in {"COUNT_BUDGET_EXCEEDED", "COUNT_INPUT_INVALID", "SOURCE_LIMIT_EXCEEDED",
                                             "SOURCE_COUNTS_MISMATCH", "RUNTIME_INPUT_UNAVAILABLE",
                                             "READER_CREDENTIAL_UNAVAILABLE", "READER_CREDENTIAL_INVALID",
                                             "WORKER_CONTRACT_ENV_INVALID", "POSTGRES_CONNECTION_CANARY_FAILED",
                                             "WORKER_RUNTIME_FAILED"}):
            _error("COUNT_FAILURE_DIAGNOSTIC_SCHEMA_INVALID")
        return value

    def persist_worker_failure(self, token: str, diagnostic: dict) -> None:
        state = R24_EVIDENCE / "run-state-r24"
        state.mkdir(parents=True, exist_ok=True)
        payload = json.dumps({"record_version": 1, **diagnostic}, sort_keys=True, separators=(",", ":")).encode("ascii")
        if len(payload) > 768:
            _error("COUNT_FAILURE_EVIDENCE_LIMIT")
        path = state / f"{token}-worker-diagnostic.json"
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload); stream.flush(); os.fsync(stream.fileno())

    def verify_final_output_acl(self, output_dir: Path) -> None:
        self._run_acl(output_dir, set_acl=False, directory=True)
        for name in (".ownership.json", COUNT_RESULT_NAME):
            path = output_dir / name
            r23.reject_reparse_path(path)
            if not path.is_file() or path.is_symlink():
                _error("COUNT_OUTPUT_FILE_INVALID")
            self._run_acl(path, set_acl=True, directory=False)

    def cleanup_output(self, output_dir: Path, token: str, contract_hash: str, *, retain_count: bool) -> None:
        r23.reject_reparse_path(output_dir)
        r23.require_owner_receipt(output_dir, token, contract_hash)
        allowed = {".ownership.json", COUNT_RESULT_NAME, FAILURE_NAME, "canary.json"}
        entries = list(output_dir.iterdir())
        if any(p.name not in allowed or not p.is_file() or p.is_symlink() for p in entries):
            _error("COUNT_OUTPUT_UNEXPECTED_CONTENT")
        for name in sorted(allowed - {".ownership.json"} - ({COUNT_RESULT_NAME} if retain_count else set())):
            path = output_dir / name
            if path.exists():
                path.unlink()
        if not retain_count:
            (output_dir / ".ownership.json").unlink()
            output_dir.rmdir()

    def cleanup_control(self, output_dir: Path, token: str, contract_hash: str) -> None:
        control = output_dir.parent / f".control-{token}"
        worker_control = control / "worker-control"
        r23.reject_reparse_path(control)
        r23.require_owner_receipt(control, token, contract_hash)
        self._run_acl(control, set_acl=False, directory=True)
        self._run_acl(worker_control, set_acl=False, directory=True)
        root_entries = {p.name: p for p in control.iterdir()}
        if set(root_entries) != {".ownership.json", "bootstrap-db-password", "reader-db-password", "worker-control"}:
            _error("COUNT_CONTROL_CONTENT_INVALID")
        if (any(p.is_symlink() or (p.is_dir() != (p.name == "worker-control")) for p in root_entries.values())
                or any(p.stat().st_size > 1024 for p in root_entries.values() if p.is_file())):
            _error("COUNT_CONTROL_CONTENT_INVALID")
        expected_worker_files = {".ownership.json", "authorize-count.json"}
        worker_files = {p.name for p in worker_control.iterdir()}
        if worker_files not in ({".ownership.json"}, expected_worker_files):
            _error("COUNT_CONTROL_CONTENT_INVALID")
        for path in worker_control.iterdir():
            if path.is_symlink() or not path.is_file() or path.stat().st_size > 512:
                _error("COUNT_CONTROL_CONTENT_INVALID")
            path.unlink()
        worker_control.rmdir()
        for name in ("bootstrap-db-password", "reader-db-password", ".ownership.json"):
            path = control / name
            if path.exists():
                path.unlink()
        control.rmdir()

    def persist_success_record(self, token: str, receipt: dict, result: dict,
                               staging_result_digest: str) -> str:
        state = R24_EVIDENCE / "run-state-r24"
        record = {"record_version": 1, "status": "COUNT_COMPLETE", "receipt": receipt,
                  "staging_result_sha256": staging_result_digest, "result": result}
        return _write_exclusive_json(state / f"{token}-receipt.json", record, cap=512 * 1024)

    def persist_receipt(self, token: str, receipt: dict) -> None:
        state = R24_EVIDENCE / "run-state-r24"
        state.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(receipt, sort_keys=True, separators=(",", ":")).encode("utf-8")
        if len(payload) > 512 * 1024:
            _error("RUN_RECEIPT_SIZE_LIMIT")
        path = state / f"{token}-receipt.json"
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload); stream.flush(); os.fsync(stream.fileno())


def runtime_output_root() -> Path:
    return ROOT / OUTPUT_ROOT_REL


def runtime_output_path(token: str) -> Path:
    return runtime_output_root() / token


def _record_failure(receipt: dict, code: str) -> None:
    if re.fullmatch(r"[A-Z0-9_]+", code):
        receipt["failure_code"] = code
    else:
        receipt["failure_code"] = "COUNT_RUNTIME_FAILED"
    receipt["status"] = "FAILED"
    receipt["runtime_error"] = receipt["failure_code"]


def orchestrate(runtime, *, contract: dict, token: str, contract_hash: str,
                output_dir: Path) -> dict:
    """Production orchestration; runtime is injectable for deterministic tests."""
    if not TOKEN_RE.fullmatch(token):
        _error("RUN_TOKEN_INVALID")
    labels = {"org.openai.codex.p02.count.token": token,
              "org.openai.codex.p02.count.contract": contract_hash,
              "org.openai.codex.p02.count.input": contract["input"]["sha256"],
              "org.openai.codex.p02.count.purpose": "p02-r8-pair-count-r1"}
    expected_sources = _expected_sources(contract, token, output_dir)
    pg_id = worker_id = None
    output_owned = control_owned = False
    bootstrap_secret = None
    total_deadline = getattr(runtime, "deadline", time.monotonic() + contract["resource_caps"]["maximum_run_seconds"])
    receipt = {"status": "RUNNING", "network_owned": False, "containers_owned": [],
               "schema_guard": "NOT_RUN", "projection": "NOT_RUN", "source_rows": None,
               "source_counts_by_segment": None, "staging_result_sha256": None,
               "cleanup": {}, "ownership": "NOT_CREATED", "docker_failures": {"runtime": [], "cleanup": []},
               "runtime_error": None, "cleanup_error": None, "effective_tmpfs": {}}
    canary = {}
    pg_ns = None
    phase_error = None
    failure_persisted = True
    pending_result = None
    staging_result_digest = None
    success_published = False
    def phase(name: str) -> None:
        runtime.current_phase = name
    try:
        phase("runtime_paths")
        runtime.verify_runtime_paths(output_dir)
        receipt["host_execution_boundary"] = getattr(runtime, "host_execution_boundary", "UNVERIFIED")
        receipt["docker_engine_memory_bytes"] = getattr(runtime, "docker_engine_memory_bytes", None)
        phase("input_preflight")
        runtime.verify_pinned_input(contract)
        receipt["source_identity"] = {"status": getattr(runtime, "source_identity_status", "UNVERIFIED"),
                                      "input_sha256": contract["input"]["sha256"]}
        phase("output_prepare")
        try:
            runtime.prepare_protected_output(output_dir, token, contract_hash)
        finally:
            stages = getattr(runtime, "output_creation_state", {})
            output_owned = stages.get("directory_created") is True
            receipt["output_creation_stages"] = dict(stages)
            if output_owned:
                receipt["ownership"] = ("EXCLUSIVE_OUTPUT_DIRECTORY_AND_RECEIPT_CREATED"
                                         if stages.get("receipt_written") else "PARTIAL_OUTPUT_DIRECTORY_CREATED_RECEIPT_UNAVAILABLE")
        try:
            phase("credentials_prepare")
            bootstrap_secret = runtime.create_runtime_credentials(output_dir, token, contract_hash)
        finally:
            stages = getattr(runtime, "control_creation_state", {})
            control_owned = stages.get("directory_created") is True
            receipt["control_creation_stages"] = dict(stages)
        phase("postgres_create")
        pg_id = runtime.create_postgres(contract, labels, output_dir, bootstrap_secret)
        receipt["containers_owned"].append({"role": "postgres", "id": pg_id})
        phase("postgres_inspect_prestart")
        runtime.verify_owned_container(pg_id, "postgres", labels, "none")
        phase("worker_create")
        worker_id = runtime.create_worker(contract, labels, pg_id, output_dir)
        receipt["containers_owned"].append({"role": "worker", "id": worker_id})
        for role, cid, image, mode in (("postgres", pg_id, POSTGRES_ID, "none"),
                                       ("worker", worker_id, WORKER_ID, f"container:{pg_id}")):
            phase("postgres_inspect_prestart" if role == "postgres" else "worker_inspect_prestart")
            _check_container_view(runtime.inspect_container(cid), cid, role, labels, mode, contract,
                                  expected_sources[role])
        phase("source_mounts_prestart")
        runtime.verify_container_source_mounts(pg_id, worker_id, labels, contract, expected_sources)
        phase("postgres_start")
        runtime.start_postgres(pg_id)
        phase("postgres_namespace_capture")
        pg_ns = runtime.verify_loopback_namespace(pg_id, None)
        phase("postgres_tmpfs_after_start")
        receipt["effective_tmpfs"]["postgres_after_start"] = runtime.verify_effective_tmpfs(pg_id, "postgres", contract)
        phase("postgres_readiness")
        runtime.wait_postgres(pg_id, 120)
        phase("postgres_tmpfs_before_restore")
        receipt["effective_tmpfs"]["postgres_before_restore"] = runtime.verify_effective_tmpfs(pg_id, "postgres", contract)
        phase("restore")
        runtime.restore_once(pg_id, contract["input"]["path"], 2700)
        if getattr(runtime, "source_restore_status", None) != "RESTORE_SIDE_AND_HOST_BYTES_MATCHED_BEFORE_AFTER_RESTORE":
            _error("PINNED_SOURCE_RESTORE_IDENTITY_UNVERIFIED")
        receipt["source_identity"]["status"] = "RESTORE_CONTAINER_AND_LOCKED_HOST_BYTES_MATCHED_BEFORE_AFTER_RESTORE"
        receipt["source_identity"]["restore_side_status"] = getattr(
            runtime, "restore_side_source_status", "UNVERIFIED")
        phase("postgres_namespace_postrestore")
        runtime.verify_loopback_namespace(pg_id, pg_ns)
        phase("reader_grants")
        runtime.apply_reader_grants(pg_id)
        phase("source_mounts_postgrants")
        runtime.verify_container_source_mounts(pg_id, worker_id, labels, contract, expected_sources)
        phase("worker_start")
        runtime.start_worker(worker_id)
        phase("worker_tmpfs_after_start")
        receipt["effective_tmpfs"]["worker_after_start"] = runtime.verify_effective_tmpfs(worker_id, "worker", contract)
        phase("worker_canary")
        canary = runtime.wait_worker_canary(worker_id, output_dir, 30, contract_hash, contract["input"]["sha256"])
        if canary.get("status") != "CANARY_PASS" or canary.get("server_version_num") != 170011:
            _error("WORKER_CONNECTION_CANARY_FAILED")
        if canary.get("network_namespace") != pg_ns:
            _error("SHARED_NETWORK_NAMESPACE_CANARY_MISMATCH")
        phase("worker_namespace")
        runtime.verify_loopback_namespace(pg_id, canary["network_namespace"])
        phase("worker_access")
        runtime.verify_worker_file_access(worker_id, output_dir)
        phase("count_source_mounts_precount")
        runtime.verify_container_source_mounts(pg_id, worker_id, labels, contract, expected_sources)
        phase("postgres_tmpfs_precount")
        receipt["effective_tmpfs"]["postgres_before_count"] = runtime.verify_effective_tmpfs(pg_id, "postgres", contract)
        phase("worker_tmpfs_precount")
        receipt["effective_tmpfs"]["worker_before_count"] = runtime.verify_effective_tmpfs(worker_id, "worker", contract)
        phase("count_authorize")
        runtime.authorize_count(output_dir, contract_hash, contract["input"]["sha256"])
        phase("worker_count_wait")
        if runtime.wait_worker(worker_id, 2700) != 0:
            phase("count_failure_diagnostic")
            diagnostic = runtime.read_count_failure(output_dir)
            receipt["worker_failure_diagnostic"] = diagnostic
            failure_persisted = False
            try:
                runtime.persist_worker_failure(token, diagnostic)
                failure_persisted = True
            except Exception:
                receipt["worker_failure_evidence"] = "PERSIST_FAILED_SIDECAR_RETAINED"
            _error(diagnostic["code"])
        phase("count_result_validate")
        result_path = output_dir / COUNT_RESULT_NAME
        pending_result = validate_count_result(result_path, contract)
        phase("output_acl")
        runtime.verify_final_output_acl(output_dir)
        staging_result_digest = package.sha256_file(result_path)
        receipt.update({"status": "COUNT_RESULT_STAGED_LOCAL_ONLY", "source_rows": pending_result["source_rows"],
                        "source_counts_by_segment": pending_result["source_counts_by_segment"],
                        "staging_result_sha256": staging_result_digest, "schema_guard": "PASS",
                        "projection": "PASS_READ_ONLY_AND_COMPLETE"})
    except Exception as exc:
        _record_failure(receipt, str(exc))
        phase_error = receipt["failure_code"]
    finally:
        runtime.cleanup_mode = True
        if hasattr(runtime, "close_source_lock"):
            try:
                runtime.close_source_lock()
            except Exception:
                _record_failure(receipt, "PINNED_INPUT_LOCK_CLOSE_FAILED")
                phase_error = receipt["failure_code"]
        namespace_ok = True
        neverstarted_ids = set()
        recovery_state = getattr(runtime, "create_recovery", None)
        if recovery_state:
            receipt["create_recovery"] = recovery_state
        try:
            if getattr(runtime, "ambiguous_create", False):
                _error("COUNT_CREATE_OUTCOME_AMBIGUOUS")
            for role, cid in (("postgres", pg_id), ("worker", worker_id)):
                if cid is None:
                    continue
                phase("cleanup_inspect_postgres" if role == "postgres" else "cleanup_inspect_worker")
                view = runtime.inspect_container(cid)
                state = (view.get("State") or {}).get("Status")
                if state not in {"created", "running", "exited"}:
                    _error("CLEANUP_CONTAINER_STATE_AMBIGUOUS")
                mode = "none" if role == "postgres" else f"container:{pg_id}"
                if state == "created":
                    r23._check_neverstarted_cleanup_view(view, cid, role,
                        POSTGRES_ID if role == "postgres" else WORKER_ID, labels, mode)
                    neverstarted_ids.add(cid)
                else:
                    _check_container_view(view, cid, role, labels, mode, contract,
                                          expected_sources[role], state)
            all_neverstarted = {cid for cid in (pg_id, worker_id) if cid} <= neverstarted_ids
            if pg_id and not all_neverstarted:
                if canary.get("network_namespace") not in (None, pg_ns):
                    _error("CLEANUP_CANARY_NAMESPACE_MISMATCH")
                phase("cleanup_namespace")
                runtime.verify_namespace_for_cleanup(pg_id, worker_id, pg_ns)
        except Exception:
            namespace_ok = False
            receipt["cleanup"]["namespace"] = "IDENTITY_OR_ROUTE_UNVERIFIED"
        recovery_state = getattr(runtime, "create_recovery", {}) or {}
        for role, cid in (("worker", worker_id), ("postgres", pg_id)):
            if (cid is None and recovery_state.get(role, {}).get("status")
                    == "CREATE_OUTCOME_UNKNOWN_RETAINED"):
                receipt["cleanup"][role] = "CREATE_OUTCOME_UNKNOWN_RETAINED"
        for role, cid in (("worker", worker_id), ("postgres", pg_id)):
            if cid is None:
                continue
            if not namespace_ok:
                receipt["cleanup"][role] = "NOT_REMOVED_NAMESPACE_UNVERIFIED"
                continue
            if role == "postgres" and worker_id is not None and receipt["cleanup"].get("worker") != "REMOVED":
                receipt["cleanup"][role] = "NOT_REMOVED_WORKER_STILL_OWNED_OR_AMBIGUOUS"
                continue
            try:
                mode = f"container:{pg_id}" if role == "worker" else "none"
                if cid in neverstarted_ids:
                    phase("cleanup_inspect_worker" if role == "worker" else "cleanup_inspect_postgres")
                    view = runtime.inspect_container(cid)
                    r23._check_neverstarted_cleanup_view(view, cid, role,
                        POSTGRES_ID if role == "postgres" else WORKER_ID, labels, mode)
                    phase("cleanup_remove_worker" if role == "worker" else "cleanup_remove_postgres")
                    receipt["cleanup"][role] = runtime.remove_neverstarted_container(cid)
                else:
                    phase("cleanup_remove_worker" if role == "worker" else "cleanup_remove_postgres")
                    runtime.verify_owned_container(cid, role, labels, mode)
                    receipt["cleanup"][role] = runtime.remove_container(cid)
            except Exception:
                receipt["cleanup"][role] = "IDENTITY_OR_REMOVE_UNVERIFIED"
        unresolved_create = bool(getattr(runtime, "ambiguous_create", False))
        containers_safe = (not unresolved_create and all(
            not cid or receipt["cleanup"].get(role) == "REMOVED"
            for role, cid in (("worker", worker_id), ("postgres", pg_id))))
        retain_count = False  # Worker output is staging and is removed before success is published.
        if output_owned and containers_safe:
            if not failure_persisted:
                receipt["cleanup"]["output"] = "COUNT_FAILURE_EVIDENCE_PERSIST_FAILED_OUTPUT_RETAINED"
            else:
                try:
                    phase("cleanup_output")
                    r23.require_owner_receipt(output_dir, token, contract_hash)
                    runtime.cleanup_output(output_dir, token, contract_hash, retain_count=retain_count)
                    receipt["cleanup"]["output"] = "EXACT_OWNED_OUTPUT_CLEANED"
                except Exception:
                    receipt["cleanup"]["output"] = "OWNED_OUTPUT_CLEANUP_FAILED"
        elif output_owned:
            receipt["cleanup"]["output"] = ("RETAINED_CREATE_OUTCOME_UNKNOWN" if unresolved_create
                                               else "RETAINED_CONTAINERS_NOT_CONFIRMED_REMOVED")
        if control_owned and containers_safe:
            try:
                phase("cleanup_control")
                runtime.cleanup_control(output_dir, token, contract_hash)
                receipt["cleanup"]["control"] = "EXACT_PROTECTED_CONTROL_CLEANED"
            except Exception:
                receipt["cleanup"]["control"] = "PROTECTED_CONTROL_CLEANUP_FAILED"
        elif control_owned:
            receipt["cleanup"]["control"] = ("RETAINED_CREATE_OUTCOME_UNKNOWN" if unresolved_create
                                                else "RETAINED_CONTAINERS_NOT_CONFIRMED_REMOVED")
        if time.monotonic() > total_deadline:
            receipt["cleanup"]["deadline"] = "CLEANUP_TOTAL_DEADLINE_EXCEEDED"
        failures = [k for k, v in receipt["cleanup"].items()
                    if v not in {"REMOVED", "SUCCESS_OUTPUT_RETAINED", "EXACT_OWNED_OUTPUT_CLEANED", "EXACT_PROTECTED_CONTROL_CLEANED"}]
        receipt["cleanup_error"] = "CLEANUP_OR_RECEIPT_FAILED" if failures else None
        if failures or phase_error:
            receipt["status"] = "FAILED"
            receipt["failure_code"] = phase_error or receipt["cleanup_error"]
        if (not failures and not phase_error and receipt["status"] == "COUNT_RESULT_STAGED_LOCAL_ONLY"
                and pending_result is not None):
            try:
                phase("count_result_publish")
                receipt["status"] = "COUNT_COMPLETE"
                receipt["publication_commit"] = ("ATOMIC_FINAL_NAME_CREATE_AFTER_FILE_FSYNC_IS_COMMIT; "
                                                  "DIRECTORY_DURABILITY_BEST_EFFORT; NO_POSTCOMMIT_FAILURE_REPORT")
                receipt["count_result"] = pending_result
                runtime.persist_success_record(token, receipt, pending_result, staging_result_digest)
                success_published = True
            except Exception:
                receipt["status"] = "FAILED"
                receipt.pop("count_result", None)
                receipt["cleanup_error"] = "SUCCESS_RECEIPT_PERSIST_FAILED"
                receipt["failure_code"] = "SUCCESS_RECEIPT_PERSIST_FAILED"
        receipt["docker_failures"] = {"runtime": list(getattr(runtime, "runtime_docker_failures", [])),
                                      "cleanup": list(getattr(runtime, "cleanup_docker_failures", []))}
        if not success_published:
            try:
                phase("cleanup_receipt")
                runtime.persist_receipt(token, receipt)
            except Exception:
                receipt["status"] = "FAILED"
                receipt["cleanup_error"] = "RECEIPT_PERSIST_FAILED"
                receipt["failure_code"] = "RECEIPT_PERSIST_FAILED"
    if receipt["status"] == "FAILED":
        raise RuntimeControllerError(receipt.get("failure_code", "COUNT_RUNTIME_FAILED"))
    return receipt


def _write_exclusive_json(path: Path, value: dict, *, cap: int) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    if len(payload) > cap:
        _error("ADMISSION_RECORD_SIZE_LIMIT")
    digest = hashlib.sha256(payload).hexdigest()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    committed = False
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload); stream.flush(); os.fsync(stream.fileno())
        if os.name == "nt":
            os.rename(temporary, path)
            committed = True
        else:
            os.link(temporary, path)
            committed = True
            # The no-replace link is the commit point. Post-commit housekeeping
            # must not turn an already visible receipt into a reported failure.
            try:
                temporary.unlink()
                dir_fd = os.open(path.parent, os.O_RDONLY)
                try:
                    os.fsync(dir_fd)
                finally:
                    os.close(dir_fd)
            except OSError:
                pass
    except Exception:
        if not committed:
            temporary.unlink(missing_ok=True)
            raise
        # Atomic final-name publication is the single commit outcome; there is
        # deliberately no fallible hash/readback after that point.
    return digest


def reserve_grant_once(token: str, *, contract_hash: str, grant_path: Path,
                       review_path: Path, state_dir: Path | None = None) -> Path:
    """Atomically consume a one-use token before the Docker adapter is constructed."""
    if not TOKEN_RE.fullmatch(token):
        _error("RUN_TOKEN_INVALID")
    production_state_dir = R24_EVIDENCE / "run-state-r24"
    state_dir = state_dir or production_state_dir
    r23.reject_reparse_path(state_dir)
    state_dir.mkdir(parents=True, exist_ok=True)
    r23.reject_reparse_path(state_dir)
    resolved_state_dir = state_dir.resolve(strict=True)
    if (resolved_state_dir != production_state_dir.resolve(strict=False)
            and ROOT.resolve() not in resolved_state_dir.parents):
        _error("GRANT_RESERVATION_PATH_INVALID")
    marker = state_dir / f"{token}-grant-consumed.json"
    _write_exclusive_json(marker, {
        "contract_sha256": contract_hash,
        "grant_sha256": package.sha256_file(grant_path),
        "review_sha256": package.sha256_file(review_path),
        "reserved_utc": datetime.now(timezone.utc).isoformat(),
        "runtime_started": False,
    }, cap=2048)
    return marker


def validate_grant(grant: dict, review: dict, *, contract: dict, contract_hash: str,
                   pins: dict[str, str], grant_path: Path) -> str:
    grant_fields = {
        "status", "verdict", "scope", "runtime_authorized", "run_token", "contract_sha256",
        "input_sha256", "input_bytes", "expected_source_rows", "expected_segment_rows",
        "resource_caps", "count_budgets", "artifact_sha256", "owner_policy_packet_sha256",
        "owner_scope_path", "owner_scope_sha256", "independent_review_path",
        "independent_review_sha256", "independent_review_verdict", "independent_reviewer_id",
        "issued_by_coordinator", "issued_at_utc", "expires_at_utc", "hmac_key_authorized",
        "row_level_output_authorized",
    }
    review_fields = {"record_version", "verdict", "contract_sha256", "artifact_sha256",
                     "reviewer_id", "reviewed_at_utc", "path"}
    if not isinstance(grant, dict) or set(grant) != grant_fields:
        _error("COUNT_GRANT_SCHEMA_INVALID")
    if not isinstance(review, dict) or set(review) != review_fields or review.get("record_version") != 1:
        _error("COUNT_REVIEW_SCHEMA_INVALID")
    token = grant.get("run_token", "")
    checks = {
        "status": "AUTHORIZED", "verdict": "APPROVE", "scope": "P02_R24_COUNT_ONLY",
        "runtime_authorized": True, "contract_sha256": contract_hash,
        "input_sha256": contract["input"]["sha256"], "input_bytes": contract["input"]["bytes"],
        "expected_source_rows": contract["input"]["expected_total_rows"],
        "expected_segment_rows": contract["input"]["expected_segment_rows"],
        "resource_caps": contract["resource_caps"], "count_budgets": contract["count_budgets"],
        "artifact_sha256": pins, "independent_review_sha256": package.sha256_file(ROOT / review["path"]),
        "owner_policy_packet_sha256": package.sha256_file(ROOT / contract["authorization"]["owner_policy_packet_path"]),
        "owner_scope_path": contract["authorization"]["owner_execution_scope_path"],
        "owner_scope_sha256": contract["authorization"]["owner_execution_scope_sha256"],
        "independent_review_verdict": "APPROVE", "hmac_key_authorized": False,
        "row_level_output_authorized": False,
    }
    if any(grant.get(k) != v for k, v in checks.items()) or not TOKEN_RE.fullmatch(token):
        _error("FRESH_EXACT_COUNT_GRANT_REQUIRED")
    if review.get("verdict") != "APPROVE" or review.get("contract_sha256") != contract_hash or review.get("artifact_sha256") != pins:
        _error("FRESH_EXACT_INDEPENDENT_REVIEW_REQUIRED")
    if (review.get("reviewer_id") != grant.get("independent_reviewer_id")
            or grant.get("independent_review_verdict") != review.get("verdict")):
        _error("COUNT_REVIEW_GRANT_PROVENANCE_MISMATCH")
    review_path = (ROOT / review.get("path", "")).resolve(strict=True)
    grant_path = grant_path.resolve(strict=True)
    if ROOT.resolve() not in review_path.parents or ROOT.resolve() not in grant_path.parents:
        _error("ADMISSION_EVIDENCE_OUTSIDE_WORKSPACE")
    if grant.get("independent_review_path") != review.get("path"):
        _error("REVIEW_PATH_GRANT_MISMATCH")
    if grant.get("issued_by_coordinator") is not True or not grant.get("independent_reviewer_id"):
        _error("COORDINATOR_GRANT_PROVENANCE_REQUIRED")
    try:
        issued = datetime.fromisoformat(grant["issued_at_utc"].replace("Z", "+00:00"))
        expires = datetime.fromisoformat(grant["expires_at_utc"].replace("Z", "+00:00"))
        reviewed = datetime.fromisoformat(review["reviewed_at_utc"].replace("Z", "+00:00"))
    except (KeyError, TypeError, ValueError):
        _error("GRANT_TIMESTAMPS_INVALID")
    now = datetime.now(timezone.utc)
    if (issued.tzinfo is None or expires.tzinfo is None or reviewed.tzinfo is None
            or reviewed > issued or issued > now or expires <= now):
        _error("GRANT_EXPIRED_OR_NOT_YET_VALID")
    return token


def _emit_committed_success(receipt: dict) -> None:
    """Report a committed result; stdout transport failure cannot reverse the commit."""
    try:
        sys.stdout.write(json.dumps(receipt, sort_keys=True) + "\n")
        sys.stdout.flush()
    except Exception:
        # A closed pipe after the receipt commit is only a reporting failure.
        # Detach the broken stream so interpreter shutdown cannot re-raise it.
        try:
            sys.stdout.close()
        except Exception:
            pass
        try:
            sys.stdout = open(os.devnull, "w", encoding="utf-8")
        except Exception:
            sys.stdout = None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preflight-only", action="store_true")
    mode.add_argument("--run", action="store_true")
    parser.add_argument("--grant", type=Path)
    parser.add_argument("--independent-review", type=Path)
    args = parser.parse_args(argv)
    runtime_may_have_started = False
    try:
        result = package.offline_preflight()
        if result.get("status") != "READY_FOR_INDEPENDENT_REVIEW":
            _error("R24_OFFLINE_PREFLIGHT_FAILED")
        if args.preflight_only:
            print(json.dumps(result, sort_keys=True))
            return 0
        if args.grant is None or args.independent_review is None:
            _error("FRESH_REVIEW_AND_COORDINATOR_GRANT_REQUIRED")
        contract = package._load_contract()
        contract_hash = package.sha256_file(CONTRACT_PATH)
        r23.reject_reparse_path(args.grant)
        r23.reject_reparse_path(args.independent_review)
        grant_path = args.grant.resolve(strict=True)
        review_path = args.independent_review.resolve(strict=True)
        if ROOT.resolve() not in grant_path.parents or ROOT.resolve() not in review_path.parents:
            _error("ADMISSION_EVIDENCE_OUTSIDE_WORKSPACE")
        if grant_path.stat().st_size > 256 * 1024 or review_path.stat().st_size > 256 * 1024:
            _error("ADMISSION_EVIDENCE_SIZE_LIMIT")
        r23.reject_reparse_path(grant_path)
        r23.reject_reparse_path(review_path)
        grant = json.loads(grant_path.read_text(encoding="utf-8"))
        review = json.loads(review_path.read_text(encoding="utf-8"))
        review["path"] = review_path.relative_to(ROOT).as_posix()
        if grant.get("independent_review_path") != review["path"]:
            _error("REVIEW_PATH_GRANT_MISMATCH")
        if grant.get("independent_review_sha256") != package.sha256_file(review_path):
            _error("REVIEW_HASH_GRANT_MISMATCH")
        pins = package.runtime_artifact_pins(contract)
        if any(item.get("owner_status") not in {"ACCEPTED", "ACCEPTED_EARLIER"}
               for item in contract.get("owner_policy_decisions", [])):
            _error("COUNT_OWNER_POLICY_DECISIONS_OPEN")
        token = validate_grant(grant, review, contract=contract, contract_hash=contract_hash,
                               pins=pins, grant_path=grant_path)
        _require_trusted_issuance_boundary()
        # O_EXCL reservation happens before DockerRuntime exists.
        reserve_grant_once(token, contract_hash=contract_hash, grant_path=grant_path,
                           review_path=review_path)
        deadline = time.monotonic() + contract["resource_caps"]["maximum_run_seconds"]
        runtime = CountDockerRuntime(deadline)
        output_dir = runtime_output_path(token)
        runtime_may_have_started = True
        receipt = orchestrate(runtime, contract=contract, token=token, contract_hash=contract_hash,
                              output_dir=output_dir)
        _emit_committed_success(receipt)
        return 0
    except Exception as exc:
        code = str(exc) if re.fullmatch(r"[A-Z0-9_]+", str(exc)) else "COUNT_RUNTIME_FAILED"
        print(json.dumps({"status": "REFUSED_OR_FAILED", "code": code,
                          "docker_started": runtime_may_have_started}, sort_keys=True), file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
