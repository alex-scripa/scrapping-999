# CatBoost R4 runtime follow-up

State: `OFFLINE_RUNTIME_PREFLIGHT_COMPLETE; OS_LAUNCHER_AND_PROBES_NOT_RUN; REAL_TRAIN_BLOCKED`.
This is supplemental evidence to `handoff-r4-corrections.md`; it does not replace the R4 review or change acceptance.

## Updated offline evidence

- `.tmp-p02-catboost-venv/Scripts/python.exe -B -m unittest ml.p02.tests.test_catboost_experiment -v` — 27 tests passed in 1.434 seconds. This includes the bounded runtime file-count regression and synthetic CatBoost smoke.
- The actual runtime snapshot completed for the Miniconda runtime: root and base root `D:\Miniconda3`, 43,150 regular files, 1,517,278,621 bytes, SHA-256 `11ca0f19bf0952166c9d591d9a39a0e892fcb833d95b399996220cd899946cc5`.
- The 20,000-file snapshot limit was below this measured runtime, so it was raised to 50,000. The 2 GiB aggregate byte cap remains above the measured 1,517,278,621 bytes. Snapshot hashing completed successfully.
- A read-only local capability check found Windows build 26200, Python `ctypes.windll`, and these exported APIs: `CreateProcessW`, `InitializeProcThreadAttributeList`, `UpdateProcThreadAttribute`, `AssignProcessToJobObject`, `SetInformationJobObject`, `CreateAppContainerProfile`, `DeriveAppContainerSidFromAppContainerName`, `CreateRestrictedToken`, `GetTokenInformation`, `SetSecurityInfo`, and `AccessCheck`.
- `cl`, `clang++`, `g++`, `dotnet`, `csc`, and `WindowsSandbox.exe` were not found by `Get-Command`. `pywin32` is absent. This does not prevent a standard-library `ctypes` implementation; it only rules out those installed convenience paths.

## Concrete runtime limitation

The current R4 package still has no native launcher, ACL setup, or OS-isolation evidence. The available local checks were metadata/API-export inspection, unit tests, and runtime hashing only. They did not create an AppContainer or Job Object, change ACLs, start a child process, open a listener, attempt network access, or exercise timeout/memory denial.

This is an execution gate, not a demonstrated Windows API or toolchain incompatibility. The exact [R3 supervisor plan](supervisor-review-plan.md) requires an independent review of the exact launcher and explicit Coordinator authorization before any AppContainer, Job Object, ACL-denial, network, timeout, or memory probe. No such approval is asserted here. `--train` remains fail-closed.

## One feasible isolation design for a separately reviewed implementation

Implement the launcher in the existing pinned Python environment with `ctypes` and documented Win32 APIs; no compiler or third-party package is needed. Create the AppContainer and Job handles first. Create the child suspended using `CreateProcessW` with `STARTUPINFOEX` attributes for zero AppContainer capabilities, atomic Job assignment, and an explicit stdout/stderr handle allowlist. Configure the Job for one active process, two-CPU affinity, hard memory ceilings, kill-on-close, and no breakaway. Before `ResumeThread`, query the process token, AppContainer SID, Job membership, affinity, and limits; terminate the suspended Job on any mismatch.

Give the exact AppContainer SID read/execute access only to the staged runtime and synthetic fixture. Leave synthetic deny files without that SID grant and give the child no write-capable stage directory. Capture bounded child output through the explicit pipe handles; the parent validates the closed JSON schema and exclusively writes the single report file. The child receives no report-directory handle. The zero-capability AppContainer is the network-denial boundary. Run the existing read/write, loopback/outbound, second-process, watchdog, memory, cleanup, and synthetic CatBoost checks only after a fresh reviewer approves the exact code, hashes, and command and the Coordinator authorizes that exact probe.

This design is not implemented or validated by this handoff. GR-001.5 also remains blocking because the trusted grant path still lacks a separate broker identity, native-handle effective-access proof, and broker-owned reservation markers.

## Boundary

No Docker, database, real export, key, receipt, final holdout, real training, or OS probe was accessed. No acceptance status was changed. Historical R3/R4 snapshots and verdicts remain preserved. This packet is evidence for Coordinator direction; it is not a PASS request.
