"""Bounded inventory probe for exact cached P-02 images; no DB or host data mounts."""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import p02_legacy_audit as audit

ROOT = audit.ROOT
PACKAGE = ROOT / "docs/evidence/p02/r8-export/tooling-probe"
CONTRACT_PATH = PACKAGE / "tooling-contract.json"
RUNNER_PATH = Path(__file__).resolve()
STATE_DIR = PACKAGE / "run-state"
TOKEN_RE = re.compile(r"[a-f0-9]{24}\Z")
ID_RE = re.compile(r"[a-f0-9]{64}\Z")
IMAGE_INSPECT_FORMAT = '{{.Id}}|{{.Created}}|{{.Os}}/{{.Architecture}}|{{join .RepoDigests ","}}|{{json (index .Config "Entrypoint")}}|{{json (index .Config "Cmd")}}|{{json (index .Config "Volumes")}}|{{json (index .Config "Healthcheck")}}'
CONTAINER_INSPECT_FORMAT = '{{.Id}}|{{index .Config "Image"}}|{{index (index .Config "Labels") "org.openai.codex.p02.tooling.token"}}|{{index (index .Config "Labels") "org.openai.codex.p02.tooling.contract"}}|{{index (index .Config "Labels") "org.openai.codex.p02.tooling.candidate"}}|{{.State.Status}}|{{json .Mounts}}|{{.HostConfig.NetworkMode}}|{{json (index .HostConfig "PortBindings")}}|{{.HostConfig.ReadonlyRootfs}}|{{.HostConfig.Memory}}|{{.HostConfig.MemorySwap}}|{{.HostConfig.NanoCpus}}|{{.HostConfig.PidsLimit}}|{{index .Config "User"}}|{{json (index .Config "Entrypoint")}}|{{json (index .Config "Cmd")}}|{{json .HostConfig.CapDrop}}|{{json .HostConfig.SecurityOpt}}|{{.HostConfig.RestartPolicy.Name}}|{{.HostConfig.LogConfig.Type}}|{{json (index .Config "Volumes")}}|{{json (index .Config "Healthcheck")}}|{{json (index .HostConfig "Tmpfs")}}'
PROBE = r'''import base64,hashlib,importlib.metadata,json,os,pathlib,platform,subprocess,sys,sysconfig
MAX_B=67108864; MAX_F=10000
def sha(p):
 h=hashlib.sha256()
 with open(p,"rb") as f:
  for b in iter(lambda:f.read(1024*1024),b""): h.update(b)
 return h.hexdigest()
def stdlib():
 root=pathlib.Path(sysconfig.get_path("stdlib")); h=hashlib.sha256(); count=size=0
 skip={"site-packages","dist-packages","__pycache__"}
 for base,dirs,files in os.walk(root):
  dirs[:]=sorted(d for d in dirs if d not in skip)
  for name in sorted(files):
   p=pathlib.Path(base)/name
   if p.is_symlink(): continue
   if p.suffix in {".pyc",".pyo"}: continue
   try:
    n=p.stat().st_size
    if count>=MAX_F or size+n>MAX_B: raise RuntimeError("stdlib inventory cap")
    rel=p.relative_to(root).as_posix().encode(); h.update(len(rel).to_bytes(4,"big")); h.update(rel)
    with p.open("rb") as f:
     for b in iter(lambda:f.read(1024*1024),b""): h.update(b)
    count+=1; size+=n
   except OSError: continue
 return {"files":count,"bytes":size,"sha256":h.hexdigest()}
def libc():
 name,ver=platform.libc_ver()
 if "musl" in name.lower(): return "musl"
 if "glibc" in name.lower() or name.lower()=="gnu libc": return "glibc"
 try:
  p=subprocess.run(["/bin/sh","-c","ldd --version 2>&1"],capture_output=True,text=True,timeout=2)
  s=(p.stdout+p.stderr).lower()
  if "musl" in s:return "musl"
  if "glibc" in s or "gnu libc" in s:return "glibc"
 except Exception: pass
 return "unknown"
def main():
 out={"python":{"version":platform.python_version(),"implementation":platform.python_implementation(),"stdlib":stdlib()},"libc_family":libc(),"binaries":{},"psycopg":None}
 for x in ("python","python3","postgres","pg_ctl","pg_config","psql","sha256sum","ldd"):
  import shutil
  p=shutil.which(x)
  if p:
   row={"path":p}
   try:
    q=subprocess.run([p,"--version"],capture_output=True,text=True,timeout=3)
    row["version"]=(q.stdout+q.stderr).strip()[:240]
   except Exception: row["version"]="unavailable"
   try: row["sha256"]=sha(p)
   except OSError: row["sha256"]=None
   out["binaries"][x]=row
 try:
  import psycopg
  try: from psycopg import pq
  except Exception: pq=None
  binary=None
  for n in ("psycopg-binary","psycopg_binary"):
   try: binary=importlib.metadata.version(n); break
   except importlib.metadata.PackageNotFoundError: pass
  out["psycopg"]={"version":getattr(psycopg,"__version__",None),"distribution":importlib.metadata.version("psycopg"),"binary_distribution":binary,"pq_implementation":getattr(pq,"__impl__",None),"libpq_version":pq.version() if pq else None}
 except Exception: out["psycopg"]={"available":False}
 print(json.dumps(out,separators=(",",":"),sort_keys=True))
main()
'''
SHELL_FALLBACK = r'''printf '{"python":null,"libc_family":"unknown","binaries":{'
sep=''; for x in python python3 postgres pg_ctl pg_config psql sha256sum ldd; do p="$(command -v "$x" 2>/dev/null || true)"; if [ -n "$p" ]; then v="$("$p" --version 2>&1 | head -c 240 | tr -cd '[:alnum:] ._:+/-')"; p="$(printf '%s' "$p" | tr -cd '[:alnum:] ._:+/-')"; printf '%s"%s":{"path":"%s","version":"%s"}' "$sep" "$x" "$p" "$v"; sep=,; fi; done
printf '},"psycopg":null}\n'
'''


class ProbeError(audit.AuditError):
    def __init__(self, message, receipt=None):
        super().__init__(message)
        self.receipt = receipt


def load_contract() -> tuple[dict, str]:
    c = audit.read_json(CONTRACT_PATH)
    h = audit.sha256_file(CONTRACT_PATH)
    if c.get("contract_version") != 1 or c.get("action") != "cached-image-tooling-probe-once":
        raise ProbeError("unsupported tooling probe contract")
    if c.get("docker_endpoint") != audit.DOCKER_ENDPOINT:
        raise ProbeError("Docker endpoint differs from pinned local engine")
    helper = audit.repo_path(c.get("support_helper", {}).get("path", ""))
    if audit.sha256_file(helper) != c.get("support_helper", {}).get("sha256") or helper != Path(audit.__file__).resolve():
        raise ProbeError("pinned Docker helper changed")
    startup = audit.repo_path(c.get("image_startup_metadata", {}).get("path", ""))
    if audit.sha256_file(startup) != c.get("image_startup_metadata", {}).get("sha256"):
        raise ProbeError("pinned cached-image startup metadata changed")
    if len(c.get("candidates", [])) != 3 or any(not ID_RE.fullmatch(x["id"].removeprefix("sha256:")) for x in c["candidates"]):
        raise ProbeError("candidate identity allowlist is invalid")
    template_check_path = audit.repo_path(c.get("image_template_check", {}).get("path", ""))
    if audit.sha256_file(template_check_path) != c.get("image_template_check", {}).get("sha256"):
        raise ProbeError("pinned corrected-template metadata receipt changed")
    receipt = audit.read_json(template_check_path)
    if (receipt.get("status") != "PASS" or receipt.get("format") != IMAGE_INSPECT_FORMAT
            or receipt.get("format_argv_count") != 1 or receipt.get("container_actions") is not False
            or receipt.get("database_access") is not False or receipt.get("env_or_secret_fields_requested") is not False):
        raise ProbeError("corrected-template metadata receipt is not an exact read-only PASS")
    rows = receipt.get("images")
    if not isinstance(rows, list) or len(rows) != len(c["candidates"]):
        raise ProbeError("corrected-template receipt candidate count mismatch")
    for row, candidate in zip(rows, c["candidates"]):
        expected = {"id": candidate["id"], "created": candidate["created"], "platform": c["platform"],
                    "repo_digests": [candidate["repo_digest"]], "entrypoint": candidate["entrypoint"],
                    "command": candidate["command"], "declared_volumes": candidate["declared_volumes"],
                    "healthcheck": candidate["healthcheck"]}
        if row.get("image_id") != candidate["id"] or row.get("exit_code") != 0 or row.get("metadata") != expected:
            raise ProbeError("corrected-template receipt metadata differs from the exact candidate contract")
    return c, h


def grant_token(grant: dict, contract: dict, contract_hash: str, runner_hash: str, *, cleanup=False) -> str:
    token = grant.get("run_token", "")
    limits = contract["limits"]
    checks = {"status": "AUTHORIZED", "verdict": "APPROVE", "runtime_authorized": True,
              "action": contract["action"], "contract_sha256": contract_hash,
              "runner_sha256": runner_hash, "support_helper_sha256": contract["support_helper"]["sha256"], "candidates": contract["candidates"],
              "resource_caps": limits, "independent_review_verdict": "APPROVE"}
    if not TOKEN_RE.fullmatch(token) or any(grant.get(k) != v for k, v in checks.items()):
        raise ProbeError("grant is absent, stale, or does not exactly match the reviewed probe")
    for key in ("grant_id", "issued_by_coordinator", "independent_reviewer_id", "independent_review_path", "independent_review_sha256", "owner_scope_path", "owner_scope_sha256"):
        if not grant.get(key): raise ProbeError("grant lacks required Coordinator, review, or owner scope provenance")
    review = audit.repo_path(grant["independent_review_path"])
    owner = audit.repo_path(grant["owner_scope_path"])
    if audit.sha256_file(review) != grant["independent_review_sha256"] or audit.sha256_file(owner) != grant["owner_scope_sha256"]:
        raise ProbeError("pinned review or owner scope hash mismatch")
    try:
        issued = datetime.fromisoformat(grant["issued_at_utc"].replace("Z", "+00:00"))
        expires = datetime.fromisoformat(grant["expires_at_utc"].replace("Z", "+00:00"))
    except (KeyError, TypeError, ValueError) as exc: raise ProbeError("grant timestamps are invalid") from exc
    now = datetime.now(timezone.utc)
    if issued.tzinfo is None or expires.tzinfo is None or issued > now or expires <= issued or (expires <= now and not cleanup):
        raise ProbeError("grant is expired or not yet valid")
    return token


def _docker(args, deadline, seconds=15, cap=65536):
    result = audit.docker(args, timeout=audit.bounded_timeout(deadline, seconds), stdout_limit_bytes=cap)
    if result.returncode:
        raise ProbeError("bounded Docker operation failed")
    return result.stdout.decode("utf-8", "strict").strip()


def image_inspect_args(candidate):
    return ["image", "inspect", candidate["id"], "--format", IMAGE_INSPECT_FORMAT]


def image_metadata(candidate, deadline):
    raw = _docker(image_inspect_args(candidate), deadline, 15, 4096)
    parts = raw.split("|", 7)
    if len(parts) != 8 or parts[0] != candidate["id"] or parts[1] != candidate["created"] or parts[2] != "linux/amd64":
        raise ProbeError("cached image identity or platform differs from contract")
    if candidate["repo_digest"] not in parts[3].split(",") or json.loads(parts[4]) != candidate["entrypoint"] or json.loads(parts[5]) != candidate["command"]:
        raise ProbeError("cached image digest or default command differs from contract")
    volumes, healthcheck = json.loads(parts[6]), json.loads(parts[7])
    if volumes != candidate["declared_volumes"] or healthcheck != candidate["healthcheck"]:
        raise ProbeError("cached image declared volumes or healthcheck differ from reviewed metadata")
    return {"id": parts[0], "created": parts[1], "platform": parts[2],
            "repo_digests": parts[3].split(","), "entrypoint": json.loads(parts[4]),
            "command": json.loads(parts[5]), "declared_volumes": volumes, "healthcheck": healthcheck}


def _container_view(cid, deadline):
    raw = _docker(["inspect", "--format", CONTAINER_INSPECT_FORMAT, cid], deadline, 10, 8192)
    p = raw.split("|", 23)
    if len(p) != 24: raise ProbeError("container inspection response malformed")
    return p


def inspect_matches(p, cid, candidate, token, contract_hash, contract):
    return not inspect_diagnostics(p, cid, candidate, token, contract_hash, contract)


def inspect_diagnostics(p, cid, candidate, token, contract_hash, contract):
    """Return field-level, allowlisted diagnostics without exposing host paths/options."""
    cap = contract["limits"]
    failures = []
    def check(field, passed, expected=True, actual=False):
        if not passed:
            failures.append({"field": field, "expected": expected, "actual": actual})
    try:
        mounts = json.loads(p[6])
    except (TypeError, ValueError):
        mounts = None
    expected_tmpfs = candidate["scratch_tmpfs"]
    if expected_tmpfs:
        path = next(iter(expected_tmpfs))
        # Docker Desktop may omit a --tmpfs declaration from .Mounts until start.
        # Any materialized row must still be exactly the expected tmpfs.
        shape_ok = isinstance(mounts, list) and (mounts == [] or (
            len(mounts) == 1 and isinstance(mounts[0], dict)
            and mounts[0].get("Type") == "tmpfs" and mounts[0].get("Destination") == path
            and mounts[0].get("Source", "") == "" and mounts[0].get("RW") is True))
        check("mount.materialized_shape", shape_ok)
    else:
        check("mount.materialized_empty", mounts == [])
    try:
        healthcheck = json.loads(p[22])
        host_tmpfs = json.loads(p[23])
        ports = json.loads(p[8])
        declared_volumes = json.loads(p[21])
        caps = json.loads(p[17])
        security = json.loads(p[18])
        entrypoint, command = json.loads(p[15]), json.loads(p[16])
    except (TypeError, ValueError):
        return failures + [{"field": "inspect.json_fields_valid", "expected": True, "actual": False}]
    health_disabled = healthcheck is None or (isinstance(healthcheck, dict) and healthcheck.get("Test") == ["NONE"])
    tmpfs_matches = host_tmpfs == expected_tmpfs if expected_tmpfs else host_tmpfs in (None, {})
    check("identity.matches_allowlist", _identity_matches(p, cid, candidate, token, contract_hash))
    check("host.network_disabled", p[7] == "none")
    check("host.port_bindings_empty", ports in (None, {}))
    check("host.readonly_rootfs", p[9] == "true")
    for index, field, expected in ((10, "host.memory_bytes", cap["container_memory_bytes"]),
                                   (11, "host.memory_swap_bytes", cap["container_memory_swap_bytes"]),
                                   (12, "host.nano_cpus", int(float(cap["cpus"]) * 1_000_000_000)),
                                   (13, "host.pids_limit", cap["pids"])):
        try: actual = int(p[index])
        except (TypeError, ValueError): actual = None
        check(field, actual == expected, expected, actual)
    check("config.user_is_unprivileged", p[14] == "65534:65534")
    check("config.entrypoint_allowlisted", entrypoint == ["/bin/sh"])
    check("config.command_allowlisted", command == ["-c", "sleep 90"])
    check("host.capabilities_dropped", caps == ["ALL"])
    check("host.no_new_privileges", security == ["no-new-privileges:true"])
    check("host.restart_disabled", p[19] == "no")
    check("host.logging_disabled", p[20] == "none")
    check("config.volumes_match_image", declared_volumes == candidate["declared_volumes"])
    check("config.healthcheck_disabled", health_disabled)
    check("host.tmpfs_declaration_matches", tmpfs_matches)
    return failures


def validate_effective_tmpfs(mountinfo, candidate):
    """Inspect only the allowlisted target and return normalized diagnostics."""
    expected = candidate["scratch_tmpfs"]
    target = next(iter(expected), None)
    found = []
    for line in mountinfo.splitlines():
        fields = line.split()
        try:
            sep = fields.index("-")
            if fields[4] == target:
                found.append((set(fields[5].split(",")), fields[sep + 1], fields[sep + 2], set(fields[sep + 3].split(","))))
        except (IndexError, ValueError):
            continue
    if target is None:
        return [{"field": "effective_mount.scratch_absent", "expected": True, "actual": bool(found)}] if found else []
    if len(found) != 1:
        return [{"field": "effective_mount.scratch_count", "expected": 1, "actual": len(found)}]
    mount_opts, fs_type, source, super_opts = found[0]
    options = mount_opts | super_opts
    size = None
    size_values = [x for x in options if x.startswith("size=")]
    if len(size_values) == 1:
        try: size = audit.tmpfs_size_bytes(size_values[0])
        except (TypeError, ValueError): pass
    size_expected = audit.tmpfs_size_bytes(next(iter(expected.values())))
    normalized_source = "tmpfs" if source == "tmpfs" else "OTHER"
    checks = (("type", fs_type == "tmpfs", "tmpfs", fs_type if fs_type in {"tmpfs", "ext4", "overlay", "9p"} else "OTHER"),
              ("source", normalized_source == "tmpfs", "tmpfs", normalized_source),
              ("rw", "rw" in mount_opts and "ro" not in mount_opts, True, "rw" in mount_opts and "ro" not in mount_opts),
              ("nosuid", "nosuid" in options, True, "nosuid" in options),
              ("nodev", "nodev" in options, True, "nodev" in options),
              ("noexec", "noexec" in options, True, "noexec" in options),
              ("size_bytes", size == size_expected, size_expected, size))
    return [{"field": "effective_mount.scratch." + name, "expected": want, "actual": got}
            for name, passed, want, got in checks if not passed]


def _identity_matches(p, cid, candidate, token, contract_hash):
    return p[0] == cid and p[1] == candidate["id"] and p[2] == token and p[3] == contract_hash and p[4] == candidate["id"]


def create_args(candidate, token, contract_hash, contract):
    lim = contract["limits"]
    name = f"p02-r8-probe-{token}-{candidate['id'][-12:]}"
    labels = ["--label", f"org.openai.codex.p02.tooling.token={token}", "--label", f"org.openai.codex.p02.tooling.contract={contract_hash}", "--label", f"org.openai.codex.p02.tooling.candidate={candidate['id']}"]
    tmpfs_args = [arg for path, options in candidate["scratch_tmpfs"].items() for arg in ("--tmpfs", f"{path}:{options}")]
    return ["create", "--pull=never", "--name", name, *labels, "--network=none", "--no-healthcheck", *tmpfs_args, "--restart=no", "--log-driver=none", "--memory", str(lim["container_memory_bytes"]), "--memory-swap", str(lim["container_memory_swap_bytes"]), "--cpus", lim["cpus"], "--pids-limit", str(lim["pids"]), "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges:true", "--user", "65534:65534", "--entrypoint", "/bin/sh", candidate["id"], "-c", "sleep 90"]


def _cleanup(cid, deadline):
    if not ID_RE.fullmatch(cid): return "INVALID_ID"
    try:
        # --volumes applies only to anonymous volumes attached to this exact container ID.
        result = audit.docker(["rm", "--force", "--volumes", cid], timeout=audit.bounded_timeout(deadline, 15), stdout_limit_bytes=1024)
        return "REMOVED" if result.returncode == 0 else "REMOVE_FAILED"
    except Exception: return "REMOVE_FAILED"


def _recover_candidate(candidate, token, contract_hash, contract, deadline):
    labels = ["--filter", f"label=org.openai.codex.p02.tooling.token={token}", "--filter", f"label=org.openai.codex.p02.tooling.contract={contract_hash}", "--filter", f"label=org.openai.codex.p02.tooling.candidate={candidate['id']}"]
    try:
        found = _docker(["ps", "--all", "--quiet", "--no-trunc", *labels], deadline, 10, 4096).splitlines()
    except Exception: return {"outcome": "DISCOVERY_FAILED", "ids": []}
    found = [x.strip() for x in found if x.strip()]
    if not found: return {"outcome": "NO_MATCH", "ids": []}
    if len(found) != 1: return {"outcome": "AMBIGUOUS_MATCHES", "ids": found}
    if not ID_RE.fullmatch(found[0]): return {"outcome": "INVALID_ID", "ids": found}
    cid = found[0]
    try:
        view = _container_view(cid, deadline)
        if not _identity_matches(view, cid, candidate, token, contract_hash):
            return {"outcome": "IDENTITY_MISMATCH", "ids": [cid], "cleanup_outcome": "NOT_ATTEMPTED"}
    except Exception: return {"outcome": "IDENTITY_MISMATCH", "ids": [cid]}
    try: isolation_matches = inspect_matches(view, cid, candidate, token, contract_hash, contract)
    except Exception: isolation_matches = False
    cleanup_outcome = _cleanup(cid, deadline)
    outcome = cleanup_outcome if isolation_matches else ("REMOVED_AFTER_ISOLATION_MISMATCH" if cleanup_outcome == "REMOVED" else cleanup_outcome)
    return {"outcome": outcome, "ids": [cid], "isolation_verified": isolation_matches, "cleanup_outcome": cleanup_outcome}


def probe_command():
    code = base64.b64encode(PROBE.encode()).decode()
    return ("if command -v python3 >/dev/null 2>&1; then python3 -c 'exec(__import__(\"base64\").b64decode(\"" + code + "\"))'; "
            "elif command -v python >/dev/null 2>&1; then python -c 'exec(__import__(\"base64\").b64decode(\"" + code + "\"))'; else\n"
            + SHELL_FALLBACK + "fi")


def _write_json(path, value):
    path.write_text(json.dumps(value, sort_keys=True, separators=(",", ":")), encoding="utf-8")


def probe_one(candidate, token, contract, contract_hash, deadline, cleanup_deadline):
    image = image_metadata(candidate, deadline)
    # Persist exact create intent before create so interruption recovery can use full labels.
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    state = STATE_DIR / f"{token}-{candidate['id'][-12:]}.json"
    receipt = {"candidate_id": candidate["id"], "role": candidate["role"], "image_inspected": True,
               "create_attempted": True, "container_id": None, "created_config_verified": False,
               "started_config_verified": False, "exec_outcome": "NOT_ATTEMPTED", "cleanup_outcome": "NOT_REQUIRED",
               "recovery": None, "inspection_diagnostics": []}
    _write_json(state, {"token": token, "contract_sha256": contract_hash, **receipt})
    cid = None
    failure = None
    inventory = None
    try:
        out = _docker(create_args(candidate, token, contract_hash, contract), deadline, 15, 1024)
        cid = out.splitlines()[-1].strip()
        if not ID_RE.fullmatch(cid):
            cid = None
            raise ProbeError("Docker create returned an invalid container identity")
        receipt["container_id"] = cid
        p = _container_view(cid, deadline)
        diagnostics = inspect_diagnostics(p, cid, candidate, token, contract_hash, contract)
        if p[5] != "created":
            diagnostics.append({"field": "state.created", "expected": "created",
                                "actual": p[5] if p[5] in {"created", "running", "exited", "paused", "restarting"} else "OTHER"})
        receipt["inspection_diagnostics"] = diagnostics
        if diagnostics:
            raise ProbeError("created probe container does not match exact isolation contract")
        receipt["created_config_verified"] = True
        _docker(["start", cid], deadline, 10, 1024)
        p = _container_view(cid, deadline)
        diagnostics = inspect_diagnostics(p, cid, candidate, token, contract_hash, contract)
        if p[5] != "running":
            diagnostics.append({"field": "state.running", "expected": "running",
                                "actual": p[5] if p[5] in {"created", "running", "exited", "paused", "restarting"} else "OTHER"})
        receipt["inspection_diagnostics"] = diagnostics
        if diagnostics:
            raise ProbeError("started probe container does not match exact isolation contract")
        receipt["started_config_verified"] = True
        try:
            mountinfo = _docker(["exec", cid, "cat", "/proc/self/mountinfo"], deadline, 5, 65536)
            mount_diagnostics = validate_effective_tmpfs(mountinfo, candidate)
        except Exception:
            mount_diagnostics = [{"field": "effective_mount.readable", "expected": True, "actual": False}]
        receipt["effective_mount_diagnostics"] = mount_diagnostics
        if mount_diagnostics:
            raise ProbeError("effective scratch mount does not match exact isolation contract")
        output = _docker(["exec", cid, "/bin/sh", "-c", probe_command()], deadline, 45, contract["limits"]["stdout_per_image_bytes"])
        result = json.loads(output)
        if not isinstance(result, dict) or set(result) != {"python", "libc_family", "binaries", "psycopg"} or result["libc_family"] not in {"musl", "glibc", "unknown"}:
            raise ProbeError("probe output failed allowlisted schema validation")
        if len(json.dumps(result, separators=(",", ":")).encode()) > contract["limits"]["stdout_per_image_bytes"]:
            raise ProbeError("probe output exceeds evidence limit")
        inventory = result
        receipt["exec_outcome"] = "PASSED"
    except Exception as exc:
        failure = exc
        receipt["exec_outcome"] = "FAILED" if receipt["started_config_verified"] else "NOT_REACHED"
        if cid is None:
            receipt["recovery"] = _recover_candidate(candidate, token, contract_hash, contract, cleanup_deadline)
    if cid is not None:
        receipt["cleanup_outcome"] = _cleanup(cid, cleanup_deadline)
        if receipt["cleanup_outcome"] != "REMOVED" and failure is None:
            failure = ProbeError("exact owned probe container cleanup failed; use the pinned recovery command")
    _write_json(state, {"token": token, "contract_sha256": contract_hash, **receipt})
    if failure is not None:
        raise ProbeError(str(failure), receipt) from failure
    return {"role": candidate["role"], "image": image, "inventory": inventory, "receipt": receipt}


def probe_all(contract, contract_hash, token):
    started = time.monotonic()
    work_deadline = started + contract["limits"]["wall_seconds_total"] - contract["limits"]["cleanup_reserve_seconds"]
    cleanup_deadline = started + contract["limits"]["wall_seconds_total"]
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    used_marker = STATE_DIR / f"{token}-grant-consumed.json"
    if used_marker.exists(): raise ProbeError("one-use grant token was already consumed; recovery only")
    used_marker.write_text(json.dumps({"token": token, "contract_sha256": contract_hash, "consumed_utc": datetime.now(timezone.utc).isoformat()}, sort_keys=True), encoding="utf-8")
    rows = []
    for candidate in contract["candidates"]:
        try:
            rows.append(probe_one(candidate, token, contract, contract_hash, work_deadline, cleanup_deadline))
        except ProbeError as exc:
            result = {"status": "FAILED", "runtime_approved": False, "database_access": False,
                      "images": rows, "failed_candidate": exc.receipt or {
                          "candidate_id": candidate["id"], "role": candidate["role"],
                          "image_inspected": False, "create_attempted": False,
                          "cleanup_outcome": "NOT_REQUIRED", "recovery": None}}
            _write_json(STATE_DIR / f"{token}-receipt.json", result)
            exc.receipt = result
            raise
    result = {"status": "TOOLING_PROBED", "runtime_approved": False, "database_access": False, "images": rows}
    _write_json(STATE_DIR / f"{token}-receipt.json", result)
    encoded = json.dumps(result, separators=(",", ":"), sort_keys=True).encode()
    if len(encoded) > contract["limits"]["evidence_total_bytes"]: raise ProbeError("total evidence exceeds contract cap")
    return result


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--preflight-only", action="store_true")
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--recover-create-token")
    parser.add_argument("--grant", type=Path)
    args = parser.parse_args(argv)
    try:
        contract, ch = load_contract()
        if args.preflight_only:
            print(json.dumps({"status": "READY_FOR_ISOLATION_REVIEW_ONLY", "contract_sha256": ch, "runtime_approved": False, "container_created": False}))
            return 0
        if not args.grant: raise ProbeError("Docker probe requires a fresh exact Coordinator grant")
        grant_path = audit.checked_repo_file(args.grant)
        grant = audit.read_json(grant_path)
        token = grant_token(grant, contract, ch, audit.sha256_file(RUNNER_PATH), cleanup=bool(args.recover_create_token))
        if args.recover_create_token:
            if args.recover_create_token != token: raise ProbeError("recovery token differs from grant")
            marker = STATE_DIR / f"{token}-grant-consumed.json"
            if not marker.is_file(): raise ProbeError("no persisted create attempt exists for this recovery token")
            deadline = time.monotonic() + 60
            rows = [{"candidate_id": c["id"], **_recover_candidate(c, token, ch, contract, deadline)} for c in contract["candidates"]]
            receipt = {"status": "RECOVERY_ATTEMPTED", "results": rows, "runtime_approved": False}
            _write_json(STATE_DIR / f"{token}-recovery-receipt.json", receipt)
            print(json.dumps(receipt))
            return 0 if all(x["outcome"] in {"NO_MATCH", "REMOVED", "REMOVED_AFTER_ISOLATION_MISMATCH"} for x in rows) else 2
        if not args.run: raise ProbeError("Docker probe requires --run and a fresh exact Coordinator grant")
        print(json.dumps(probe_all(contract, ch, token), separators=(",", ":"), sort_keys=True))
        return 0
    except (ProbeError, audit.AuditError, OSError, ValueError, TypeError, KeyError, IndexError, json.JSONDecodeError) as exc:
        output = {"status": "REFUSED_OR_FAILED", "reason": str(exc)}
        if isinstance(exc, ProbeError) and exc.receipt is not None: output["receipt"] = exc.receipt
        print(json.dumps(output))
        return 2


if __name__ == "__main__": raise SystemExit(main())
