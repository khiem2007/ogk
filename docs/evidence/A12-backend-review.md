# A12 — Backend integration and security review

**Owner:** TV1  
**Status:** Backend review and automated checks complete; cross-owner and lab acceptance remain open.  
**Scope:** Server authentication/ownership, enrollment, event replay, requests/grants, command expiry/ACK, WebSocket authentication, deployment proxy trust/logging, and agent HTTPS transport boundaries.

## Findings addressed

1. Agent WebSocket authentication previously accepted a device token in the URL query string. It now requires `Authorization: Bearer ...` and rejects `access_token` query parameters. The API contract is updated, and a regression test checks both an authenticated notification and query-token rejection.
2. Nginx access logs now record `$uri` rather than the request line, excluding query strings, and omit referrer/user-agent fields. Uvicorn access logging is disabled. This prevents URL credentials and browsing metadata from being written to access logs.
3. Nginx now overwrites `X-Forwarded-For` with `$remote_addr`, preventing a direct client from spoofing the first forwarded address used by server login rate limiting.
4. Event interval/observation times and command expiry/ACK timestamps with a non-UTC offset are normalized to UTC before storage and serialization. Regression tests cover `+07:00` event times, expiry, and execution ACK.
5. Added a command-poll test proving an expired queued command is marked expired and is not delivered. Idempotent command creation also asserts a replay preserves the original expiry.

## Verification

| Check | Result |
|---|---|
| `python -m pytest server/tests/test_commands.py -q` | **6 passed** |
| `python -m pytest server/tests agent/tests -q` | **135 passed**, 4 existing AnyIO/Starlette deprecation warnings |
| `python -m compileall -q contracts agent server tests` | PASS |
| `python scripts/check_structure.py` | PASS |
| `git diff --check` | PASS |
| Static deployment assertions: query-free URI logging, forwarded-IP overwrite, TLS 1.2/1.3 only, no authorization/referrer logging, Uvicorn access log disabled | **5 PASS** |
| From `dashboard`: `npx playwright test --reporter=list` | **17 failed** before feature assertions; all timed out waiting for `input[type="password"]`. Failure snapshots show the Demo parent dashboard already authenticated. `DemoOgkClient` initializes with `DEMO_PARENT_USER`, while the specs expect an unauthenticated login page. This is a TV3-owned E2E fixture/spec mismatch; no TV3 files were changed. |

Docker is unavailable in this environment, and no Windows VM/lab endpoint was available. Therefore Compose build/startup, live Nginx/TLS, agent-to-server pinned HTTPS integration, Windows service/DNS behavior, and network packet measurements were not verified.

## T01/T02/T08–T11 backend evidence

The full Python suite covers the backend sides of these cases:

| Case | Backend evidence |
|---|---|
| T01 ownership | `test_auth.py::test_login_me_logout_and_children_owner`, `test_commands.py::test_allowlist_payload_expiry_and_owner`, `test_policy.py` ownership cases |
| T02 enrollment | `test_enrollment.py::test_enrollment_is_one_time_and_secrets_are_hashed`, `test_enrollment.py::test_code_expiry_ownership_and_csrf`, and simultaneous-consumption coverage |
| T08 replay/dedup | `test_sync.py::test_event_batch_lost_ack_retry_is_idempotent`, `test_event_batch_duplicate_in_same_request_is_acknowledged_once`, `test_event_batch_normalizes_non_utc_timestamps` |
| T09 request/grant | `test_requests.py::test_request_approve_creates_one_grant_and_reject`, `test_request_replay_and_reject_no_grant` |
| T10 expiry/ACK | `test_commands.py::test_expired_command_is_not_delivered`, `test_create_poll_ack_replay`, and wrong-device/conflicting-result coverage |
| T11 exemption replay | Server command idempotency preserves the original command ID/expiry on repeated creation. Agent-side persistence/recovery behavior remains TV2-owned and is not claimed by this backend evidence. |

These are API/backend checks, not a passing UI E2E run or full acceptance on two family accounts in a clean lab.

## Demo explanation: TCP, HTTPS, and ACK

- **TCP** establishes an ordered, reliable byte stream between the client and server. Reliability does not prove that the server processed an application message.
- **HTTPS** runs HTTP inside TLS over TCP. TLS authenticates the server certificate/hostname and encrypts the request and response; the agent transport additionally checks the configured SPKI pin. Agent credentials belong in the `Authorization` header, never in the URL.
- **ACK** is an application-level confirmation. For an event batch, the server returns accepted IDs only after its database transaction commits; retrying the same event ID is deduplicated. For a command, `delivered` means it reached the agent, not that it succeeded. The agent reports `executed`, `failed`, or `expired`, and the server persists that result and audit entry. A lost ACK can be retried without creating a second command/result.

The TLS pinning transport is currently tested independently; the repository still has no business sync call sites integrating it.
