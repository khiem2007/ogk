# B05 Windows service verification — 2026-12-06

## Implementation

- `service.py`: SCM-hosted LocalSystem service in Session 0; stop handling and bounded SCM recovery.
- `runtime.py`: selects an active standard Child by token SID, starts the helper with that user's WTS token, supervises it with backoff, checkpoints measured usage and applies administrator-owned app rules.
- `helper.py` / `session_events.py`: visible existing Tray UI; executable basename and idle/session observations; WTS lock/unlock and suspend/resume signals. No window-title, URL, screenshot or input-content collection.
- `pipe.py` / `broker.py`: local Named Pipe DACL, OS-derived client identity, expected helper PID binding, registered-service authentication, 4096-byte bound, replay/freshness checks and I/O deadlines. A client closing before connection completion resets the instance. Replies are acknowledged before disconnect.
- `process_executor.py`: retained process handle, identity/creation-time recheck, name or SHA-256 selection, critical/Windows process exclusions and termination confirmation.
- Installer protects code/runtime and configuration ACLs; rejects pre-existing installation directories instead of trusting their ownership/ACLs. It does not configure DNS or enroll a device.

## Results established on the VM

The final machine-readable [acceptance report](B05-acceptance-2026-12-06.json) is copied from the VM with the Child SID redacted. It records `passed=true`, service/helper identities and the live enforcement/recovery assertions.

The environment is the Windows 11 Enterprise Evaluation VM described in [B01 evidence](B01-windows11-vm-2026-12-06.md). Its one-vCPU configuration remains an unsupported Windows 11 lab configuration.

| Check | Observed result |
| --- | --- |
| SCM service | `OpenGuardKidsB05` RUNNING; token `S-1-5-18`; SessionId 0. |
| Child helper | Child token SID (redacted), interactive SessionId 2; visible Tray; accepted telemetry changed service from degraded to online. |
| Renamed app | Disposable copy of Windows `ping.exe` renamed `ogk-renamed-demo.exe`, allowed to send loopback traffic only, was terminated in Child by a rule with a different executable name and the matching SHA-256. |
| Parent protection | The identical demo in Parent SessionId 1 continued running. |
| Windows executable protection | Original `%SystemRoot%\System32\ping.exe` in Child continued running despite the hash match. |
| Process exit races | Eight short-lived Child processes were created/exited while enforcement ran; the service PID stayed unchanged. |
| Helper recovery | Forced helper exit caused degraded state; a different helper PID was launched and telemetry returned online. Unit coverage verifies the five-attempt/five-minute restart ceiling. |
| Untrusted Child process | A separate process under the correct Child SID reached the pipe DACL but received `IPC_REJECTED` rather than being accepted as the supervised helper. |
| Parent IPC | Parent outside the DACL received Windows `CreateFile: Access is denied`. |
| Early disconnect | Five Child pipe clients connected and closed without sending a message; the service continued running and subsequently accepted valid helper traffic. |
| File ACL | Child write-open attempts on `config.json` and installed `service.py` were denied. |
| Privacy/bounds/replay | Unit tests reject forbidden fields, invalid flags/numbers, executable paths in telemetry, stale samples/envelopes, duplicate UUIDs and oversized messages. |
| Regression | **144 agent tests passed** on Windows CPython 3.13.17, using `QT_QPA_PLATFORM=offscreen` and `-p no:cacheprovider`. |

The acceptance script restores the original configuration and restarts the service after each run. Demo processes/files are removed. Lab-only privileged scheduled tasks are removed after a successful final run.

## Scope

B05 uses local administrator-owned app rules and a visible per-session helper. Signed remote policy/scheduler/token integration, remote commands, full request queue wiring, DNS deployment and frozen release packaging remain B06–B10. This evidence does not claim those tasks are complete. Physical suspend/resume and one-hour counter accuracy still need the broader Windows acceptance campaign; the short-sleep state transition is covered by unit tests.
