OpenGuard Kids - TV2 Windows x64 lab release

Extract the complete ZIP. Keep OpenGuardKids.exe and its _internal directory
together. This unsigned student-project build targets Windows 10/11 x64.

Before installation:
1. Create a standard Child account and sign into it once.
2. Copy network.example.json to network.json. Replace every placeholder using
   the backend administrator's HTTPS origin, SPKI pin, Ed25519 public key,
   reachable upstream DNS IP and Windows adapter GUID. Never copy lab private
   keys, database, passwords or device credentials to another computer.
3. If using a private CA, add server.ca_bundle with the path to its PEM CA.

In an elevated PowerShell opened in the extracted directory:
  .\scripts\install_agent.ps1 -AgentDirectory .\OpenGuardKids -ChildAccount Child -NetworkConfig .\network.json -AutoDetectDns -DisableBrowserDoh
  .\scripts\enroll_agent.ps1

(Or omit -AutoDetectDns / -DisableBrowserDoh if network.json already sets dns
explicitly or you prefer manual browser DoH control. Using -DisableBrowserDoh
sets DnsOverHttpsMode=off for Chrome and Edge with a backup restored on
uninstall; restart open browsers so the policy takes effect.)

Enter a fresh Parent-issued code at the protected prompt. Sign into Child and
verify the visible Tray. See DEPLOYMENT.md for behavior and recovery details.
The examples in DEPLOYMENT.md use repository paths; this ZIP instead places
the frozen bundle directly in .\OpenGuardKids.

To remove the service and restore DNS, use an elevated PowerShell:
  .\scripts\uninstall_agent.ps1
Data is retained by default. Use -PurgeData only when intentionally deleting
the agent's local state. Do not delete DNS backup files before recovery.

DNS filtering has known limits: independent DNS, DoH, DoT, VPN/proxy and direct
IP access can bypass it. This release does not implement a WFP firewall or
HTTPS interception. It can briefly allow an app to start before polling closes
it. It does not collect window titles, URLs, screenshots or typed content.

The manifest records SHA-256 and byte size of every shipped file. The ZIP's
SHA-256 is in its adjacent .sha256 file. See the repository's final TV2 evidence
for measured outcomes, VM constraints and explicitly unrun hardware cases.
