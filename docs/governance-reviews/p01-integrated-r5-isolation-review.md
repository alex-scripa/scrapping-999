**APPROVE — isolation safety for exact R5 only. Runtime NOT RUN.**

Checked revision: `master`, HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`, dirty working tree.

Contract SHA256: `6216ba8fd69d199d1aea6098d604f6c7c663cfd7d61bac9680462f701577e4d1`.

Actually executed:

```powershell
& D:/Miniconda3/python.exe -B scripts/smoke_preflight.py --spec scripts/smoke/p01-integrated-fixture-contract-r5.json --offline
```

Exit **0**: `READY_FOR_SAFETY_REVIEW`, **212 files**, `errors=[]`, `unavailable=[]`, `runtime_executed=false`.

Independent read-only hash comparison exited **0**: all 212 paths exist and match. Relative to R4:

- Added two scenarios: `FixtureMixedResearchScenario`, `FixtureGeoModelScenario`.
- Changed five pins: discovery service/test, job service, ingestion test and queue scenario.
- Removed zero pins.
- All other contract sections are identical, including images, selected suites, endpoint, expected outputs, denied operations and deadlines.

The mixed scenario seeds five fixed synthetic rows. Geo seeds four listings/versions and three local POIs, then invokes two rebuilds. These operations remain inside the existing guarded ingestion database and 30-second test bound. Cancellation uses the existing owned loopback HTTP endpoint; it adds no external request.

Launcher isolation remains unchanged: network-none runner, loopback PostgreSQL namespace, tmpfs storage, bounded resources, pre-Flyway identity checks, scheduling suppression, independent cleanup interception and exact ownership-label teardown. Sanitization changes introduce no transport or resource expansion.

**No blocking isolation finding.** No runtime, Docker, backend, database or compilation was executed during this review; no files were edited. Functional correctness and current R5 runtime results remain **UNVERIFIED**. This verdict supplies no requirement acceptance.

Coordinator notified. No active `migration_reviewer` was available for direct delivery.
