**APPROVE — one bounded research-only R17 real-export attempt, subject to a fresh exact Coordinator one-use grant and the existing fixed key path.** No training, serving, upload, or product acceptance is approved.

Reviewed dirty HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`. R17 controller SHA-256: `c4737f2041241ab41f004153f89d27e50fbcf9b86d5765f10d5f977e5ff1eda6`. R17 files are untracked; approval binds the verified file hashes, not HEAD alone.

- **PASS:** all 18 source-input pins and four snapshot pins match. R16 and earlier pinned artifacts remain unchanged.
- **PASS:** `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_r8_r17_real_export_controller -v` — exit **0**, 38 tests run: 37 passed, one Windows symlink privilege skip.
- **PASS:** R17 `--preflight-only` — exit **0**, `docker_called=false`, `database_access=false`, `runtime_authorized=false`.
- **PASS:** `D:/Miniconda3/python.exe -B scripts/update_progress_artifacts.py --check` — exit **0**, `Governance consistency PASS: 47 requirements`.
- **PASS:** in-memory compilation of controller and test source — exit **0**. Reviewer did not rerun `py_compile`, which writes bytecode.

**R16 EV-001 closed for this snapshot.** The final effective template requires exactly two split components before indexing the value; additional or missing separators emit `EnvMalformed`, which the production parser rejects. The fixture now uses matching split semantics. Optional Healthcheck is conditional; nil projects to JSON null and fails the required `["NONE"]` contract safely.

Independent primary-source inspection confirms Docker registers `split` as `strings.Split` and `json` as its JSON encoder helper. [Docker CLI template source](https://raw.githubusercontent.com/docker/cli/master/templates/templates.go) supports the split/encoding interpretation; [Go template documentation](https://pkg.go.dev/text/template) supports conditional evaluation, nil arguments and builtins; [Go JSON documentation](https://pkg.go.dev/encoding/json) establishes nil-to-null encoding. Static inference from these sources is sufficient for this bounded admission.

**NOT RUN / UNVERIFIED:** canonical Docker/Go template execution and actual runtime success. These remain disclosed limitations, not independent blockers; any template error or output overflow still fails closed.

The R16→R17 delta retains the 8,192-byte capture cap, exact image/input/artifact pins, resource caps, read-only mounts/root filesystems, restricted capabilities, shared loopback-only namespace, TCP readiness, effective tmpfs checks, reader/canary gates, protected ACLs, bounded output and deadlines. Exact-ID cleanup, namespace verification, worker-before-PostgreSQL removal, ownership receipts, ambiguity retention and separate cleanup failures remain intact.

No new EV-001 finding identified. R16’s historical BLOCK remains preserved. No Docker, database, key contents, backup body, real rows, export or permanent edits were used. Only explicitly authorized primary documentation was fetched. No `migration_reviewer` is currently present; verdict delivered to Coordinator.
