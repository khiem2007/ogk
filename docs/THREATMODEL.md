# Threat model OpenGuard Kids

Mô hình đe dọa bao phủ Backend/API, Windows Agent/IPC/DNS và Dashboard/Tray. TV1 đối chiếu xác thực, ownership và dữ liệu; TV2 đối chiếu quyền Windows, credential và thực thi; TV3 đối chiếu tính minh bạch và các luồng giao diện.

Checklist dưới đây lưu phạm vi review ngày 03/12/2026. Kết quả Windows bổ sung ngày 06–08/12 nằm trong [bằng chứng kiểm thử](evidence/README.md); các ca chưa đạt hoặc cần chạy lại xem ở [tiến độ](PROGRESS.md). Docker/Nginx thực tế vẫn chưa được nghiệm thu.

Tài sản cần bảo vệ: danh tính gia đình/trẻ, device secret, policy, usage metadata, audit log, lệnh khẩn, DNS gốc và ranh giới quyền giữa parent/child/admin/LocalSystem.

| ID | STRIDE | Mối đe dọa | Tác nhân | Kiểm soát dự kiến | Bằng chứng cần có |
|---|---|---|---|---|---|
| TM01 | Spoofing | Client giả agent gửi event/poll command cho device khác | Người ngoài | Opaque access token 15 phút + refresh 30 ngày gắn device, rotation/replay revoke, pin certificate, ownership | API integration hai device; refresh replay và device revoke test |
| TM02 | Spoofing/EoP | Trẻ giả Tray/helper hoặc khai SID trong payload | Trẻ là attacker | Named Pipe DACL, xác minh token/SID/session phía server, bounds | VM client SID sai bị deny |
| TM03 | Tampering | Policy cache bị sửa để nới luật | Trẻ/local process | Version + Ed25519 signature, ACL ProgramData, atomic apply, giữ bản hợp lệ trước | Test policy sửa byte bị reject |
| TM04 | Tampering/Replay | Replay command/grant/event làm cộng giờ hoặc đếm đôi | Trẻ/mạng lỗi | UUID/idempotency, expiry, intent/result bền vững, ACK sau commit | Retry/crash/lost ACK test |
| TM05 | Repudiation | Parent/admin phủ nhận đã đổi luật | User hợp lệ | Audit actor/time/IP/before/after, redaction, append semantics | Query audit + child-view |
| TM06 | Information disclosure | IDOR xem dữ liệu trẻ của gia đình khác | Parent khác | Ownership ở query, role parent/child-view/admin, pagination | Hai gia đình test chéo |
| TM07 | Information disclosure | Thu thập quá mức biến sản phẩm thành stalkerware | Người vận hành/người lớn lạm dụng | Không chế độ ẩn; tray bắt buộc; schema tối thiểu; không title/URL/keylog/screenshot; quyền trẻ xem | Privacy schema review |
| TM08 | Denial of service | Kill Tray/agent hoặc làm đầy outbox | Trẻ là attacker/lỗi máy | SCM recovery, bounded queue/payload, backoff, degraded rõ ràng | M5 kill/recovery test |
| TM09 | EoP | Child Standard User sửa config/DNS/service | Trẻ là attacker | ProgramData ACL SYSTEM/Admin; service ACL; adapter preflight/rollback | VM ACL + uninstall test |
| TM10 | Spoofing/Tampering | MITM thay policy/lệnh hoặc lấy token | Mạng LAN/VPS | TLS 1.2+, certificate pinning, token rotation, không disable verify | Lab CA/pin mismatch test |
| TM11 | Bypass | DoH/DoT/VPN/IP trực tiếp/Safe Mode/USB/account khác | Trẻ là attacker | SafeSearch + endpoint list/browser policy khi phù hợp; phát hiện/nêu giới hạn; standard user/BIOS ngoài scope rõ ràng | M3 ít nhất 7 ca thực tế |
| TM12 | Safety | Rule chặn nhầm trường học/111/cứu hộ | Sai cấu hình/dataset | Protected allowlist ưu tiên cao, dataset giáo dục, 0 false positive trên 20 miền | DNS acceptance set |

## Checklist ASVS rút gọn

- [x] Mọi API ghi có CSRF; cookie HttpOnly/Secure/SameSite=Lax, session 12 giờ và logout server-side.
- [x] Password Argon2id/scrypt, ≥10 ký tự; 5 lần sai khóa 15 phút; rate limit theo `(email, IP)`.
- [x] Mọi query theo `owner_id`/scope; không dựa vào việc ẩn nút UI (đã có integration test IDOR backend A03–A09 + live `child-view` E2E C09).
- [x] Enrollment/access/refresh secret không lưu plaintext; enrollment verifier dùng HMAC pepper từ environment, device token lưu hash.
- [ ] Secret không log/hardcode; credential agent local dùng DPAPI/ACL (server/Nginx đã xác minh; DPAPI/ACL agent Windows chờ B06/B10 VM).
- [x] Payload/event/IPC có schema, allowlist, giới hạn kích thước (4096 byte IPC, batch ≤100 event) và timestamp/replay guard (đã xác minh ở server tests, `spike_ipc_pipe.py` và `test_tray_state.py`).
- [x] Enrollment replay/refresh replay/access expiry/device revoke có negative test.
- [x] Policy integrity và TLS pinning có negative test.
- [x] Không chế độ ẩn; nếu không thể hiện tray icon thì agent tự dừng an toàn (`ensure_tray_available` / `test_tray_state.py`; còn cần kiểm chứng live trên Windows VM B05/B08).
- [ ] Privacy/retention/delete-all được kiểm thử trên server và agent cache (server retention/delete-all + Live API E2E đã pass; xóa cache Windows service thật chờ B10 VM).

## A11 — TLS and certificate pinning

The agent transport accepts only HTTPS, uses the platform CA store (or an explicitly configured CA bundle), verifies the requested hostname, requires TLS 1.2+, and then checks a configured leaf-certificate SPKI SHA-256 pin. Active and backup pins support planned rotation; a mismatch fails closed with no HTTP fallback. Tests use a local CA to verify valid chain/hostname, pin acceptance, backup-pin acceptance, pin mismatch, and hostname mismatch.

Deployment must keep the Nginx private key and server signing key outside source control and use read-only certificate mounts. The Compose listener exposes only TLS; the API container port remains internal. Windows DPAPI/ACL protection for agent credentials remains a separate B06/Windows-delivery item.

## A12 — Backend integration review

- Agent command notifications now authenticate with a bearer header; access tokens in WebSocket query strings are rejected. Nginx access logs omit query strings and request metadata that could contain sensitive browsing context; Uvicorn access logging is disabled.
- Nginx overwrites `X-Forwarded-For` with the connecting peer address because login rate limiting consumes the forwarded address. This is safe for the current Compose topology where Nginx is the public entry point.
- Backend tests cover ownership/CSRF, enrollment replay/expiry, event deduplication, request/grant idempotency, command expiry and ACK replay. See [A12 backend review evidence](evidence/A12-backend-review.md) for exact commands, results, and remaining validation gaps.
- At the A12 review, static configuration checks passed while live Compose/Nginx/TLS and Windows integration were still pending. HTTPS pinning has since been connected to Agent sync; see the [Windows handoff](evidence/TV2-handoff-2026-12-07.md) for the later lab scope and [current progress](PROGRESS.md) for unresolved recovery issues. Live Compose/Nginx acceptance remains open.
