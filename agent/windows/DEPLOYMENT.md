# Windows agent deployment (TV2 B01–B10)

The entry point is `agent/windows/cli.py`. A single PyInstaller onedir bundle
provides `service`, `helper`, `enroll`, `restore-dns` and `diagnostics` roles.
The existing service and directory identifier `OpenGuardKidsB05` is retained
for compatibility; the enrolled runtime now also implements B06–B10.

## Build

Run from the repository root on Windows with a normal CPython installation:

```powershell
.\scripts\build_windows_agent.ps1 -PythonExe python
```

The result is `runtime/dist/OpenGuardKids/OpenGuardKids.exe` plus `_internal`.
Distribute the **entire directory**. The build includes Qt Windows plugins,
pywin32, cryptography, timezones and contract schemas/catalog data.
`scripts/requirements-windows-build.txt` pins the packaging tool.

## Configuration and installation

Create a standard local Child account. Obtain the HTTPS origin, approved SPKI
pins and Ed25519 policy verification keys from the backend administrator.
The backend public signing key must correspond to its configured private key.
An example network JSON shape is:

```json
{
  "server": {
    "url": "https://your-server.example",
    "pins": ["sha256/BASE64_SHA256_OF_SERVER_SPKI"],
    "policy_keys": {"your-key-id": "BASE64_RAW_ED25519_PUBLIC_KEY"}
  },
  "dns": {
    "enabled": true,
    "upstream": "YOUR_NON_LOOPBACK_RESOLVER_IP",
    "adapter_guids": ["YOUR_ADAPTER_GUID"]
  }
}
```

Replace the placeholders. For a private CA, add `server.ca_bundle` containing
the path to its PEM CA file; the installer copies it into protected state.
Get adapter GUIDs with `Get-NetAdapter | Select-Object Name,InterfaceGuid`.
Choose an upstream reachable from that network. DNS listeners bind only to
127.0.0.1 and ::1, UDP/TCP port 53. Another port-53 service prevents activation.
When DNS is deliberately disabled, set `dns.enabled` to false.

In an elevated PowerShell terminal:

```powershell
.\scripts\install_agent.ps1 `
  -AgentDirectory .\runtime\dist\OpenGuardKids `
  -ChildAccount Child -NetworkConfig .\network.json
.\scripts\enroll_agent.ps1
```

Create a fresh enrollment code in the Parent application and enter it at the
protected prompt. Do not put codes or tokens on the command line. The installer
leaves the service stopped until enrollment; the enrollment script starts it.
Sign into Child to see the Tray. A service in Session 0 launches and supervises
the helper inside the actual active Child session; no user-writable autostart
script or scheduled logon task is needed.

Code resides under `%ProgramFiles%\OpenGuardKidsB05\bin`, readable/executable
by users and writable only by SYSTEM/Administrators. State resides under
`%ProgramData%\OpenGuardKidsB05`, accessible only by SYSTEM/Administrators.
Credentials are machine-bound DPAPI ciphertext. Enrollment requires the
service to be stopped. A fresh parent code for the same Child/SID reauthorizes
the existing device and preserves usage and pending queues. A different device
identity or a former deletion tombstone resets device-specific state.

## Runtime behavior

- The service measures fresh Child helper observations. Repeated samples do
  not consume usage or break continuity; stale/locked/idle/sleep samples do not
  earn usage. Whole-second event intervals do not overlap. App transitions with
  unknown ownership remain unattributed. SQLite checkpoints survive restart.
  The helper also reads the native WTSINFOEX session lock flag: this Windows 11
  lab can report the `Default` input desktop while WTS already reports a locked
  session. Only the validated session/state prefix is read; user/domain names
  from that API are not stored. See Microsoft's [session flag definitions](https://learn.microsoft.com/en-us/windows/win32/api/wtsapi32/ns-wtsapi32-wtsinfoex_level1_w).
- The verified signed policy drives app hash/name rules, daily/category quotas,
  schedules, grace, manual lock, grants and domain rules. Clock rollback/skew
  prevents granting exemptions or executing new commands and emits a gap event.
- Heartbeats run every 60 seconds. A separate policy reconciliation interval
  defaults to 15 seconds, bounded at 1–30 seconds. Network calls and reconnect
  backoff run outside the enforcement loop. WSS notifications wake durable
  command polling; normal polling continues when WSS is unavailable.
  Verified HTTP keep-alive connections reduce handshake overhead and are renewed
  within 60 seconds with CA/hostname/SPKI checks; implicit unverified reconnect
  and automatic mutation replay are disabled. Polling falls back every second,
  commands and authenticated helper samples wake enforcement immediately.
  A dedicated command thread owns its SQLite inbox and ACKs independently of
  ordinary uploads; the WSS thread wakes that command thread. Slow event uploads
  or policy/grant requests cannot hold urgent delivery behind their network I/O.
- Intent/effect/result persistence prevents command replay from extending a
  grant. LOCK_SESSION is acknowledged only after the supervised helper reports
  the session locked. Server approval grants and child requests persist offline.
- Tray display uses service usage/grace, rather than another local countdown.
  Missing/invisible Tray means degraded telemetry and stops process enforcement
  and measurement. Supervised restart has a bounded budget. The helper never
  receives device credentials and collects no window title, URL or screenshot.
  A helper superseded after service recovery exits when the trusted service
  rejects its old PID. Offline requests remain in SQLite until service acceptance;
  a lost acknowledgment retries the same request UUID.
- DNS activates only after a verified policy exists. Adapter work and Windows
  DNS cache flushing run outside enforcement. Applied-version reporting waits
  for DNS activation/cache flushing when enabled. Failed activation rolls back;
  startup recovers retained backups before creating new ones. DHCP is restored
  as DHCP, while static address order is preserved. DNS filtering cannot close
  existing web connections or override a browser's independent resolver/cache.
  Blocked-domain notices reach the active Child Tray through a bounded queue;
  query names are not uploaded as browsing history.
  SafeSearch replies contain the forced CNAME and its resolved terminal A/AAAA
  records: a CNAME alone can display in nslookup while Windows getaddrinfo and
  browsers fail. Target lookups use the upstream cache; target failures return
  SERVFAIL rather than an unfiltered search address. The configured search
  hostname is currently www.google.com; country-specific Google domains are
  not automatically covered.

Logs and `status.json` are in protected state. Child request retry state is in
`%LOCALAPPDATA%\OpenGuardKidsB05\requests.sqlite`. DELETE_ALL_DATA clears device
usage/events/requests/policy, the Child cache and logs, persists a deletion
tombstone, retries the command ACK, then stops and restores DNS. Minimal command
results remain for idempotence until administrative data purge/re-enrollment.
DPAPI credentials and pending-refresh markers are removed only after the server
acknowledges deletion. Operational configuration remains for administrative recovery.

## Stop, DNS recovery and uninstall

Use an elevated terminal:

```powershell
Stop-Service OpenGuardKidsB05
& "$env:ProgramFiles\OpenGuardKidsB05\bin\OpenGuardKids.exe" restore-dns
.\scripts\uninstall_agent.ps1
```

Normal stop restores DNS while the proxy still answers. Recovery also restores
retained `dns-backups/*.json` after an unclean stop. Uninstall refuses to remove
code while DNS recovery fails or backups remain. Data is kept by default; use
`-PurgeData` only when intentionally removing the device's local data. Do not
delete recovery JSON manually while an adapter still points at loopback.
The installer rejects an existing installation/state: review retained state
before a clean reinstall. A lost refresh response may require re-enrollment;
the agent avoids replaying a potentially consumed refresh token.

## Reproducible disposable VM acceptance

`scripts/setup_tv2_vm_lab.ps1` and `scripts/tv2_vm_acceptance.py` are lab tools,
not production installers. They assume the dedicated Windows VM, Child/ogklab
accounts and local `C:\lab` layout. Run setup elevated after copying the source
locally under `C:\lab\tv2-source`. The temporary acceptance task and local lab backend run protected local
code; the acceptance task removes itself after success. Lab credentials/TLS
private keys/database remain in protected `C:\lab\tv2-lab`, outside Git.

The harness preserves the old B05 install, exercises DHCP/static restore,
installs/enrolls the frozen agent, checks live DNS/SafeSearch/hash enforcement,
collects 30 latency/resource samples, confirms native session lock, restarts the
service and VM, tests local data deletion, uninstalls and verifies DNS, then
reinstalls the tested bundle using a fresh parent code for the same device.
The host watcher launches only the fixed benign renamed-app fixture as Child
when cross-session process creation is denied. It requires Child sign-in/unlock at
the corresponding steps. Inspect `C:\lab\tv2-progress.json` and
`C:\lab\tv2-acceptance.json`; an assertion or missing observation is a failure.
Consult repository evidence for actual results and explicitly unrun cases.

For the longer, separate performance/network/usage campaign, run setup with
`-ExtendedOnly` and start `scripts/watch_tv2_extended_acceptance.ps1` on the host.
This collects 30 samples per baseline/resource/DNS mode, disconnects only the
dedicated VM NIC for ten minutes, stops only the lab backend for ten minutes,
and measures one hour of active usage. The backend is loopback, so NIC loss
and API outage are distinct phases. The watcher sends a visible Child-session
Shift press/release every 30 seconds to maintain the defined active-input
condition and restores the VM NIC in `finally`. Do not run other test workloads
or switch/log out Child during this measurement. Results are written to
`C:\lab\tv2-extended-acceptance.json`; these scripts alone do not prove a pass.
