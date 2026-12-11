**APPROVE — one bounded research-only R22 export attempt, conditional on a fresh exact one-use Coordinator grant and the existing fixed protected-key path.**

Reviewed dirty HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`. Approval binds the verified working-tree pins, not HEAD alone.

**EV-001.R21.1 CLOSED.** R22 preserves the 512-byte sidecar limit and permits 551 bytes for persisted evidence: 512 + exactly 39 bytes of canonical envelope overhead. The original 475 → 514-byte reproduction passes actual `read_worker_failure()` and `persist_worker_failure()`. R21→R22 changes only that bound and revision/output paths. Worker R7, algorithm R5 and inherited isolation/retention behavior remain unchanged.

**EV-001.R22.1 — nonblocking evidence inaccuracy.** Handoff/verification describe 475/514 as the largest valid payload/envelope. That is the largest tested fixture, not the schema maximum. Independently constructed valid metrics with six five-digit segment counts, longest permitted stage/substage and rule produce **487/526 bytes**. Actual read/persist succeeds, within 551 bytes. Fixture exit **0**, removed afterward. This does not defeat the corrected bound.

Fresh checks:

- **PASS, exit 0:** inline SHA-256 verification: **48 source pins and six snapshot pins match**; in-memory compilation succeeds; complete 11-entry runtime map computed.
- **PASS, exit 0:** `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_r8_export_worker_r7_diagnostics scripts.tests.test_p02_r8_r22_real_export_controller -v` — **50 run, 49 passed, one Windows symlink privilege skip**, 20.918 seconds.
- All **37 static ExportRuleError messages** have unique closed IDs; controller/worker rule sets match. Every rule passes actual read/persist regression with maximum scalar metrics. Oversized/malformed sidecars remain rejected.
- **PASS, exit 0:** `D:/Miniconda3/python.exe -B scripts/p02_r8_research_export_controller_r22.py --preflight-only` — Docker/database/export/runtime authorization false; policy open false.
- **PASS, exit 0:** `D:/Miniconda3/python.exe -B scripts/update_progress_artifacts.py --check` — 47 requirements.
- **ERROR, resolved:** initial read targeted nonexistent `handoff.md`; actual packet filename is `handoff-r22.md`. Initial shell profile also emitted a Conda initialization error; all verification commands used `login=false`.

Exact runtime map:

```json
{
  "docs/evidence/p02/legacy-audit/runs/f549842b1c58fadda07bde4b/profile.json": "7b07450c9c1f74572bbdcbc2231e4fa3dbf78c2b481c389ce8f8b93c39987c45",
  "docs/evidence/p02/r8-export/runtime-package/r8-acl-corrections/10-create-reader.sh": "30fa25cc9c395787ed19bfb32081223655ca71cba7f6ebb4e4d09bbee0f26048",
  "docs/evidence/p02/r8-export/runtime-package/r8-acl-corrections/create_reader.sql": "a1e6532519c4395870337d1b5a907f186a193790f6e34d8c9918c8d5906de840",
  "docs/evidence/p02/r8-export/runtime-package/r8-acl-corrections/pg_hba.conf": "de1317627d368963aedba58a05250131bed0e7325ac34abd11174b0ec3804fcd",
  "docs/evidence/p02/r8-export/runtime-package/r8-acl-corrections/r8_candidate_projection_select.sql": "1ef3aa26a7a0308fbe74ec29cf46f1f87df25a7bdad3869fb4d192512a668930",
  "docs/evidence/p02/r8-export/runtime-package/r8-acl-corrections/r8_schema_guard_select.sql": "18ff01b4dae3c090b858f27e07aa240949a19e5decbe8d7968f4e65ba419c59b",
  "runtime/backups/scrapping999-p02-20261104T100405Z-fb37d0e4.dump.toc.txt": "623c5653d8c37c23c3834636da3ea9b695e83f9ac2d587a2538a2a473a1605f9",
  "scripts/p02_legacy_audit.py": "2015e6ffd14b3dc1bbe8d120463b8a1ebaba9ea199b072c0baa1c49d7af8f532",
  "scripts/p02_r8_export_worker_r7.py": "8668a0f3b2067e97c0cdfed65ac13c7af10f673e1511b084e5b67ede1a579d86",
  "scripts/p02_r8_research_export_controller_r22.py": "f5cfecb0368f448ba05201e566201ed2410cf37eaea53c2599ac2d703bcb3ed0",
  "scripts/p02_r8_research_export_r5.py": "d6920dc30c9894d9875905c5b502b146ba2cd4a2a86e4b512fa3ba97f8dcfca3"
}
```

The fresh grant must bind that complete map, contract/input/resources, owner scope/policy, this saved review’s path/hash, new token, valid timestamps and Coordinator/reviewer provenance. Previous grants cannot be reused.

Approved command template:

```powershell
D:/Miniconda3/python.exe -B -m scripts.p02_r8_research_export_controller_r22 --run --grant '<fresh exact R22 grant>' --key-file '<existing fixed protected-key path verbatim>' --owner-policy-approved
```

Prospective receipts/diagnostics/consumption marker belong under `docs/evidence/p02/r8-export/runtime-package/r22-bounded-inspect-projection/run-state-r22`.

**NOT RUN:** Docker, network, database, key contents, dump body, real export. **UNVERIFIED:** actual export success and underlying R20 failure cause. No permanent edits, training or product acceptance performed.

Delivered directly to Coordinator. No migration reviewer currently exists for direct routing.
