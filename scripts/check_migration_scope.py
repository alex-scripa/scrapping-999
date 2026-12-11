#!/usr/bin/env python3
"""Read-only governance scope/traceability check; optional sanitized final manifest."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
from datetime import datetime, timezone
import sys

ROOT = Path(__file__).resolve().parents[1]
RUN = "docs/evidence/migration-2026-10-30"
FINAL = RUN + "/final-snapshot.json"
MUTABLE = {"AGENTS.md", "README.md", "docs/README.md"}
ADDED = {
    "PROJECT_GOALS.md", "requirements.md", "specification.md", "implementation-plan.md",
    "PROJECT_STATE.md", "CHANGELOG.md", "docs/migration-baseline.md",
    "docs/governance-baseline.md", "docs/acceptance.md", "docs/testing.md",
    "docs/codex-collaboration.md", "docs/governance-reviews/migration-handoff.md",
    RUN + "/input-snapshot.json", RUN + "/writer-checks.json", FINAL,
    "scripts/update_progress_artifacts.py", "scripts/check_migration_scope.py",
    "scripts/tests/test_update_progress_artifacts.py", "scripts/smoke.sh", "scripts/smoke.ps1", "scripts/smoke.py",
}
RID = r"(?:(?:REQ|NFR|OWN)-\d{3,}|TECH-\d{2,})"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT).decode("utf-8").strip()


def current_manifest():
    paths = set(subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=ROOT).decode("utf-8").split("\0")) - {""}
    return {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest()
            for p in sorted(paths) if (ROOT / p).is_file() and p != FINAL}


def digest(manifest):
    return hashlib.sha256("".join(p + "\0" + h + "\n"
        for p, h in sorted(manifest.items())).encode("utf-8")).hexdigest()


def inspect(writing=False):
    baseline = json.loads((ROOT / RUN / "input-snapshot.json").read_text(encoding="utf-8"))
    old = baseline["manifest"]
    current = current_manifest()
    changed = sorted(p for p in old if p in current and old[p] != current[p])
    deleted = sorted(set(old) - set(current))
    added = sorted(set(current) - set(old))
    errors = []
    if set(changed) - MUTABLE:
        errors.append("unauthorized modified files: " + str(sorted(set(changed) - MUTABLE)))
    if deleted:
        errors.append("deleted input files: " + str(deleted))
    if set(added) - ADDED:
        errors.append("unauthorized added files: " + str(sorted(set(added) - ADDED)))
    required = ADDED - ({FINAL} if writing else set())
    missing = [p for p in required if not (ROOT / p).is_file()]
    if missing:
        errors.append("missing migration deliverables: " + str(sorted(missing)))
    if git("rev-parse", "HEAD") != baseline["head"] or git("branch", "--show-current") != baseline["branch"]:
        errors.append("HEAD/branch changed")
    if git("diff", "--cached", "--name-only"):
        errors.append("staged changes present")
    hook = subprocess.run(["git", "config", "--get", "core.hooksPath"],
                          cwd=ROOT, capture_output=True, text=True).stdout.strip()
    if hook != baseline["hooksPath"]:
        errors.append("hooksPath changed")
    # Existing text must remain verbatim as an additive section; CRLF normalized by Git-style text reads.
    additions = {
        "AGENTS.md": "\n## Codex governance — BROWNFIELD",
        "README.md": "\n## Governance baseline — 2026-10-30",
        "docs/README.md": "\n## Governance baseline — 2026-10-30",
    }
    # Check source portion against stored original byte hash allowing original CRLF.
    for p in changed:
        marker = additions[p]
        content = (ROOT / p).read_bytes()
        text = content.decode("utf-8")
        if marker not in text.replace("\r\n", "\n"):
            errors.append("missing additive marker: " + p)
            continue
        prefix = text.replace("\r\n", "\n").split(marker, 1)[0].rstrip("\n") + "\n"
        candidates = [prefix.encode(), prefix.replace("\n", "\r\n").encode()]
        if old[p] not in {hashlib.sha256(c).hexdigest() for c in candidates}:
            errors.append("original content not preserved: " + p)
    requirements = (ROOT / "requirements.md").read_text(encoding="utf-8")
    expected = set()
    for p in ["docs/brownfield-assessment.md", "docs/owner-requirements-matrix.md"]:
        expected.update(re.findall(r"^\| (" + RID + r")\b", (ROOT / p).read_text(encoding="utf-8"), re.M))
    headings = list(re.finditer(r"^### (" + RID + r")\b[^\n]*", requirements, re.M))
    actual = [m.group(1) for m in headings]
    if set(actual) != expected or len(actual) != len(expected):
        errors.append("source-to-inventory IDs mismatch/duplicate")
    goals = (ROOT / "PROJECT_GOALS.md").read_text(encoding="utf-8")
    scs = set(re.findall(r"^\| (SC-\d{3})\b", goals, re.M))
    plan = (ROOT / "implementation-plan.md").read_text(encoding="utf-8")
    used_sc = set()
    assigned = {}
    for i, h in enumerate(headings):
        block = requirements[h.end():headings[i+1].start() if i+1 < len(headings) else len(requirements)]
        linked = set(re.findall(r"SC-\d{3}", block))
        used_sc.update(linked)
        if not linked or linked - scs:
            errors.append(h.group(1) + ": missing/unknown SC")
        m = re.search(r"\*\*Milestone:\*\* (P-\d{2})", block)
        if not m:
            errors.append(h.group(1) + ": missing milestone")
            continue
        assigned[h.group(1)] = m.group(1)
        if "### " + m.group(1) + " —" not in plan:
            errors.append(h.group(1) + ": unknown milestone")
    if scs - used_sc:
        errors.append("orphan SC: " + str(sorted(scs - used_sc)))
    for phase in ["P-01", "P-02", "P-03", "P-04"]:
        block = plan.split("### " + phase + " —", 1)[1].split("\n### ", 1)[0]
        row = re.search(r"\*\*REQ / NFR / OWN / TECH:\*\* ([^\n]+)", block)
        ids = set(re.findall(RID, row.group(1))) if row else set()
        if ids != {k for k, v in assigned.items() if v == phase}:
            errors.append(phase + ": milestone crosswalk mismatch")
    # Check links in all changed/new governance Markdown, ignoring remote URLs and local anchors.
    for p in sorted((set(added) | set(changed))):
        if not p.endswith(".md"):
            continue
        text = (ROOT / p).read_text(encoding="utf-8")
        for link in re.findall(r"\]\(([^)]+)\)", text):
            path = link.split("#", 1)[0]
            if not path or re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", path):
                continue
            resolved = ((ROOT / p).parent / path).resolve()
            if writing and resolved == (ROOT / FINAL).resolve():
                continue
            if not resolved.exists():
                errors.append(p + ": broken link " + link)
    if (ROOT / FINAL).exists() and not writing:
        final = json.loads((ROOT / FINAL).read_text(encoding="utf-8"))
        if final["manifest"] != current or final["manifest_sha256"] != digest(current):
            errors.append("final manifest stale")
    return errors, {"manifest": current, "manifest_sha256": digest(current),
                    "modified_existing": changed, "added": added, "deleted": deleted,
                    "requirement_count": len(actual), "sc_count": len(scs)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write-manifest", action="store_true")
    args = parser.parse_args()
    errors, result = inspect(args.write_manifest)
    if errors:
        for e in errors:
            print("ERROR: " + e, file=sys.stderr)
        return 1
    if args.write_manifest:
        result.update({"timestamp_utc": datetime.now(timezone.utc).isoformat(),
                       "user_date": "2026-10-30 Europe/Bucharest",
                       "branch": git("branch", "--show-current"), "head": git("rev-parse", "HEAD"),
                       "command": "D:/Miniconda3/python.exe -B scripts/check_migration_scope.py --write-manifest",
                       "result": "scope/traceability checks passed", "exit_code": 0,
                       "excluded": [FINAL],
                       "algorithm": "sorted unique existing Git cached/others non-ignored paths; UTF-8 path+NUL+lowercase SHA256+LF",
                       "limit": "writer check; not independent evidence or acceptance"})
        (ROOT / FINAL).write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Scope/traceability consistency: %d IDs, %d SC; %d modified existing, %d added; no product drift" %
          (result["requirement_count"], result["sc_count"],
           len(result["modified_existing"]), len(result["added"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
