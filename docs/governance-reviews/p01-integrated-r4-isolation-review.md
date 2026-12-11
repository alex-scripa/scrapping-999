**APPROVE — isolation safety only for exact R4. Runtime NOT RUN.**

Revision: `master`, HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`, dirty working tree.

Actually executed:

```powershell
& D:/Miniconda3/python.exe -B scripts/smoke_preflight.py --spec scripts/smoke/p01-integrated-fixture-contract-r4.json --offline
```

Exit **0**: `READY_FOR_SAFETY_REVIEW`, `errors=[]`, `unavailable=[]`, `runtime_executed=false`, **210 files**.

Independent hash/path comparison confirms:

- Contract SHA: `8e621e6457610dd77a71b825d051e094030860d1ef7a33440b3d58bb82388501`.
- All 210 pins exist and match. R3 had 208; zero pins removed.
- Four changed existing pins: GraphQL adapter/test, ingestion smoke, fixture support. Two added pins: source-contract test and analytical scenario.
- Other contract sections remain identical, including selected suites, images, endpoint, deadlines and denied operations.

The new HTTP POST uses owned `127.0.0.1:<local.server.port>`, `limit=1`, redirect refusal and a five-second request timeout. The existing test retains its 30-second bound and four-second job polling deadline.

The analytical scenario adds four fixed synthetic rows and repeats duplicate/feature rebuilds inside the existing guarded ingestion database. No additional lifecycle, external route, mount or network permission is introduced.

Scheduling suppression, pre-Flyway database identity checks, independent cleanup interception, network-none runner, shared loopback PostgreSQL namespace, tmpfs storage and exact ownership-label teardown remain unchanged.

Exact Coordinator grant:

```json
{
  "spec_sha256": "8e621e6457610dd77a71b825d051e094030860d1ef7a33440b3d58bb82388501",
  "runtime_authorized": true,
  "independent_reviewer": "/root/p01_r4_safety",
  "verdict": "APPROVE"
}
```

No blocking isolation finding. No Docker/runtime executed or files edited. This verdict supplies no behavioral PASS or requirement acceptance. Coordinator notified; no active `migration_reviewer` exists for direct delivery.
