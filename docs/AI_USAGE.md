# Khai báo và Nhật ký sử dụng công cụ AI

Tài liệu này là **bản khai báo và nhật ký sử dụng công cụ AI chung của cả nhóm OpenGuard Kids (OGK)** xuyên suốt quá trình phân tích đề bài, thiết kế kiến trúc, phát triển mã nguồn, kiểm thử tự động và thực nghiệm trên 2 máy Windows (02/11/2026 – 29/12/2026).

## Nguyên tắc phân công giữa Thành viên và Công cụ AI

Trong toàn bộ dự án, nhóm thống nhất nguyên tắc làm việc minh bạch và kiểm soát chất lượng chặt chẽ:

- **Vai trò của thành viên (TV1, TV2, TV3):** đọc đề bài, lên ý tưởng sản phẩm và kiến trúc tổng thể, chốt hợp đồng dữ liệu (`contracts/`), tự giải thích luồng nghiệp vụ/mạng/bảo mật, **trực tiếp thiết kế và viết phần logic cốt lõi** của từng phân hệ, tự vận hành thực nghiệm 2 máy thật (M1–M6), và **review toàn bộ diff + chạy kiểm thử xác nhận** trước khi commit/merge.
- **Vai trò của công cụ AI (GitHub Copilot, Gemini, OpenAI Codex, Google Antigravity):** chỉ đảm nhận **các phần việc phụ trợ nhỏ và cụ thể được thành viên giao** (viết các hàm tiện ích/helper phụ, sinh thêm bộ unit/regression/E2E test, chuẩn hóa kiểu dữ liệu/schema validation, gợi ý xử lý edge-case khi debug log thật, rà soát chính tả và định dạng tài liệu).
- **Quy trình review bắt buộc:** mọi đoạn mã hoặc tài liệu có AI hỗ trợ đều được thành viên phụ trách đọc hiểu từng dòng, đối chiếu với yêu cầu (SRS/F1–F5/NT1–NT6), tự chỉnh sửa nếu chưa khớp kiến trúc và kiểm chứng bằng pytest/Vitest/Playwright hoặc chạy thực tế trên Windows trước khi ghi nhận.

---

## Nhật ký sử dụng AI tổng hợp (theo dòng thời gian)

| Ngày | Thành viên | Công cụ AI | Phần thành viên chủ trì (ý tưởng, giải thích, logic chính) | Phần nhỏ giao AI hỗ trợ | Review & kết quả kiểm chứng |
|---|---|---|---|---|---|
| 2026-11-02 | TV2 | OpenAI Codex | Lên ý tưởng nhận diện phiên trẻ trên Windows bằng SID/SessionId; tự thử nghiệm spike trên VM và chốt quy tắc tách quyền Admin/Child | Viết các hàm bọc tra cứu WTS/SID phụ trợ và bổ sung khung unit test kiểm tra quyền truy cập | TV2 đọc diff, đối chiếu spike Windows; `pytest` 15 pass, compile/import/structure pass (VM acceptance tiếp tục ở B05) |
| 2026-11-05 | TV2 | OpenAI Codex | Đọc PDF đề bài chính thức, xác định các yêu cầu bắt buộc (F1–F5, NT1–NT6, M1–M6) và thống nhất phân chia trách nhiệm 3 thành viên | Chuẩn hóa bảng ma trận truy vết và định dạng Markdown cho `docs/management/PHAN_CONG.md` | TV2 đối chiếu đủ 12 trang PDF đề bài, rà lại toàn bộ mốc bàn giao và liên kết Markdown |
| 2026-11-02 – 11-28 | TV1 | GitHub Copilot + Gemini | Tự thiết kế kiến trúc hệ thống, SRS, ERD, API v1, JSON Schema và trực tiếp viết toàn bộ logic cốt lõi Backend `A01–A09` (DB, Auth/CSRF, Enrollment, Policy Ed25519, Ingest/ACK, Request/Grant, Command/WebSocket, Report/Audit) | Hỏi giải thích thuật ngữ, cơ chế SQLite WAL/transaction/cursor pagination và gợi ý các trường hợp biên cần tự viết test kiểm tra (không giao AI viết thay module chính) | TV1 tự đối chiếu từng endpoint với contract & threat model; `pytest server/tests` đạt 31+ ca ở nhánh A08 và tăng dần qua các mốc |
| 2026-11-26 | TV3 | Google Antigravity | Lên ý tưởng UX/UI cho 8 màn hình Dashboard, luồng tương tác minh bạch với trẻ (NT1–NT5), cấu trúc state của Tray PySide6 và kế hoạch kiểm thử giao diện (`C01–C10`) | Hỗ trợ dựng các component form/bảng phụ trợ trong React, danh mục mẫu `domainCatalog` 200+ mục, khung kiểm thử đơn vị Tray/JS và 17 ca Playwright E2E ban đầu | TV3 review từng màn hình và test; `npm test` 9 pass, `pytest` tray 14 pass, `tsc --noEmit` sạch, `vite build` 282 kB, `check_structure.py` pass |
| 2026-11-29 – 12-02 | TV1 | GitHub Copilot + Gemini | Thiết kế và viết logic lõi lọc DNS (`A10`: chuẩn hóa IDNA, suffix matching, Protected Allowlist, SafeSearch), lớp TLS/SPKI pinning (`A11`) và quy trình rà soát bảo mật/tích hợp (`A12`) | Giải thích chi tiết ranh giới label DNS, cách kiểm chứng staging backup/restore SQLite và hỗ trợ phân loại danh sách giới hạn bàn giao trong `A12-backend-review.md` | TV1 tự review code/test: `pytest server/tests agent/tests` **135 passed**, `compileall`, `check_structure.py`, 5 kiểm tra tĩnh deployment PASS; ghi rõ phần chưa chạy Docker/VM lab |
| 2026-12-03 | TV3 | Google Antigravity | Tự thiết kế luồng tích hợp thực giữa `HttpOgkClient` & FastAPI thật (`A03–A09`: cookie/CSRF, Ed25519, `week_start` Thứ 2, `/audit`, `/delete-all`, `child-view`) và kiến trúc luồng IPC nền cho Tray | Hỗ trợ hoàn thiện adapter chuyển đổi payload API, phần lưu hàng đợi SQLite offline, cấu trúc `QThread` poll IPC, mở rộng Playwright E2E (22 Demo + `08-live-api.spec.ts`) và dựng khung `docs/BaoCao.docx` | TV3 review toàn bộ luồng thực tế: `pytest` **168 passed** (18 tray), `npm test` **14 passed**, `tsc`/`vite build` PASS, Playwright Demo **22/22** & Live API **1/1 (8 chặng)** PASS |
| 2026-12-06 – 12-12 | TV2 | OpenAI Codex | Thiết kế và triển khai lõi Service/Helper/Tray theo phiên trẻ (`B05–B10`), cơ chế khớp ứng dụng theo tên + SHA-256, quản lý lệnh từ server và quy trình sao lưu/khôi phục DNS trên Windows | Hỗ trợ viết các đoạn mã bọc Named Pipe, backoff khi mất kết nối, script đóng gói PyInstaller và hỗ trợ phân tích log khi helper đổi tiến trình | TV2 chạy nghiệm thu thật trên Windows 11 ([TV2-handoff-2026-12-07.md](evidence/TV2-handoff-2026-12-07.md), [TV2-clock-and-profile-findings-2026-12-08.md](evidence/TV2-clock-and-profile-findings-2026-12-08.md)); ghi nhận trung thực các ca chưa hoàn tất |
| 2026-12-13 – 12-17 | TV2 | OpenAI Codex | Đối chiếu toàn bộ Agent với kết quả thử trên Windows 11, tự xác định các lỗi chuyển phiên DNS, nhận diện ứng dụng và giữ kết nối WebSocket; chủ trì rà soát tài liệu Markdown toàn dự án | Hỗ trợ viết các bản vá nhỏ ở `agent/windows/`, `agent/net/notify.py`, sinh bộ test hồi quy, rà soát liên kết tài liệu và lập dàn ý đối chiếu | TV2 review diff, đối chiếu [E2E-fixes-2026-12-15.md](evidence/E2E-fixes-2026-12-15.md) & [E2E-review-2026-12-17.md](evidence/E2E-review-2026-12-17.md); bộ kiểm thử Python toàn dự án đạt **311 passed** |
| 2026-12-21 – 12-25 | TV1 | GitHub Copilot + Gemini | Giải thích kiến trúc hệ thống, quan hệ giữa các module TV1 và tự vẽ/đối chiếu sơ đồ kiến trúc tổng thể (`docs/design/ARCHITECTURE.md`) | Gợi ý cách diễn đạt docstring/comment ngắn gọn cho các hàm/lớp của TV1 và kiểm tra tính nhất quán giữa mô tả và mã nguồn | TV1 đọc và chỉnh sửa toàn bộ docstring/sơ đồ theo mã nguồn thực tế, đảm bảo không thay đổi logic vận hành |
| 2026-12-22 – 12-24 | TV3 | Google Antigravity | Tự rà soát tiến độ và khoanh vùng 13 lỗi liên thông Backend–Agent–Dashboard–Tray; thiết kế cơ chế dò DNS tự động `-PreferPrimary` và bật/khôi phục chính sách DoH Chrome/Edge an toàn trong installer | Hỗ trợ viết các bản vá nhỏ theo từng file chỉ định, hoàn thiện helper PowerShell (`detect_dns.ps1`, `install_agent.ps1`, `uninstall_agent.ps1`), bổ sung unit test hồi quy và đồng bộ tài liệu bàn giao | TV3 review từng bản vá và chạy lại trên snapshot sạch (`84daf29`): `pytest` **320 passed**, `npm test` **22 passed**, Playwright Demo **24/24**, Live API **1/1**, chạy live 10 nhóm tính năng **10/10 PASS** |
| 2026-12-27 | TV3 | Google Antigravity | Lên dàn ý 8 chương báo cáo chính, viết nội dung phân tích kiến trúc/nghiệp vụ, thiết kế kịch bản thực nghiệm M1–M6 và quy cách thu thập chỉ số quan trắc | Hỗ trợ viết script tự động dựng/xuất tài liệu (`build_baocao_docx.py`, `export_m1_m6_pdf.py`) và công cụ đo `scripts/ogk_lab_observer.py` (4 subcommand) | TV3 duyệt trực quan từng trang `BaoCao.docx` (29 trang) & `BaoCaoKyThuatMang.pdf` (10 trang), test 4 subcommand PASS, `check_structure.py` 0 link hỏng; giữ trống ô đo lab chờ chạy thật |
| 2026-12-28 | TV2 | OpenAI Codex | Thiết kế kịch bản kiểm tra phục hồi adapter DNS, cổng 53, ghi nhận sự kiện chặn và hạn mức cuối tuần; chốt tiêu chí đối chiếu trước khi đo lab 2 máy thật | Hỗ trợ viết test bổ sung cho DNS/quota cuối tuần, cập nhật cấu hình Playwright và lập bản đối chiếu `docs/BaoCaoKyThuatMang.md` | TV2 review kết quả `pytest`, Vitest, build, Firefox Demo và loopback (`F2-loopback-2026-12-28.json`); chuyển sang bước nghiệm thu 2 máy thật ngày 29/12 |
| 2026-12-29 (sáng–chiều) | TV1 + TV3 | GitHub Copilot + Google Antigravity | **TV1** thiết kế và triển khai hoàn chỉnh F3.3 (dọn dữ liệu sau 90 ngày), F4.3 (lưu IP & diff before/after trong audit), F5.5 (mã hóa AES-GCM các trường nhạy cảm kèm migration `006`/`007`). **TV3** phân tích lỗi bật/tắt chặn web (ví dụ `facebook.com`) vẫn mở được qua kết nối cũ và chốt hướng chặn kết nối đang hoạt động + tách rõ `explicit_allow`/`hard_block` | Hỗ trợ viết các hàm helper mã hóa/blind-index, bổ sung logic đồng bộ DNS/firewall ngắn hạn và sinh các ca unit test hồi quy tương ứng (`test_field_encryption.py`, `test_connection_blocker.py`, `regressions.test.ts`) | TV1 và TV3 review chéo PR/commit (`ca1bdc3`, `fb86463`, `0eba56c`), xác minh migration `alembic upgrade head`, bộ test server/agent/dashboard đều PASS |
| 2026-12-29 (chiều–tối) | TV2 | Google Antigravity | Trực tiếp vận hành lab 2 máy thật (Máy 1 Server/Parent – Máy 2 Child Windows) thu thập bằng chứng M1–M6 (`docs/evidence/M1`–`M6`); tự phát hiện 3 lỗi thực tế khi kiểm thử: (1) Tray không hiện cảnh báo 5p/1p do lịch/DND, (2) thời gian còn lại bị lệch giữa Tray – Child Dashboard – Parent Dashboard, (3) Tray bị mất sau khi build bản mới (`0xC0000005` do gọi Qt tray trước `QApplication`); chốt giải pháp kiến trúc và nghiệm thu lại trên cả 2 máy | Hỗ trợ cài đặt các phần phụ theo chỉ định: `_ToastBanner` Qt không chặn focus, `warning_remaining_seconds` trong Coordinator, dịch vụ tính hạn mức đồng bộ `server/app/services/quota.py`, auto-polling 5 giây trên Dashboard, sửa thứ tự khởi tạo `QApplication` trong `helper.py`, dọn tài liệu `scripts/README.md` và viết unit test | TV2 review toàn bộ diff (`e188124`, `2c50884`): `pytest` agent **247 passed**, server+agent trọng tâm **88 passed**, Dashboard Vitest **27/27 passed**, `tsc --noEmit` & `vite build` PASS; build & chạy thực tế `OpenGuardKids.exe helper` sống ổn định, xác nhận đồng bộ 10 phút trên 2 máy thật |

---

## Thành viên 1 — Backend, contracts, DNS và tích hợp hệ thống

**Phụ trách:** TV1 (`HuyAnhTr`) · **Giai đoạn:** 02/11 – 29/12/2026 · **Công cụ sử dụng:** GitHub Copilot + Gemini

Tôi phụ trách các hạng mục TV1 từ đặc tả và contract đến backend, DNS proxy, triển khai bảo mật và rà soát tích hợp (`A01–A12`), cùng các tính năng bảo mật hoàn thiện cuối kỳ (F3.3, F4.3, F5.5) và tài liệu kiến trúc. Tôi trực tiếp đọc yêu cầu, quyết định thiết kế, viết và chỉnh sửa phần logic chính, sau đó tự đối chiếu kết quả bằng kiểm thử. Tôi dùng AI chủ yếu để trao đổi giải thích cơ chế kỹ thuật, rà soát thuật ngữ, kiểm tra các trường hợp biên cần tự thử nghiệm và gợi ý chuẩn hóa docstring/test nhỏ. **Tôi không giao AI tự thiết kế hoặc thay mình viết toàn bộ phân hệ.**

**Ước tính thời gian:** Các khoảng ngày được suy ra từ lịch sử commit và phạm vi task; số giờ là ước lượng hồi cứu cho thời gian làm việc tập trung, không phải timesheet.

### A01 — SRS, ERD và API contract
- **Thời gian ước tính:** 02–11/11/2026 · khoảng 16–20 giờ.
- **Thành viên chủ trì:** Phân tích đề bài, viết SRS, tiêu chí nghiệm thu/truy vết, ERD, API v1, quy tắc policy và JSON Schema + fixtures hợp lệ/không hợp lệ.
- **AI hỗ trợ (hỏi đáp & rà soát nhỏ):** Giải thích ranh giới trách nhiệm giữa SRS/API/ERD/JSON Schema, kiểm tra tính đo kiểm được của acceptance criteria.
- **Review & đối chiếu:** So sánh từng mục với PDF đề bài và review chéo contract với TV2, TV3.

### A02 — Database foundation và migrations
- **Thời gian ước tính:** 20–23/11/2026 · khoảng 12–16 giờ.
- **Thành viên chủ trì:** Thiết kế và viết nền FastAPI/SQLAlchemy/Alembic, cấu hình session, model và migration ban đầu.
- **AI hỗ trợ:** Giải thích cơ chế SQLite WAL, foreign key pragma, `busy_timeout` và gợi ý các tình huống test concurrency cần bổ sung.
- **Review & đối chiếu:** Tự kiểm tra nâng cấp từ database trống, test khóa ngoại và truy cập đồng thời.

### A03 — Đăng nhập, phiên và phân quyền
- **Thời gian ước tính:** 23–26/11/2026 · khoảng 12–16 giờ.
- **Thành viên chủ trì:** Thiết kế và cài đặt luồng login/logout/me, quản lý phiên cookie, phân quyền `parent`/`child-view`/`admin`, kiểm tra CSRF và khóa sau 5 lần sai.
- **AI hỗ trợ:** Gợi ý danh sách tình huống dễ phát sinh lỗi IDOR hoặc sử dụng lại cookie cũ sau logout để đưa vào test tích hợp.
- **Review & đối chiếu:** Đối chiếu auth API với threat model, migration phiên và integration tests.

### A04 — Enrollment và device token
- **Thời gian ước tính:** 24–26/11/2026 · khoảng 10–14 giờ.
- **Thành viên chủ trì:** Thiết kế và viết mã ghép 8 ký tự (10 phút, dùng một lần), phát hành access/refresh token, xoay vòng và thu hồi thiết bị.
- **AI hỗ trợ:** Gợi ý kiểm tra race condition khi hai yêu cầu dùng cùng mã ghép và các ca biên hết hạn/thu hồi.
- **Review & đối chiếu:** Chạy kiểm thử enrollment, xác minh secret chỉ lưu dạng hash và không lọt ra log.

### A05 — Policy snapshot và kiểm tra integrity
- **Thời gian ước tính:** 26–27/11/2026 · khoảng 10–14 giờ.
- **Thành viên chủ trì:** Xây dựng cơ chế publish/retrieve policy theo version, kiểm tra JSON Schema, khóa lạc quan (`If-Match`/`expected_version`) và ký toàn vẹn Ed25519.
- **AI hỗ trợ:** Giải thích chuẩn hóa JSON canonical trước khi ký và gợi ý ca test sửa 1 byte phát hiện giả mạo.
- **Review & đối chiếu:** Kiểm chứng bằng test xung đột phiên bản (`409`) và tampering; đảm bảo bản hợp lệ trước đó luôn được giữ nguyên.

### A06 — Heartbeat, event ingestion và ACK
- **Thời gian ước tính:** 26–27/11/2026 · khoảng 8–12 giờ.
- **Thành viên chủ trì:** Thiết kế và viết endpoint heartbeat, tiếp nhận batch event, chống trùng theo `(device_id, event_id)` và chỉ trả ACK sau khi commit DB.
- **AI hỗ trợ:** Làm rõ phân biệt deduplication, retry và idempotency khi mất ACK; gợi ý ca test giới hạn batch.
- **Review & đối chiếu:** Kiểm tra bằng integration tests cho mất ACK, gửi trùng và payload sai định dạng.

### A07 — Request, approve/reject và grant
- **Thời gian ước tính:** 27–28/11/2026 · khoảng 6–8 giờ.
- **Thành viên chủ trì:** Xây dựng máy trạng thái duyệt yêu cầu (`pending` → `approved`/`rejected`), cấp grant theo scope/hạn dùng trong cùng giao dịch.
- **AI hỗ trợ:** Gợi ý ca test duyệt đồng thời và kiểm tra ranh giới ngày địa phương theo timezone của trẻ.
- **Review & đối chiếu:** Chạy integration tests chống duyệt lặp (`409`) và giới hạn trần gia hạn ngày.

### A08 — Command queue, ACK, audit và WebSocket
- **Thời gian ước tính:** 27–28/11/2026 · khoảng 10–14 giờ.
- **Thành viên chủ trì:** Thiết kế và cài đặt hàng đợi lệnh khẩn, chu trình `queued`/`delivered`/`executed`, ghi audit và kênh thông báo WebSocket kết hợp polling fallback.
- **AI hỗ trợ:** Gợi ý kiểm tra tính idempotent khi ACK lặp hoặc lệnh hết hạn trước khi thực thi.
- **Review & đối chiếu:** `python -m pytest server/tests -q` đạt 31 passed trên nhánh A08; đối chiếu contract và test lifecycle/ownership.

### A09 — Report, audit, retention và delete-all
- **Thời gian ước tính:** 27–28/11/2026 · khoảng 10–14 giờ.
- **Thành viên chủ trì:** Viết logic tổng hợp báo cáo ngày/tuần theo timezone trẻ, hợp nhất khoảng chồng lấn không cộng đôi, phân trang audit dạng cursor, retention 90 ngày và luồng `delete-all`.
- **AI hỗ trợ:** Gợi ý kiểm tra cắt ranh giới nửa đêm theo múi giờ và lọc thông tin nhạy cảm trước khi xuất audit.
- **Review & đối chiếu:** Chạy integration tests báo cáo, ownership, redaction và quyền `child-view`.

### A10 — DNS filtering proxy
- **Thời gian ước tính:** 27–29/11/2026 · khoảng 14 giờ.
- **Thành viên chủ trì:** Thiết kế bộ phân loại domain dùng chung, bộ đánh giá luật ưu tiên (Protected Allowlist → Explicit Allow → Hard Block → Category Rules) và proxy UDP/TCP kèm SafeSearch.
- **AI hỗ trợ:** Rà soát các ca biên chuẩn hóa IDNA, dấu chấm cuối và so khớp ranh giới label tên miền.
- **Review & đối chiếu:** Chạy unit tests DNS/catalog; phần SafeSearch trình duyệt và cấu hình DNS Windows được nghiệm thu ở đợt lab với TV2.

### A11 & A12 — TLS, certificate pinning, backup/restore và security review
- **Thời gian ước tính:** 29/11–02/12/2026 · khoảng 19 giờ.
- **Thành viên chủ trì:** Triển khai cấu hình HTTPS/TLS, kiểm tra SPKI pin ở tầng transport, công cụ backup/restore SQLite qua file staging và thực hiện tổng rà soát bảo mật/tích hợp (`docs/evidence/A12-backend-review.md`).
- **AI hỗ trợ:** Trao đổi kiểm tra tầng bảo vệ CA/hostname/pinning, gợi ý định dạng phân loại finding bàn giao giữa các thành viên.
- **Review & đối chiếu:** `pytest server/tests agent/tests` đạt **135 passed**, `compileall`, `check_structure.py` và 5 kiểm tra tĩnh deployment PASS; ghi nhận rõ giới hạn Docker/VM ở thời điểm 02/12.

### Hoàn thiện cuối kỳ — Docstring, sơ đồ kiến trúc và bảo mật F3.3 / F4.3 / F5.5
- **Thời gian:** 21–29/12/2026.
- **Thành viên chủ trì:** Hoàn thiện [ARCHITECTURE.md](design/ARCHITECTURE.md), bổ sung docstring rõ ràng cho toàn bộ module TV1; triển khai bộ lập lịch dọn dữ liệu tự động 90 ngày (F3.3), ghi nhận IP và diff `before`/`after` trong audit (F4.3), mã hóa AES-GCM các trường nhạy cảm kèm blind index cho `windows_sid` (`migration 006`, `007` — F5.5) và tổng hợp bản vá tích hợp cuối (`0eba56c`).
- **AI hỗ trợ:** Gợi ý các hàm helper mã hóa đối xứng, rút gọn lời mô tả docstring và bổ sung bộ test `test_field_encryption.py`, `test_migrations.py`, `test_reports.py`.
- **Review & đối chiếu:** Tự chạy kiểm thử migration, auth, encryption và report API; xác nhận dữ liệu trong DB đã mã hóa và khớp chuẩn F3.1/F4.3/F5.5.

---

## Thành viên 2 — Windows Agent, đồng bộ mạng và thực nghiệm lab 2 máy

**Phụ trách:** TV2 (`khiem2007`) · **Giai đoạn:** 02/11 – 29/12/2026 · **Công cụ sử dụng:** OpenAI Codex, Google Antigravity

Tôi dựa vào các mục `B01–B10` trong [bảng phân công](management/PHAN_CONG.md) để chủ động nghiên cứu kiến thức Windows internals/mạng, tự thiết kế và viết phần logic cốt lõi, sau đó giao AI hỗ trợ các phần phụ trợ nhỏ (hàm bọc Windows API, script phụ, bộ kiểm thử, chuẩn hóa log/tài liệu) và trực tiếp review, chạy kiểm chứng trên máy Windows thật.

| Khoảng thời gian | Phần thành viên chủ trì (ý tưởng, giải thích, logic chính) | Phần nhỏ giao AI hỗ trợ | Review, cách đối chiếu & giới hạn |
|---|---|---|---|
| 02–28/11 · B01–B04 | Tự chạy thử nghiệm SID và phiên Windows trên máy ảo để xác định chính xác điều kiện tính thời gian sử dụng; tự viết logic lõi đánh giá lịch 7×48, hạn mức ngày/danh mục, điều kiện dừng đếm khi khóa máy hoặc nghỉ (`agent/core/`). | Codex giải thích chi tiết đồng hồ đơn điệu (`monotonic`), rà thứ tự ưu tiên luật trong `engine.py` và bổ sung các ca unit test dùng `FakeClock` cho `counter.py`. | Đối chiếu số giây bộ đếm ghi nhận với thời gian dự kiến khi chuyển trạng thái hoạt động/khóa/idle; toàn bộ core tests pass không phụ thuộc Windows. |
| 29/11–05/12 · A10, B03–B04, B06 | Phối hợp viết phần áp luật tên miền, tên miền con và danh sách luôn cho phép; hoàn thiện bộ đếm bền vững và cơ chế hàng đợi outbox giữ sự kiện cục bộ cho tới khi server ACK. | Codex hỗ trợ hoàn thiện chi tiết xử lý UDP/TCP và SafeSearch trong `agent/dns/`, bổ sung kịch bản mô phỏng trong `agent/core/simulator.py` và test gửi lại khi mất ACK trong `agent/sync/`. | Kiểm tra kết quả tra miền theo luật, kiểm tra tên miền gần giống và thử gửi lặp event; phần SafeSearch trình duyệt xác nhận ở đợt thử Windows sau đó. |
| 06–12/12 · B05–B10 | Tự thiết kế và tích hợp Windows Service (`Session 0`) – Helper – Tray theo đúng phiên trẻ, xử lý lệnh từ server, đối chiếu tiến trình bằng tên + SHA-256, đồng thời sao lưu và khôi phục DNS Windows an toàn. | Codex hỗ trợ hoàn thiện đoạn mã giao tiếp Named Pipe, reconnect backoff, script đóng gói PyInstaller và hỗ trợ phân tích log khi helper đổi tiến trình. | Đối chiếu [TV2-handoff-2026-12-07.md](evidence/TV2-handoff-2026-12-07.md) (cài đặt, ghép máy, chặn ứng dụng đổi tên, DNS) và [TV2-clock-and-profile-findings-2026-12-08.md](evidence/TV2-clock-and-profile-findings-2026-12-08.md). Ghi rõ lúc này chưa đủ mẫu đo 1 giờ hoặc M5. |
| 13–28/12 · Rà soát B06–B10 & chuẩn bị lab | Tự đối chiếu toàn bộ Agent với kết quả chạy trên Windows 11 (lọc DNS khi chuyển tài khoản, nhận diện ứng dụng chưa khai báo, WebSocket khi không có lệnh, quota cuối tuần, phục hồi adapter DNS). | Codex hỗ trợ rà soát diff, bổ sung các bản vá nhỏ và regression tests ở `agent/windows/`, `agent/net/notify.py`, hỗ trợ cấu hình Playwright/báo cáo đối chiếu (`docs/BaoCaoKyThuatMang.md`). | Đối chiếu [E2E-fixes-2026-12-15.md](evidence/E2E-fixes-2026-12-15.md), [E2E-review-2026-12-17.md](evidence/E2E-review-2026-12-17.md) và `F2-loopback-2026-12-28.json`; bộ kiểm thử Python đạt **311+ ca pass**. |
| 29/12 · Thực nghiệm M1–M6 & chốt bản chạy 2 máy thật | Trực tiếp vận hành mô hình 2 máy thật (Máy 1 Server/Parent – Máy 2 Child), ghi nhận đầy đủ bằng chứng `docs/evidence/M1`–`M6` (Wireshark M1, quyền DNS M3, độ trễ 30 mẫu M4, mất mạng/khôi phục M5, sai số đồng hồ M6); tự phát hiện và định hướng sửa 3 lỗi thực tế: cảnh báo Tray 5p/1p bị nuốt, lệch thời gian còn lại giữa Tray–Child–Parent và lỗi Qt6 crash khi khởi động Tray. | Antigravity hỗ trợ viết các phần phụ theo yêu cầu: banner nổi `_ToastBanner` không cướp focus, tính `warning_remaining_seconds` + `server/app/services/quota.py`, auto-polling 5s trên Dashboard, sửa thứ tự `QApplication` trước `ensure_tray_available()` trong `helper.py`, dọn `scripts/README.md` và viết bộ test hồi quy. | TV2 review từng commit (`2c62b6b`, `c6a952b`, `e188124`, `2c50884`); chạy pass **247 agent tests**, **88 server+agent tests**, **27 Dashboard tests**; build và xác minh trực tiếp `OpenGuardKids.exe` chạy sống và đồng bộ thời gian 10 phút trên 2 máy thật. |

---

## Thành viên 3 — Dashboard Web, Tray UI, kiểm thử E2E và tài liệu

**Phụ trách:** TV3 (`FriendlyKh` / `nguyen-dinh-ngoc-khoa`) · **Giai đoạn:** 26/11 – 29/12/2026 · **Công cụ sử dụng:** Google Antigravity

Tôi phụ trách toàn bộ phân hệ giao diện người dùng (React TypeScript Dashboard cho Phụ huynh và Trẻ `child-view`), giao diện Tray PySide6, bộ kiểm thử tự động Playwright E2E, cải tiến trình cài đặt Windows DNS/DoH và biên soạn báo cáo tổng hợp (`C01–C10`). Tôi trực tiếp lên ý tưởng giao diện, thiết kế luồng trạng thái minh bạch (NT1–NT5), viết logic điều phối chính của từng trang và bộ kiểm thử chấp nhận; AI chỉ hỗ trợ sinh các phần UI lặp lại, hàm chuyển đổi nhỏ, mẫu dữ liệu và script định dạng tài liệu, sau đó tôi tự review và chạy kiểm thử xác nhận.

| Khoảng thời gian | Phần thành viên chủ trì (ý tưởng, giải thích, logic chính) | Phần nhỏ giao AI hỗ trợ | Review, cách đối chiếu & giới hạn |
|---|---|---|---|
| 26/11 · C01–C05 (nền tảng UI & Tray) | Phân tích đề bài + 9 ảnh prototype, lập kế hoạch UI/UX (`docs/guides/UI_UX_TEST_PLAN.md`), thiết kế luồng 8 trang quản trị, thiết kế trạng thái Tray PySide6 luôn hiện (NT1–NT4) và luồng tương tác gửi yêu cầu từ trẻ. | Antigravity hỗ trợ dựng mã JSX/CSS lặp lại cho các bảng/form, tổng hợp danh mục mẫu `domainCatalog` 200+ tên miền, khung Demo adapter và 23 unit tests + 17 ca Playwright E2E ban đầu. | TV3 review từng trang và chạy test: `npm test` 9 pass, `pytest` tray 14 pass, `tsc --noEmit` sạch, `vite build` 282 kB, `check_structure.py` PASS. |
| 03/12 · Tích hợp API thật & hoàn thiện C06–C09 | Thiết kế kiến trúc đồng bộ `HttpOgkClient` & `App.tsx` với FastAPI thật (`A03–A09`: cookie/CSRF, Ed25519, `week_start` Thứ 2, `/audit`, `/delete-all`, vai trò chỉ đọc `child-view`) và cơ chế phản hồi trạng thái `degraded` theo ADR-0001 trên Tray. | Antigravity hỗ trợ viết hàm chuyển đổi schema giữa API và UI, lớp lưu hàng đợi SQLite offline cho Tray, luồng `QThread` poll IPC và mở rộng kịch bản Playwright (`08-live-api.spec.ts`). | TV3 review toàn bộ luồng thực tế: `pytest server/tests agent/tests` **168 passed**, `npm test` **14 passed**, Playwright Demo **22/22** & Live API **1/1 (8 chặng)** PASS ([C09-e2e-results.md](evidence/C09-e2e-results.md)). |
| 22–24/12 · Sửa lỗi liên thông & Installer DNS/DoH | Tự rà soát toàn diện hệ thống, phát hiện và phân tích nguyên nhân 13 lỗi thực tế trên Backend/Agent/Dashboard/Tray; thiết kế cơ chế tự động chọn DNS adapter ưu tiên (`-PreferPrimary`) và sao lưu/khôi phục chính sách DoH Chrome/Edge khi gỡ cài đặt. | Antigravity hỗ trợ triển khai các bản vá nhỏ theo từng điểm đã chỉ rõ, viết helper PowerShell cho installer (`detect_dns.ps1`, `install_agent.ps1`, `uninstall_agent.ps1`), bổ sung regression tests và cập nhật tài liệu bàn giao. | TV3 đối chiếu [TV3-progress-and-bugfix-report-2026-12-22.md](evidence/TV3-progress-and-bugfix-report-2026-12-22.md) và chạy lại trên snapshot sạch (`84daf29`): `pytest` **320 passed**, `npm test` **22 passed**, Playwright Demo **24/24**, Live API **1/1**, chạy live 10 nhóm tính năng **10/10 PASS**. |
| 27/12 · C10 (Báo cáo, phụ lục kỹ thuật & công cụ đo lab) | Lên bố cục 8 chương `docs/BaoCao.docx`, viết nội dung phân tích kỹ thuật/bảo mật/quyền riêng tư, thiết kế kịch bản đo M1–M6 (`docs/guides/HuongDanThucNghiemM1-M6.md`) và đặc tả bộ chỉ số quan trắc. | Antigravity hỗ trợ viết script tự động dựng/xuất tài liệu (`scripts/build_baocao_docx.py`, `scripts/export_m1_m6_pdf.py`) và tiện ích đo `scripts/ogk_lab_observer.py`. | TV3 duyệt trực quan từng trang `BaoCao.docx` (29 trang) và `BaoCaoKyThuatMang.pdf` (10 trang), chạy kiểm thử 4 subcommand `ogk_lab_observer.py` PASS, `check_structure.py` PASS; giữ trống ô đo lab cho tới khi TV2 chạy thực nghiệm 2 máy ngày 29/12. |
| 29/12 · Khắc phục bật/tắt chặn web tức thời | Tự kiểm thử và phát hiện lỗi bật mở rồi khóa lại tên miền (như `facebook.com`) nhưng trình duyệt vẫn dùng được qua kết nối cũ/cache; chốt giải pháp tách rõ `explicit_allow`/`hard_block` ở UI WebFilter và ngắt kết nối hiện hữu phía Agent. | Antigravity hỗ trợ viết hàm `setDomainAccessPermission`/`getEffectiveDomainAccess` trong `dashboard/src/utils/webFilter.ts`, lớp hỗ trợ `connection_blocker` và bổ sung unit tests hồi quy. | TV3 review diff (`fb86463`), chạy `vitest` và `pytest` DNS/connection blocker PASS, xác minh mở/khóa lại tên miền hoạt động lặp lại ổn định. |

---

## Quy tắc khai báo

- Nêu rõ file/chức năng nào do thành viên chủ trì và phần nhỏ nào được gợi ý hoặc sinh bởi AI; không ghi chung chung “hỗ trợ code”.
- Thành viên phụ trách phải tự đọc hiểu, review diff, chạy kiểm thử và chịu trách nhiệm hoàn toàn cho nội dung cuối cùng.
- Ghi trung thực cả giới hạn và các hạng mục chưa kiểm chứng (như môi trường Docker/Nginx production hay các phép thử dài hạn ngoài phạm vi lab); không dùng lời giải thích của AI làm bằng chứng kiểm thử Windows/mạng thực tế.
- Tuyệt đối không đưa secret, mật khẩu, token thiết bị, khóa ký Ed25519 hay dữ liệu cá nhân thật của người dùng vào công cụ AI.
