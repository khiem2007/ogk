# Truy vết yêu cầu chính thức OpenGuard Kids

Nguồn yêu cầu chính thức: [DoAn_UD_QL_SD_PC_TreEm.pdf](DoAn_UD_QL_SD_PC_TreEm.pdf), 12 trang, xuất ngày 05/11/2026. Khi tài liệu kế hoạch cũ mâu thuẫn với PDF, yêu cầu bắt buộc trong PDF được ưu tiên; lịch 5 tuần 26/10–29/11/2026 vẫn là kế hoạch nội bộ đã được người dùng chốt để hoàn thành sớm hơn thời lượng môn học 6 tuần.

Ma trận liên kết yêu cầu với phần việc của Backend, Windows Agent và Dashboard/Tray. Cột trạng thái tổng hợp bằng chứng đã có, không thay cho nghiệm thu toàn hệ thống. Kết quả của từng bản xem tại [evidence](evidence/README.md) và [tiến độ](management/PROGRESS.md).

## Nguyên tắc bắt buộc và điều cấm

| Mã | Yêu cầu chính thức | Nơi hiện thực/kiểm chứng | Chủ trì | Trạng thái |
|---|---|---|---|---|
| NT1 | Tray luôn hiện khi agent chạy; thông báo khởi động; trang giải thích cho trẻ cấp 1 | `agent/tray`, C05, E2E | TV3 + TV2 | Có test offscreen/E2E và quan sát Tray/helper trong lab 07/12; tiếp tục đối chiếu fail-stop và phục hồi trên bản cuối |
| NT2 | Chỉ tên app, tên miền cấp hai, thời lượng, timestamp; không URL/title/keylog/screenshot | `PRIVACY.md`, contracts, A01/A06/B05/C05 | TV1 + TV2 + TV3 | Đã chốt & kiểm thử ở server ingest/redaction, `agent/tray/ipc_client.py` (đệ quy) & `RequestDialog` |
| NT3 | Xin thêm giờ và báo chặn nhầm, có phản hồi | A07/B07/C05–C06 | Cả nhóm | Backend, Tray queue và Dashboard có test; request queue đã nối Service. Ca phục hồi dài khi mất mạng/API còn mở theo M5 |
| NT4 | Mọi block phải hiện lý do và người đặt luật | Decision/reason code, Tray, C05 | TV2 + TV3 | Đã triển khai `explain_reason_code()`, `BlockingDialog` & `show_block_notice()` kèm `rule_owner` (18 Tray tests pass) |
| NT5 | Trẻ xem cùng báo cáo và audit thay đổi luật | A09/C07 + child-view | TV1 + TV3 | Đã triển khai & xác minh bằng Live FastAPI E2E `child-view` + Demo E2E T12 |
| NT6 | Miễn chặn vĩnh viễn cổng trường, 111, cứu hộ; khóa không chặn chức năng khẩn cấp OS | policy protected allowlist, B03/A10/C08 | Cả nhóm | Đã triển khai & test ở `contracts/data/domain_catalog.json`, `agent/dns/rules.py` & `WebFilterPage` (E2E T11b); chờ test VM OS lock |
| Cấm | Không đọc nội dung; không ẩn/rootkit/chống gỡ kiểu mã độc; không gửi bên thứ ba; không thử trên trẻ/máy người khác khi chưa đồng ý | `PRIVACY.md`, `THREATMODEL.md`, review release | Cả nhóm | Đã kiểm chứng ở thiết kế, schema, Tray fail-stop & security review A12 |

## Chức năng và bảo mật

| ID | Yêu cầu/tiêu chí chính | Task/test chịu trách nhiệm | Chênh lệch cần xử lý |
|---|---|---|---|
| F1.1 | Quota ngày thường/cuối tuần; quota 3 phút khóa đúng hạn | B03–B04, C04, test clock/VM | Core evaluator & Dashboard C04 đã pass unit/E2E; `policy.schema.json` hiện chỉ dùng `total_daily_seconds` (UI serialize sạch khi gửi API); còn chờ test VM |
| F1.2 | Lịch 7×48, độ phân giải 30 phút; khóa trong 5 giây | B03, C04, manual VM | Đã tách `OUTSIDE_SCHEDULE` khỏi 60 giây grace trong `GraceController` (áp dụng ngay, fallback timer 2 giây ≤ 5 giây) và pass unit/coordinator tests + Dashboard 7×48 (336 ô, Live API E2E); còn chờ đo stopwatch thực tế trên VM |
| F1.3 | Không tính locked hoặc idle >5 phút; sai số ±30 giây/giờ | B04, M4 | Counter có unit test; hai lượt đo dài 08/12 dừng khi mất NIC, chưa đạt phép đo đủ một giờ |
| F1.4 | Cảnh báo 10/5/1 phút và grace 60 giây | B03/C05 | Grace controller và Tray đã tích hợp, có unit/offscreen tests; nghiệm thu cảnh báo/grace native còn mở |
| F1.5 | Lùi đồng hồ 3 giờ không tăng quota, có event | B04/B06, M6 | Lab 07/12 đã lùi UTC 3 giờ, usage không tăng và có CLOCK_SUSPECT; cần đối chiếu lại trên bản cuối, lỗi clock/telemetry 08/12 chưa chốt |
| F2.1 | Nhận diện app bằng process name + SHA-256; block có giải thích | B05/C05 | Schema, selector và giao diện có test; Windows executor đã nối Service, lab xác minh app demo đổi tên vẫn bị chặn và Parent/System được giữ nguyên |
| F2.2 | DNS proxy 127.0.0.1:53, domain + subdomain; ≥95%/50 miền, 0 false positive/20 miền giáo dục | A10/B09, T13–T15, M1 | [Lab cổng 53](evidence/F2-loopback-2026-12-28.json) đạt 50/50 miền chặn, 0/20 chặn nhầm với upstream giả lập trên cả 4 tổ hợp UDP/TCP và IPv4/IPv6. adapter thật và restore DHCP/static đã thử trong VM; còn packet capture M1 |
| F2.3 | 6 nhóm và bảng phân loại ≥200 mục, mặc định trẻ 6–11 tuổi | A10/C08 | Đã hoàn tất 220 mục dùng chung (`contracts/data/domain_catalog.json`, gồm 5 endpoint DoH chuẩn theo phụ lục), pass Python + Vitest + E2E T11a |
| F2.4 | SafeSearch bằng DNS, kiểm bằng nslookup + browser | A10/B09/C08 | Lab 07/12 đã kiểm Windows stub và Edge Filtering on có khóa cho www.google.com; không mở rộng kết luận sang các miền Google quốc gia |
| F2.5 | DoH/DoT/VPN/DNS thủ công là bypass cần thử và nêu giới hạn | M3, A10/B09 | Đã bổ sung 5 endpoint DoH chuẩn vào catalog mặc định chặn và trả `NXDOMAIN` cho Firefox canary `use-application-dns.net` trong `agent/dns/rules.py`; M3 có 9 probe thực tế, gồm DNS thủ công/DoH/DoT/IP và proxy HTTP cục bộ, còn thiếu xác nhận VPN/proxy ở phiên Child và quyền đổi DNS card mạng |
| F3.1 | Event privacy schema và allowlist type | A01/A06/B06 | Đã hỗ trợ đủ 9 loại sự kiện chuẩn F3.1 (`app_start`, `app_stop`, `domain_query`, `blocked_app`, `blocked_domain`, `quota_warning`, `locked`, `unlock_request`, `override_granted`) và bản ghi hoạt động chuẩn hóa 7 trường (`ts`, `device_id`, `child_id`, `type`, `subject`, `duration_sec`, `policy_id`) tách biệt metadata dedup; kiểm tra nghiêm ngặt NT2 (từ chối URL/đường dẫn/tiêu đề/trường thừa) trong `contracts/schemas/event.schema.json`, `server/app/api/sync.py` và `GET /api/v1/reports/activity` |
| F3.2 | Báo cáo ngày/tuần, top 10 app/domain, block, request; trẻ xem cùng dữ liệu | A09/C07 | Đã ghi nhận cả truy vấn tên miền được phép (`domain_query` qua `DNSProxy.on_allow`) lẫn bị chặn vào `top_10_domains` (tách `allowed_count` và `blocked_count`, không đếm truy vấn được phép thành lượt chặn, giữ hậu tố kép như `hcm.edu.vn`), nhất quán giữa báo cáo ngày/tuần và `parent`/`child-view`, kèm xuất báo cáo CSV an toàn công thức |
| F3.3 | Retention 90 ngày, auto-delete, xóa toàn bộ server + agent cache | A09/B06/C07 | Đã có tác vụ nền tự động dọn dữ liệu 90 ngày (`RetentionScheduler` gắn vào `lifespan` FastAPI) và `delete-all` server + lệnh `DELETE_ALL_DATA` (lượt lifecycle 07/12 ghi DELETE ACK 0,768s, bảng local trống, credential xóa). Cần gắn kết quả với đúng binary khi chốt bản cuối |
| F4.1 | Enrollment 8 ký tự/10 phút; heartbeat 60 giây; policy trong 60 giây; lệnh khẩn dưới 5 giây qua WebSocket | A04/A06/A08/B06/B07 | Backend/E2E và Agent HTTPS/WSS đã tích hợp; lab 07/12 có 30 mẫu policy/command đạt ngưỡng với cấu hình polling đã ghi. Chưa suy thành nghiệm thu riêng đường WebSocket hay độ ổn định dài hạn |
| F4.2 | Policy version + HMAC/chữ ký, agent từ chối bản sửa | A05/B06 | Đã triển khai Ed25519 signing/verification ở A05, B06 & Live API E2E v1→v2 |
| F4.3 | Audit ai/lúc nào/IP/before/after; trẻ được xem | A08/A09/C07 | Đã thêm cột `AuditLog.ip_address` (migration `20261229_006`), ghi IP nguồn trên các thao tác ghi và ghi diff trường chính sách trước/sau (đã lọc bí mật); trả `ip_address`/`actor_label`/`before`/`after` qua `GET /api/v1/audit` cho cả `parent` và `child-view` |
| F5.1 | Argon2id/scrypt, mật khẩu ≥10, khóa 15 phút sau 5 lỗi, rate limit IP | A03 | Đã triển khai Argon2id, mật khẩu ≥10, khóa 15 phút sau 5 lần sai theo cặp `(email, IP)` và bộ giới hạn độc lập theo riêng IP xuyên nhiều tài khoản (`429 LOGIN_IP_RATE_LIMITED` + phục hồi sau hết hạn); pass backend tests + Vitest + E2E T01 |
| F5.2 | Cookie HttpOnly/Secure/SameSite=Lax, 12 giờ, server logout, CSRF | A03 | Đã triển khai & xác minh backend tests + Live FastAPI E2E (`X-CSRF-Token`) |
| F5.3 | TLS 1.2+, certificate pinning; access token 15 phút + refresh/revoke | A04/A11/B06 | Pinning đã nối Agent sync, có test HTTPS/WSS và lab; Docker/Nginx thực tế còn mở, lỗi refresh/phục hồi 08/12 cần xử lý |
| F5.4 | AES-GCM cho trường nhạy cảm; khóa env/DPAPI; hash device secret | A02/A04/B06 | Đã triển khai mã hóa AES-256-GCM at-rest phía server cho `Child.display_name`, `Device.windows_sid` (+ blind index `windows_sid_hash`, migration `20261229_007`), `Request.reason`, `AuditLog.ip_address` với khóa từ `OGK_FIELD_ENCRYPTION_KEY` hoặc DPAPI (`OGK_FIELD_ENCRYPTION_KEY_FILE`), không hardcode khóa; pass test ciphertext/sai khóa/tamper/migration/backup-restore và bản ghi DPAPI/ACL Windows 07/12 |
| F5.5 | Role parent/child-view/admin và ownership chống IDOR | A03/A09/C07 | Đã triển khai & xác minh backend ownership tests + Live FastAPI E2E `child-view` |
| F5.6 | Child là Standard User; ProgramData chỉ SYSTEM/Admin được ghi | B01/B10 | VM hai tài khoản đã có bằng chứng SID/ACL và probe từ chối sửa cấu hình; đối chiếu lại trên bộ cài cuối |
| F5.7 | STRIDE ≥8 gồm child attacker và stalkerware; không chế độ ẩn, không có icon thì agent tự dừng | `THREATMODEL.md`, B05/C05/A12 | Có 12 mục STRIDE, review A12, cơ chế fail-stop ở cả Tray (`exit 78`) và Service (`handle_helper_exit(78)` dừng giám sát & khôi phục DNS khi không thể tạo/mất biểu tượng) pass unit test và bằng chứng Service/Tray trong VM; cần xác nhận ca fail-stop trên Windows VM thực tế theo checklist |

## Phụ lục kỹ thuật mạng bắt buộc

| Mục | Bằng chứng cần có | Chủ trì |
|---|---|---|
| M1 | Sơ đồ browser → stub resolver → DNS proxy → rule → response; Wireshark/tcpdump | TV1 + TV2 |
| M2 | So sánh hosts/DNS proxy/HTTP(S)/WFP theo 5 tiêu chí | TV1, TV2 review |
| M3 | Ít nhất 7 bypass, kết quả thử thực tế và đối phó/rủi ro chấp nhận | TV2, cả nhóm review |
| M4 | CPU/RAM, DNS p50/p95 có/không agent, policy latency; mỗi phép đo ≥30 mẫu | TV2 + TV1 |
| M5 | Mất mạng, server down, agent bị kill: expected/actual/recovery time | TV2 |
| M6 | Monotonic, đối chiếu server mỗi heartbeat, ngưỡng cảnh báo clock skew | TV2 + TV1 |

Báo cáo đang soạn tại [BaoCaoKyThuatMang.md](BaoCaoKyThuatMang.md), gồm phần đóng góp Backend/DNS, Windows Agent và hình minh họa luồng giao diện. TV3 phối hợp đối chiếu trạng thái Dashboard/Tray và tổng hợp trình bày; cả nhóm review trước khi xuất `docs/BaoCaoKyThuatMang.pdf`.

## Sản phẩm phải nộp

| Đầu ra | Điều kiện |
|---|---|
| `/agent`, `/server`, `/dashboard` | Chạy trên máy sạch; README cài trong 15 phút; dashboard dùng được trên mobile |
| `/tests` | Tối thiểu 15 unit test + 5 kịch bản integration, kèm ảnh kết quả |
| `docs/BaoCao.docx` | 20–30 trang, phân công và % đóng góp |
| `docs/BaoCaoKyThuatMang.pdf` | Đủ M1–M6 |
| `docs/PRIVACY.md` | Bảng dữ liệu/mục đích/retention/người xem + bản cho trẻ |
| `docs/THREATMODEL.md` | STRIDE + ASVS, tối thiểu 8 mối đe dọa |
| `docs/AI_USAGE.md` | Công cụ, phần việc, cách kiểm chứng |
| `demo/video.mp4` | 5–7 phút, phụ đề hoặc thuyết minh tiếng Việt |

## Bộ dữ liệu an toàn

Tối thiểu theo phụ lục PDF: 20 giáo dục, 10 giải trí phù hợp tuổi, 8 mạng xã hội, 7 trò chơi, 5 endpoint DoH, 10 miền mô phỏng cần chặn. Đây là bộ nghiệm thu con; bảng phân loại sản phẩm vẫn phải đạt tối thiểu 200 mục. Không dùng hoặc truy cập nội dung người lớn thật.
