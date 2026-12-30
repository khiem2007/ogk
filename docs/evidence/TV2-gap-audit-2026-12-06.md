> Đây là snapshot lịch sử ngày 06/12 trước tích hợp. Xem [bàn giao TV2 hiện tại](TV2-handoff-2026-12-07.md) để biết mã đã tích hợp, bằng chứng và ca chưa đạt.

# TV2 implementation and acceptance audit — 2026-12-06

> Update 2026-12-07: B06–B10 integration code and packaging scripts now exist.
> The original audit below describes the earlier state. Current implementation
> and deployment instructions are in [DEPLOYMENT.md](../../agent/windows/DEPLOYMENT.md).
> Windows regression now passed 236 agent/backend tests. A packaged build also
> passed 30 command samples (maximum 4.416 seconds) and native session lock
> (3.341 seconds); see [raw measurements](TV2-latency-2026-12-07.json).
> Full VM acceptance is still
> being executed; the old "remaining" implementation column is historical.

Compared `docs/management/PHAN_CONG.md` B01–B10 with the current source and Windows VM observations. A unit-test pass is not a service or deployment acceptance pass.

| Task | Present | Remaining |
| --- | --- | --- |
| B01 | Two lab accounts; session/SID and foreground/idle checks; live pipe DACL allow/deny; DNS backup; observed WTS ACTIVE while locked | Session 0 disconnect and lock/unlock notification evidence; real DNS restore |
| B02 | Pure models, clocks, tests | No identified implementation gap in this audit |
| B03 | Policy engine, grace controller, simulator, warning and precedence tests | Connect to the Windows enforcement loop; measure lock latency |
| B04 | SQLite checkpoint, midnight split, rollback/server-time guards | Real helper samples, clock event upload, one-hour accuracy/sleep measurements and policy-transition boundaries |
| B05 | LocalSystem service, authenticated local IPC, visible Child helper, WTS/power signals, bounded restart and app enforcement; VM tests in [B05 evidence](B05-windows-service-2026-12-06.md) | B05 local service path implemented; remote signed policy integration remains B06/B07; broader physical sleep/accuracy campaign remains Windows acceptance |
| B06 | Pinned HTTPS client; signed policy cache; event outbox; synchronous cycle | Enroll/refresh integration, DPAPI token storage and ACL installer, actual scheduler/backoff, API/VM integration |
| B07 | Durable command inbox/results and request outbox | Pinned WebSocket notification, polling scheduler, session-confirmed Windows command executor, persistent manual-lock/grant application |
| B08 | Tray UI/client and state tests | Production helper/service IPC wiring and fail-stop/degraded supervision |
| B09 | Transaction boundary; new Windows driver; IPv6 loopback DNS listener | Elevated DHCP/static apply/restore/rollback, SafeSearch nslookup/browser evidence and service lifecycle integration |
| B10 | Lab VM, dependencies and explicit lab runners | Frozen executables, installer/uninstaller, SCM/logon-helper configuration, file ACLs, install/enroll/restart/uninstall acceptance |

## Implemented and verified in this pass

- `WindowsProcessExecutor` uses a retained Windows process handle, rechecks the token SID, session, creation time and executable identity, excludes critical/Windows processes, then waits for termination confirmation.
- `scripts/windows_process_lab.py --execute-lab` ran as Child: wrong SID, wrong session and wrong creation time rejected; renamed Python demo terminated through SHA-256 rule matching. This checks a disposable app in the VM only.
- `WindowsDNSDriver` reads adapter DNS state by GUID, builds family-specific DHCP/static changes, flushes DNS, and checks the owned proxy's health plus DNS answers on both transports/families before activation. Read-only VM test reported IPv4 DHCP `10.0.2.3` and IPv6 DHCP `fd17:625c:f037:2::3`.
- Fixed the DNS integration mismatch where the adapter transaction configured `::1` but the proxy accepted only IPv4 listeners. The proxy now supports IPv6 loopback UDP/TCP; wildcard/non-loopback listeners remain rejected.
- Full Windows guest regression: **129 passed in 61.63 s**, with `PYTHONDONTWRITEBYTECODE=1`, `QT_QPA_PLATFORM=offscreen`, and `python -m pytest -q agent/tests -p no:cacheprovider` from the repo root.
- Elevated DNS live execution did not start: Windows returned `This operation requires an interactive window station` for `Start-Process -Verb RunAs` from guestcontrol. No adapter change was made by that attempt. The lab runner is available for an elevated interactive guest terminal and retains original recovery JSON.

## Environment incident

VirtualBox paused Windows 11 with `VERR_DISK_FULL` when D: reached approximately 0.4 MB free. Moved the powered-off `Children` lab VM with `VBoxManage movevm` to `C:\VM-Lab`, preserving its data and registration; this recovered approximately 11.2 GB on D: and the Windows 11 guest resumed. Windows guest writes subsequently consumed part of that space. The unsupported one-vCPU Windows 11 constraint described in [B01 evidence](B01-windows11-vm-2026-12-06.md) still applies.

No claim of completion for B05–B10 is made. The unimplemented integrations above require further coding; an elevated DNS test alone would not complete those tasks.
