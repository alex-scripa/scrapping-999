**BLOCK** for snapshot `d5ce7b379043572075582694be288a4ee9f92472e3babd4a5370e5ca963d7a10`.

HEAD: `623f3d494d864e529a3f032c93646ecfe3ef37e5`, dirty working tree. Snapshot hash and all **8/8 file pins match**.

- **EV-001 — FAIL: malformed image-inspection command.** [Runner line 144](/D:/project/scrapping-999/scripts/p02_r8_tooling_probe.py:144) contains unescaped quotes around the Go-template delimiter. Offline capture confirmed two arguments: `"{{…join .RepoDigests "` and `"}}|{{json …}}"`. The actual helper forwards them unchanged. The mocked test ignores the format arguments and therefore misses this failure.

- **EV-002 — FAIL: recovery cannot resolve normal abbreviated IDs.** [Recovery line 190](/D:/project/scrapping-999/scripts/p02_r8_tooling_probe.py:190) uses `docker ps --quiet` without `--no-trunc`, then requires 64 hexadecimal characters. An offline response containing a 12-character ID returned `AMBIGUOUS_MATCHES` without inspection. Moreover, automatic recovery’s result is discarded, leaving no cleanup outcome in the failure report.

- **EV-003 — UNVERIFIED: inherited startup configuration conflicts with the no-mount boundary.** Image inspection checks neither `Config.Volumes` nor `Config.Healthcheck`. An image-declared volume could create an anonymous mount before the post-create guard rejects it; `_cleanup` uses `rm --force` without volume removal. Recovery also refuses containers with such mounts. Entrypoint override alone does not establish absence of inherited healthcheck execution. Exact candidate metadata must resolve these assumptions before authorization; no cached-image volume/healthcheck facts were verified here.

- **EV-004 — FAIL by source inspection: generated shell command contains a standalone `; fi`.** [Command construction line 222](/D:/project/scrapping-999/scripts/p02_r8_tooling_probe.py:222) appends `; fi` after `SHELL_FALLBACK`’s trailing newline. This produces an invalid shell command regardless of which Python branch would execute. Independent shell parsing remains **ERROR**, not PASS: the local Git Bash syntax-only attempt exited `3221225794` during MSYS initialization (`0xC0000022`), before parsing.

Current checks:

| Command/check | Actual result |
|---|---|
| `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_r8_tooling_probe -v` | Exit **0**, 4 tests |
| `D:/Miniconda3/python.exe -B scripts/p02_r8_tooling_probe.py --preflight-only` | Exit **0**, `READY_FOR_ISOLATION_REVIEW_ONLY` |
| Offline argv/recovery probes | Exit **0**, reproduced EV-001/002 |
| Actual Python/stdlib/Psycopg probes inside candidates | **NOT RUN** |

The helper’s timeout/output-cap API matches the caller, but mocked lifecycle success does not verify command syntax, actual container metadata, or runtime inventory. No Docker, container, database, pull, build, data access, or repository edits were performed.

Corrections require a newly pinned snapshot and fresh review before any exact grant. Delivered to Coordinator; no `migration_reviewer` agent was present for direct delivery.
