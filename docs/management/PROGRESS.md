# Tiến độ thực tế

## Tổng quan cả nhóm

Bảng này tổng hợp các bản ghi đến **24/12/2026**. Các mục có ngày bên dưới là nhật ký tại thời điểm thực hiện; số test và nhận xét cũ không tự áp dụng cho phiên bản hiện tại.

Lượt sửa 15–17/12 dựa trên ghi chú kiểm thử máy thật ngày 14/12 đã bổ sung policy v1 khi enrollment, API hồ sơ trẻ, báo cáo theo múi giờ, quyền đọc policy của Child-view, tên app trong telemetry, DNS chuyển chế độ theo phiên, WebSocket timeout và giao diện lọc web ([E2E-fixes-2026-12-15.md](../evidence/E2E-fixes-2026-12-15.md), [E2E-review-2026-12-17.md](../evidence/E2E-review-2026-12-17.md)). Đợt rà soát 22–24/12 trên nhánh `khoa` tiếp tục vá 13 lỗi Backend/Agent/Dashboard/Tray (phê duyệt xin thêm giờ khi hết giờ, quyền `child-view`, múi giờ, telemetry `app.blocked`/`domain.blocked` đa luồng, `delete-all` lặp lại, UX lọc web/lịch), bổ sung tự dò DNS tuyến chính và chính sách DoH hoàn nguyên cho Chrome/Edge trong installer ([báo cáo 22/12](../evidence/TV3-progress-and-bugfix-report-2026-12-22.md)). Các ca lab dài hạn (usage một giờ, M5 2×10 phút, Sleep S3/reboot, Docker/Nginx thực tế, M1 Wireshark), hoàn thiện `BaoCao.docx` 20–30 trang và quay `demo/video.mp4` vẫn còn mở.

| Phần việc | Đã có | Việc còn mở | Bằng chứng |
|---|---|---|---|
| TV1 — Backend, dữ liệu, contracts, DNS resolver và triển khai server | API xác thực/ghép thiết bị, policy ký số, sự kiện/ACK, yêu cầu/lệnh, báo cáo, retention; DNS core, tài liệu `BACKEND_GUIDE.md`, docstring và cấu hình triển khai | Xác nhận review contract; Docker/Nginx thực tế; packet capture M1 và hoàn thiện M2 | [Review Backend](../evidence/A12-backend-review.md), [E2E API](../evidence/C09-e2e-results.md), bản ghi triển khai 11/12 bên dưới |
| TV2 — Core, Windows Service/helper, đồng bộ, DNS adapter và đóng gói | Runtime tích hợp, bản PyInstaller, các ca cài/enroll, IPC, app hash, DNS/SafeSearch và lifecycle trên VM; rà soát E2E 15–17/12 | Usage một giờ/M5 chưa đạt; điều tra telemetry/clock, nghiệm thu khóa dự phòng, sleep/resume và reboot | [Bàn giao Windows](../evidence/TV2-handoff-2026-12-07.md), [điều tra 08/12](../evidence/TV2-clock-and-profile-findings-2026-12-08.md), [rà soát 17/12](../evidence/E2E-review-2026-12-17.md) |
| TV3 — Dashboard, Tray, kiểm thử luồng sử dụng, tài liệu và demo | Dashboard Demo/API, Tray/IPC, unit tests/build và E2E (24 Demo + Live API); rà soát & vá 13 lỗi + cải tiến bộ cài DNS/DoH 22/12; kịch bản demo | Kiểm thử giao diện trên bản Agent cuối; mở rộng `BaoCao.docx` 20–30 trang/xuất PDF và quay `demo/video.mp4` | [Dashboard](../evidence/C02-dashboard-build.md), [Tray](../evidence/C05-tray-tests.md), [E2E](../evidence/C09-e2e-results.md), [rà soát 22/12](../evidence/TV3-progress-and-bugfix-report-2026-12-22.md), [demo](../../demo/README.md) |

Để chốt bản bàn giao, cả nhóm cần ghép kết quả Backend, Agent và giao diện trên cùng phiên bản. Một module đã qua unit test hoặc một luồng web đã chạy không có nghĩa toàn bộ hệ thống đã nghiệm thu. Danh mục bằng chứng ở [evidence/README.md](../evidence/README.md).

## 2026-12-22 – 2026-12-24 — TV3 rà soát tích hợp, vá lỗi và kiểm tra trước PR

- Rà soát toàn luồng từ commit nền `fbc9c73` và sửa 13 lỗi ở Backend/Agent/Dashboard/Tray (phê duyệt xin thêm giờ khi hết quota ngày, phân quyền `child-view`, xử lý múi giờ UTC+7, ghi nhận `app.blocked`/`domain.blocked` an toàn đa luồng, lặp lại `DELETE_ALL_DATA`, validation lịch `23:59`, hàng đợi request `400`/`422`, UX lọc web/hạn mức và thông báo thoát Tray B05). Chi tiết tại [TV3-progress-and-bugfix-report-2026-12-22.md](../evidence/TV3-progress-and-bugfix-report-2026-12-22.md).
- Nâng cấp script cài/gỡ Windows (`detect_dns.ps1`, `install_agent.ps1`, `quick_install_agent.ps1`, `uninstall_agent.ps1`, `package_windows_agent.py`): tự chọn adapter tuyến chính (`-PreferPrimary`), bật mặc định tự dò DNS và tắt tạm chính sách DoH của Chrome/Edge có sao lưu/khôi phục khi gỡ (`-SkipDns`/`-SkipBrowserDoh` để bỏ qua), đóng gói kèm `detect_dns.ps1` và `quick_install_agent.ps1` vào ZIP release.
- Kiểm chứng lại trên snapshot sạch ngày 24/12: `pytest server/tests agent/tests` đạt **320 passed, 0 failed** (`server/tests`: 93, `agent/tests`: 227); Dashboard `npm test` đạt **22 passed**, `tsc --noEmit` & `vite build` PASS; `compileall`, `alembic upgrade head`, `scripts/check_structure.py` và `git diff --check` đều PASS.
- Chưa chạy lại các ca nghiệm thu dài hạn trên Windows/Docker (usage 1 giờ, M5 2×10 phút, Sleep S3/reboot, Docker Compose + Nginx TLS, bắt gói M1); chưa hoàn thiện `BaoCao.docx` 20–30 trang, `BaoCaoKyThuatMang.pdf` và `demo/video.mp4`.

## 2026-12-13 — Rà soát mô tả dự án cho cả nhóm

- Viết lại phần giới thiệu và tiến độ ở README để bao quát Backend/DNS, Windows Agent và Dashboard/Tray; thêm hướng dẫn khởi động cho ba thành viên.
- Cập nhật README module, kiến trúc, đặc tả, ma trận yêu cầu, UI test plan và mục lục evidence theo mã và bản ghi hiện có. Bổ sung luồng mạng, bảng so sánh phương án và vai trò của từng thành viên trong báo cáo/demo.
- Tham khảo bố cục README của AdGuard Home và Full Stack FastAPI Template; ghi nguồn trong CONTRIBUTING. Giữ nguyên các bản ghi kiểm thử lịch sử và số liệu gốc.
- Kiểm tra cấu trúc/liên kết Markdown và `git diff --check` đạt. Lượt này chỉ sửa tài liệu, không chạy lại kiểm thử sản phẩm hoặc nghiệm thu lab.

## 2026-12-11 — Hướng dẫn deployment toàn dự án

- Mở rộng `agent/windows/DEPLOYMENT.md` từ phạm vi TV2 thành runbook Backend/SQLite/HTTPS, Dashboard API/Demo, Agent/Tray/DNS; giữ phần kỹ thuật/harness Windows làm tham chiếu. Bổ sung phần mềm, bootstrap tài khoản/policy đầu tiên, lifecycle/backup, 32 test case và tiêu chí ổn định.
- Thêm `OGK_DEV_API_TARGET` cho Vite dev proxy; giữ mặc định HTTP8000 và xác minh TLS khi dùng HTTPS lab qua `NODE_EXTRA_CA_CERTS`. README gốc/Dashboard/deploy dẫn về runbook; nêu rõ Compose chưa phục vụ Dashboard static.
- Kiểm chứng trên thư mục tạm ổ C: thực thi Python trong runbook với DB/CA riêng; migration, guard chống ghi đè, strict HTTPS, Parent/child-view login, enrollment API, policy Ed25519 đầu tiên và Vite HTTPS proxy/session cookies PASS. Không cài service hoặc sửa DNS trong lượt này.
- Frontend trên bản sao cùng source/contracts/lockfile: 14 unit tests PASS, TypeScript PASS, production build PASS. Cú pháp lệnh nhúng và liên kết Markdown được kiểm tra riêng.
- Ổ D đầy gây lỗi cài dependencies và gián đoạn ghi tài liệu. Sau người dùng giải phóng, đã phục hồi file deployment và các tệp runtime bị ảnh hưởng từ bản sao C; nội dung profiler/log được xác minh bằng SHA-256. Đây là sự cố môi trường, không phải kết quả nghiệm thu Agent.
- Chưa chạy lại full Python regression, Agent native/campaign một giờ/M5/S3/reboot hoặc Docker/Nginx thực tế. Các ca/lỗi còn mở 08/12 không được đánh dấu đã đạt chỉ từ cập nhật tài liệu.

## 2026-10-24 — Khởi tạo bộ khung

- Đã đọc kế hoạch và xem 9 ảnh; giữ bản sao nguồn trong docs.
- Đã tạo cây thư mục theo đề xuất, README từng module, phân công 32 task cho 3 người/8 tuần.
- Đã thêm quy trình PR, issue template, CI chỉ kiểm tra cấu trúc và script kiểm tra không có dependency.
- Chưa triển khai backend/dashboard/agent/DNS, chưa có dependency runtime hay migration chạy được.
- Chưa cài Windows service, đổi DNS, kiểm thử tính năng hoặc đo mục tiêu lab.
- Kiểm tra: `python scripts/check_structure.py` — PASS: 17 thư mục bắt buộc, 9 ảnh và toàn bộ liên kết Markdown nội bộ. Chỉ xác minh bộ khung, chưa kiểm thử sản phẩm.

## 2026-10-26 — Điều chỉnh deadline thành 5 tuần

- Lịch hiện hành: 26/10–29/11/2026; đã cập nhật 32 task.
- Phân chia lại 5 mốc cuối tuần; tuần 5 chốt DNS, VM sạch, release candidate và demo.
- Giữ 136 giờ/người và 408 giờ nhóm; trung bình 27,2 giờ/người/tuần. Extension nằm sau deadline.
- Đồng bộ README, PROJECT_BRIEF, PHAN_CONG và DECISIONS; lưu nguồn trước cập nhật trong docs/reference.
- Tạo calendar iCalendar toàn nhóm và từng TV, cùng hướng dẫn chia sẻ/import; chưa tạo lịch trực tiếp trên tài khoản Calendar.
- Chỉ thay kế hoạch và lịch; chưa có bằng chứng mới về tiến độ triển khai sản phẩm.
- Kiểm tra bàn giao: script kiểm tra cấu trúc, đối chiếu 32 task với lịch, định dạng iCalendar và diff Git.

## 2026-11-02 — TV1 A01: SRS, ERD và API contract

- Đã viết `docs/design/SRS.md`: actors/use cases, MVP/extension/out-of-scope, 16 FR có AC riêng, NFR có acceptance ID, traceability đủ 9 ảnh và sequence policy → agent → event.
- Đã viết `docs/design/ERD.md` và `docs/design/API.md`; chốt ownership boundary, transaction/dedup, policy version, status/ACK, expiry, logical entities và endpoints v1.
- Đã bổ sung `docs/design/POLICY_RULES.md` để hoàn tất liên kết từ architecture và ghi truth table schedule/quota/grant/domain; phần này đang chờ review TV1/TV2/TV3 và chưa phải implementation.
- Đã tạo JSON Schema Draft 2020-12 v1 cho common, policy, event, command/ACK, request, grant và IPC; fixtures hợp lệ cho các luồng chính, dùng UUID/domain/SID giả.
- TV2/TV3 review: **chờ xác nhận**; chưa ghi nhận review hoặc acceptance contract v1.
- Diagnostics: VS Code `get_errors` không báo lỗi cho SRS/ERD/API, schema/fixture JSON và README liên quan. Đây là diagnostics cú pháp, chưa phải semantic validation đầy đủ.
- Chưa có server/OpenAPI/migration/runtime; schema format validation không thay semantic checks về ownership, temporal ordering, expiry, policy precedence hay session authorization.
- Bước tiếp: TV2 review policy/event/command/IPC và TV3 review request/UI states; cập nhật contract trước khi implementation lấy schema làm nguồn chuẩn.

## 2026-11-02 — TV2 triển khai B01 và B02

### B01 — Windows technical spikes

- Đã viết `spike_session_sid.py`: enumerate WTS, đọc WinStation/User/Domain, tra SID, nhận diện Session 0/Admin/Standard và lập kế hoạch fallback `WTSDisconnectSession` có guard Session 0 + token xác nhận.
- Đã viết `spike_foreground_idle.py`: đọc foreground HWND/PID/process/session và idle time qua `GetLastInputInfo`.
- Đã viết `spike_ipc_pipe.py`: Named Pipe message mode, DACL chỉ LocalSystem + SID trẻ, giới hạn 4096 byte, allowlist message type, UUID replay cache và timestamp skew tối đa 30 giây.
- Đã viết `spike_dns_backup.py`: đọc adapter active và DNS IPv4/IPv6, phân biệt DHCP/Static, backup JSON, lập kế hoạch/restore có đối chiếu GUID và `ipconfig /flushdns`.
- Tất cả CLI mặc định dry-run/read-only; thao tác ngắt phiên và restore DNS chỉ chạy khi có `--execute` và confirmation token.
- Đã ghi ADR đề xuất cho D03 và D04. Hai ADR chưa Accepted vì còn cần review nhóm và bằng chứng Windows VM.

### B02 — Pure Python core

- Đã thêm `Clock`, `SystemClock`, `FakeClock`; wall-clock UTC và monotonic độc lập, có `advance()` và mô phỏng chỉnh wall-clock.
- Đã thêm `ReasonCode`, `Decision`, `ScheduleWindow`, `CategoryQuota`, `AppRule`, `Grant`, `PolicySnapshot` dưới dạng frozen dataclass.
- `agent/core` không import pywin32/psutil hay Windows API.
- Đã thêm unit test pytest cho khởi tạo/immutability của model, validation và hành vi clock.

### Phạm vi kiểm chứng và giới hạn

- `pytest agent/tests -q` đạt **15 passed**; `compileall`, import `agent.core` và `scripts/check_structure.py` đều PASS.
- Smoke-test read-only trên Windows host bằng CPython 3.13 + pywin32 312 + psutil 7.2.2: WTS đọc đúng Session 0 và phiên console; foreground/PID/process/idle đọc được; IPC từ chối replay/payload quá cỡ/timestamp cũ; DNS backup và restore plan chạy được. Không gọi nhánh `--execute`.
- Chưa có Windows VM hai tài khoản, nên smoke-test host không phải nghiệm thu đầy đủ B01. Chưa thử live Named Pipe với SID sai, disconnect/lock thật, DNS restore thật hoặc adapter DNS Static.
- B01 mới là spike, chưa phải Windows service B05 hay DNS adapter transactional B09.

### Bước tiếp theo

1. Chạy checklist `agent/spikes/README.md` trên snapshot VM và lưu evidence đã che dữ liệu.
2. TV1/TV3 review ADR D03/D04; chỉ Accepted sau test VM.
3. Dùng model/clock B02 làm nền cho B03/B04.

## 2026-11-05 — Đồng bộ đề bài PDF chính thức

- Đã đọc và render kiểm tra đủ 12 trang `docs/DoAn_UD_QL_SD_PC_TreEm.pdf`; xác định đây là nguồn yêu cầu ưu tiên so với 9 ảnh prototype.
- Đã thêm `REQUIREMENTS_TRACEABILITY.md`, `PRIVACY.md`, `THREATMODEL.md`, `AI_USAGE.md` và khung `BaoCaoKyThuatMang.md` cho M1–M6.
- Đã cập nhật brief, kiến trúc, phân công, quyết định, checklist Windows, README và lịch `.ics`: WebSocket/SafeSearch chuyển thành bắt buộc; retention dữ liệu trẻ 90 ngày; video 5–7 phút; ngưỡng policy 60 giây/lệnh 5 giây; tối thiểu 15 unit + 5 integration.
- Đã loại bỏ `window_title` khỏi spike foreground theo NT2. Không có cấu hình Windows/DNS nào bị thay đổi trong lần cập nhật này.
- Chưa triển khai các tính năng mới từ PDF chỉ bằng thay đổi tài liệu. Policy integrity, certificate pinning, child-view, SafeSearch, dataset 200 mục, retention/delete-all, WebSocket và M1–M6 vẫn phải được code/test theo task đã gán.
- Lịch nội bộ 5 tuần được giữ nguyên vì là quyết định trước của người dùng; PDF ghi thời lượng môn học 6 tuần và được ghi rõ như nguồn chính thức.
- Rủi ro tiến độ: tại ngày 05/11, deadline B03 trong kế hoạch là 04/11 nhưng repo chưa có policy engine; phạm vi bắt buộc cũng tăng. Nhóm cần re-estimate D10 trước khi coi mốc tuần 2 còn khả thi.

## 2026-11-23 — TV1 triển khai A02: database foundation

- Đã thêm FastAPI entry point tối thiểu, cấu hình SQLite, SQLAlchemy engine/session factory và metadata ORM baseline theo ERD.
- Đã thêm Alembic baseline `20261123_001_initial_schema.py`; migration tạo DB trống với foreign key, unique constraint và index ERD.
- Kết nối SQLite bật `foreign_keys=ON`, `journal_mode=WAL` và `busy_timeout=5000`; app chạy lab với một worker SQLite.
- Đã thêm unit/integration tests cho pragmas, foreign key, unique event, migration trống và concurrent reader/writer/lock contention.
- Kiểm chứng: `python -m alembic -c server/alembic.ini upgrade head` PASS; `python -m pytest server/tests agent/tests -q` PASS 22 tests; `python scripts/check_structure.py` PASS.
- Chưa triển khai auth, enrollment, API nghiệp vụ hoặc retention/report; các dependency và phạm vi A03 trở đi chưa thuộc A02.

## 2026-11-26 — TV3 C01–C10: Dashboard, Tray, E2E, Docs

### C01 ✅ — UI/UX Analysis & Test Plan
- Tạo `docs/guides/UI_UX_TEST_PLAN.md`: phân tích 9 ảnh tham chiếu, NT1–NT6, traceability matrix T01–T23.

### C02 ✅ — React TypeScript Vite Dashboard Setup
- `dashboard/package.json`, `tsconfig.json`, `vite.config.ts`, `index.html` — React 19, Vite 6, Vitest.
- `npm install` thành công 96 packages.
- Build PASS: `dist/assets/index-CabBsPMk.js 281.77 kB │ gzip: 86.57 kB`

### C03 ✅ — Auth & Child/Device Pairing
- `dashboard/src/types/ogk.ts` — toàn bộ TypeScript types từ contracts.
- `dashboard/src/pages/LoginPage.tsx` — ≥10 ký tự, lockout, Demo/API toggle.
- `dashboard/src/pages/ChildrenDevicesPage.tsx` — enrollment code 8-char/10-min.

### C04 ✅ — Schedule 7×48 / Quota / App Rules / Policy Version
- `dashboard/src/utils/validation.ts` — `validateScheduleSlots()`, `normalizeDomainInput()`.
- `dashboard/src/pages/AppsSchedulePage.tsx` — ma trận 7×48, quota, app rules SHA-256, VERSION_CONFLICT.

### C05 ✅ — Tray UI (PySide6)
- `agent/tray/__init__.py`, `models.py`, `ipc_client.py`, `app.py` — TrayState, IPCClient, OgkTrayApp.
- `agent/tests/test_tray_state.py` — 14 tests PASS (NT2, offline queue, warning thresholds, IPC).
- Lệnh: `QT_QPA_PLATFORM=offscreen python -m pytest agent/tests/test_tray_state.py -v`

### C06 ✅ — Requests & Commands Dashboard
- `dashboard/src/pages/RequestsPage.tsx` — approve/reject atomic transition.
- `dashboard/src/pages/CommandsPage.tsx` — 5-state commands, KHÔNG "success" trước `executed` ACK.

### C07 ✅ — Reports, Audit & Child-view
- `dashboard/src/pages/ReportsPage.tsx` — daily/weekly chart, audit log, delete-all 2-step, child-view.

### C08 ✅ — Web Filter & SafeSearch
- `dashboard/src/data/domainCatalog.ts` — 200+ domain entries, NT6 protected allowlist.
- `dashboard/src/pages/WebFilterPage.tsx` — 6 categories, SafeSearch, locked allowlist.

### C09 ✅ — E2E Playwright Tests
- `dashboard/playwright.config.ts` — Firefox only, Vite auto-start, demo mode.
- `dashboard/e2e/fixtures.ts` — shared authed page fixture.
- `dashboard/e2e/01-login.spec.ts` → `07-reports-childview.spec.ts` — 17 test cases (T01–T15).
- Lệnh: `cd dashboard && npx playwright test`

### C10 ✅ — Documentation
- `dashboard/README.md` — cập nhật với install/run/test/build commands.
- `agent/tray/README.md` — cập nhật với kiến trúc, cài đặt, quy tắc.
- `dashboard/e2e/README.md` — cập nhật với 17 test cases.
- `docs/AI_USAGE.md` — thêm dòng TV3 với bằng chứng kiểm thử.
- `docs/evidence/` — C01, C02, C09 evidence files.

### Tổng kết kiểm tra 2026-11-26
- **Python**: `python -m pytest -q` → 22 (cũ) + 14 (tray) = **36 passed**
- **JS unit**: `cd dashboard && npm test` → **9 passed**
- **TypeScript**: `tsc --noEmit` → **clean**
- **Build**: `vite build` → **PASS 282 kB**
- **check_structure.py**: PASS (chỉ thêm file, không xóa)

## 2026-11-26 — TV1 triển khai A03: authentication và authorization cơ bản

- Đã thêm migration/model auth: role `parent|child-view|admin`, session server-side 12 giờ, login lockout và CSRF hash gắn session.
- Đã triển khai `POST /api/v1/auth/login`, `POST /api/v1/auth/logout`, `GET /api/v1/auth/me` và `GET /api/v1/auth/children` cùng alias `/auth/*`.
- Mật khẩu dùng Argon2id; cookie `HttpOnly`, `SameSite=Lax`, `Secure` trong production; mutation logout yêu cầu `X-CSRF-Token` khớp session.
- 5 lần đăng nhập sai theo `(email, IP)` khóa 15 phút; session hết hạn/revoke từ chối; parent/child-view/admin và ownership query đã được kiểm tra ở backend.
- Kiểm chứng: `python -m pytest server/tests/test_db_config.py server/tests/test_db_foreign_keys.py server/tests/test_migrations.py server/tests/test_auth.py -q` PASS 9 tests; `python -m alembic -c server/alembic.ini upgrade head` PASS.

## 2026-11-26 — TV1 triển khai A04: enrollment và device token lifecycle

- Đã thêm migration/model enrollment gắn child, credential access, lịch sử refresh-token rotation và throttle thử sai theo IP.
- Parent tạo enrollment code 8 ký tự, hạn 10 phút, một lần dùng; HMAC-SHA256 verifier yêu cầu `OGK_ENROLLMENT_PEPPER` ổn định, tối thiểu 32 bytes. Sai 5 lần trong 15 phút sẽ khóa IP 15 phút.
- Agent enroll atomically consume code và tạo device; cấp opaque access token 15 phút cùng refresh token 30 ngày. Token plaintext chỉ trả một lần, DB lưu hash/verifier.
- Refresh rotate access/refresh; replay token cũ revoke credential. Device bearer auth kiểm tra expiry/revoke; parent chỉ revoke/list device thuộc ownership scope của mình.
- Đã cập nhật API, ERD, threat model, hướng dẫn cấu hình pepper và `.env.example`. Agent DPAPI/pinning/heartbeat vẫn ngoài A04 (B06/A11).
- Kiểm chứng sau hợp nhất: `python -m pytest server/tests agent/tests -q` PASS 47 tests; `python -m compileall -q server agent` PASS; `python scripts/check_structure.py` PASS. Có warning deprecation trong pytest/AnyIO dependency, không phát sinh test failure.

## 2026-11-27 — TV1 triển khai A05: signed policy snapshots

- Đã thêm parent policy GET/PUT và agent policy GET với device/owner scoping, ETag/If-Match, immutable version history và conflict `409 VERSION_CONFLICT`.
- Snapshot được validate bằng JSON Schema Draft 2020-12, canonicalize bằng JSON UTF-8 đã sort keys/compact separators và ký Ed25519; private key server-side, public key map hỗ trợ nhiều key ID.
- Agent verifier từ chối schema sai, key không tin cậy hoặc chữ ký sai trước khi trả snapshot cho caller để apply. Policy update và audit cùng transaction; stale version không thay đổi bản hiện hành.
- Cấu hình qua `OGK_POLICY_SIGNING_KEY_ID`, `OGK_POLICY_SIGNING_PRIVATE_KEY` và `OGK_POLICY_VERIFY_PUBLIC_KEYS`; không có signing-key fallback.
- Kiểm chứng: `python -m pytest -q` PASS 46 tests; `python -m compileall -q contracts agent server tests` PASS; `python scripts/check_structure.py` PASS; `git -c core.whitespace=cr-at-eol diff --check` PASS. Pytest có một warning deprecation từ AnyIO dependency.

## 2026-11-27 — TV1 triển khai A06: heartbeat và event ingestion/ACK

- Thêm `POST /api/v1/agent/heartbeat` dùng bearer identity, cập nhật `last_seen_at/applied_policy_version`, trả thời gian server và desired policy version. Mất liên lạc được suy ra theo ngưỡng 180 giây, không suy ra thiết bị đã tắt.
- Thêm `POST /api/v1/agent/events/batch` tối đa 100 event, validation envelope/payload theo allowlist, transaction SQLite, dedup `(device_id,event_id)` và ACK chỉ sau commit.
- Replay/lost ACK, event trùng trong cùng batch và replay sau khi đã commit không nhân `UsageInterval` hoặc `DeviceEvent`; payload sai hoặc batch vượt bound không commit dữ liệu.
- Kiểm chứng: test integration A06 pass cho heartbeat, auth bearer, batch usage, replay, duplicate trong batch, invalid payload và batch bound; ngưỡng 180 giây có unit assertion.

## 2026-11-28 — TV1 triển khai A08: command queue/ACK/audit/WebSocket notify

- Thêm API parent tạo/lịch sử allowlisted command; command dùng dedup `(device_id,dedup_key)`, expiry và lifecycle `queued/delivered/executed/failed/expired`.
- Thêm API agent polling và ACK; delivery không suy ra execution, ACK replay trùng không nhân audit, ACK conflict không ghi đè kết quả đã chốt.
- Thêm WebSocket notify `command.created` theo device access token; notification không thay polling/queue và reconnect vẫn nhận pending intent.
- Thêm timestamps issued/delivered/resolved và migration lifecycle; audit ghi issue/delivery/result/expiry.
- Kiểm chứng: `python -m pytest server/tests -q` — 31 passed trên nhánh A08.

## 2026-11-28 — TV1 triển khai A09: report/audit/retention/delete-all

- Thêm báo cáo daily/weekly theo timezone của child, dedup interval, top 10 app/domain, block/request summary và trạng thái telemetry thiếu.
- Thêm audit pagination/cursor và redaction; ownership áp dụng cho parent/child-view/admin.
- Thêm retention 90 ngày theo batch cho usage, events, audit, request, grant và command; thêm delete-all với CSRF và command agent allowlisted.
- Thêm migration index report/retention và test integration A09.

## 2026-11-28 — TV2: nền B03/B04

- Đã thêm policy evaluator thuần Python cho precedence manual lock, app block/exception, lịch nửa mở, daily/category quota và grant; có ngưỡng cảnh báo 10/5/1 phút.
- Đã thêm counter checkpoint SQLite chỉ tính sample active/unlocked/awake/fresh, dùng monotonic trong một tiến trình; bỏ qua gap khi sleep/restart và phát hiện wall-clock rollback.
- Unit tests bao gồm precedence, giới hạn grant, restart, locked interval, clock rollback và sleep gap. Đây là nền core; B03 vẫn thiếu simulator/grace enforcement, B04 còn thiếu split interval tại local midnight/policy transition và server-time check. B05–B10 chưa có implementation production hoặc nghiệm thu Windows VM.

## 2026-12-02 — TV2: tiếp tục B03/B04/B06

- Counter tách interval đo được tại local midnight; chỉ gán app usage khi foreground không đổi giữa hai sample. Wall-clock jump và server-time skew vượt ngưỡng làm trạng thái degraded và không cộng usage.
- Grace controller dùng monotonic: 60 giây sau chuyển allow→deny bởi lịch/quota; manual lock và app block không nhận grace. Đây là state machine thuần Python, chưa nối với Windows enforcement.
- Event outbox SQLite lưu trước khi gửi, giới hạn batch 100, chỉ xóa ID được ACK. Integration test mất ACK với API A06 thật xác nhận replay không nhân usage interval.
- B06 đã có signed policy cache SQLite: xác minh Ed25519/device/version trước khi lưu và khi đọc offline, không thay cache khi policy lỗi. B07 đã có command inbox SQLite: lưu intent/result, từ chối replay sai nội dung, kiểm tra expiry, ACK có thể thử lại sau restart; executor cần idempotent và xác nhận session trước khi trả thành công.
- Đồng bộ `command.schema.json` với envelope API (`status` và `DELETE_ALL_DATA`); test xác nhận dữ liệu API đi qua shared schema.
- Nối một chu kỳ sync cục bộ qua fake transport: heartbeat trước, xác minh/fetch policy, flush event, poll command, thi hành có xác nhận rồi ACK; heartbeat offline giữ hàng đợi, không báo applied version vượt cache đã xác minh. Chưa có scheduler 60 giây hoặc Windows service.
- B05 thêm bộ chọn process thuần Python theo SID/session, tên hoặc SHA-256, loại PID được bảo vệ và tiến trình hệ thống; policy schema nhận hash tùy chọn. Chỉ test bộ chọn và hàm hash file, chưa có Windows process executor hay kiểm chứng kill app demo.
- B07 thêm request outbox SQLite cho yêu cầu offline; replay cùng ID, chỉ xóa sau phản hồi khớp. `request.schema.json` nhận `false_positive` đúng như API hiện có. Chu kỳ sync fake transport đã kiểm thử cả đường gửi request; Tray thực chưa nối vào queue này.
- B09 đã có transaction boundary DNS qua fake driver: preflight, backup, apply/verify, rollback, restore theo adapter GUID. Chưa có driver thay DNS Windows thật, SafeSearch browser/nslookup evidence hoặc VM.
- B05 service/helper, phần còn lại B06 (enroll/token refresh/heartbeat), B07 (WebSocket/Windows executor), B08 Tray wiring và B10 packaging vẫn chưa hoàn thành hoặc nghiệm thu VM. Không xem các bài test fake driver/transport là nghiệm thu máy Windows.

## 2026-12-03 — TV2: simulator B03

- Thêm `agent/core/simulator.py` để chạy từng giây bằng fake clock, nối `UsageCounter`, policy engine và `GraceController`. Kịch bản mẫu quota 180 giây cho kết quả hết quota tại giây 180 và hết grace tại giây 240, không cần `sleep` thực.
- Các kịch bản kiểm tra ngưỡng cảnh báo 10/5/1 phút, manual lock ngắt grace và không cộng thời gian phiên đã khóa, cùng mốc kết thúc lịch nửa mở. Đây là kiểm thử logic cục bộ, chưa thay cho helper/service hoặc bằng chứng Windows VM B05–B10.

## 2026-11-29 — TV2 triển khai A10: DNS proxy, dataset và SafeSearch

- Đã tạo catalog JSON dùng chung cho agent và dashboard: 215 domain thuộc đủ 6 nhóm; protected allowlist có 6 domain.
- Đã thêm policy evaluator domain với chuẩn hóa IDNA, precedence cho protected allowlist/allowlist/blocklist/category/schedule và hỗ trợ `restrict`.
- Đã thêm DNS proxy UDP/TCP chỉ bind loopback, bounded cache, retry TCP khi response UDP bị truncate, SafeSearch mapping cho `www.google.com` và SERVFAIL khi upstream lỗi. Không ghi full query log.
- Đã cập nhật policy schema/tài liệu và bổ sung unit tests cho catalog, rule precedence, schedule, SafeSearch, UDP/TCP và upstream IPv4/IPv6.
- Kiểm chứng: `python -m pytest -q` — 112 passed; `npm --prefix dashboard test` — 9 passed; `npm --prefix dashboard run typecheck` — PASS; `npm --prefix dashboard run build` — PASS. Python tests phát 4 deprecation warnings từ AnyIO/Starlette.
- Chưa xác minh SafeSearch bằng `nslookup`/browser trên lab; chưa thay đổi DNS của Windows host. Đây là lõi proxy A10, chưa bao gồm adapter cấu hình/rollback DNS của B09 hoặc triển khai Windows service.

## 2026-12-02 — TV1 triển khai A11: TLS deployment, certificate pinning và SQLite backup

- Đã thêm Docker Compose cho FastAPI một worker và Nginx reverse proxy; chỉ public cổng 443, cấu hình TLS 1.2/1.3, WebSocket upgrade và volume riêng cho SQLite/backups. Docker build excludes env files, certificates, keys, runtime DBs and backups.
- Production startup now requires a file-backed SQLite URL, enrollment pepper of at least 32 bytes, and valid Ed25519 signing key material; no production secret fallback is added.
- Added reusable agent HTTPS transport requiring CA and hostname verification, TLS 1.2+, and a matching leaf SPKI SHA-256 active/backup pin. HTTP URLs and pin mismatch fail closed; no downgrade or insecure verification option exists. The existing repository has no agent HTTP sync call sites yet, so the transport is tested independently and still needs integration by the Windows sync task.
- Added SQLite online backup and staged restore commands. They verify integrity, foreign keys, and Alembic revision; restore keeps a verified pre-restore copy and refuses a target with WAL/SHM sidecars.
- Fixed Alembic SQLite migration connection commits so the revision is persisted; migration tests now assert the current revision, including repeat-upgrade coverage.
- Validation: `python -m pytest -q` — **131 passed** (four existing dependency deprecation warnings); `python -m compileall -q agent server scripts` — PASS; `python scripts/check_structure.py` — PASS; `git diff --check` — PASS. Compose YAML parsed and topology checks confirmed the app port is internal and only 443 is published.

## 2026-12-02 — TV1 A12: backend integration/security review

- Đã rà soát ownership/CSRF, enrollment/token lifecycle, event dedup, request/grant transitions, command expiry/ACK và deployment proxy boundary.
- Đã bỏ bearer token khỏi query của WebSocket agent; endpoint yêu cầu Authorization header và API contract đã được cập nhật.
- Nginx access log chỉ ghi method + `$uri` (không ghi query/referrer/user-agent); Uvicorn access log tắt. Nginx ghi đè `X-Forwarded-For` bằng `$remote_addr` để client không giả IP dùng cho login rate-limit.
- Đã sửa chuẩn hóa UTC cho timestamp event, expiry và ACK có timezone khác UTC; thêm regression test và kiểm tra command hết hạn không được giao cho agent.
- Kiểm chứng backend: `python -m pytest server/tests agent/tests -q` — **135 passed**, 4 warning deprecation dependency; compileall, structure check, `git diff --check` đều PASS. Kiểm tra tĩnh deployment có 5 assertion PASS.
- E2E C09: `cd dashboard && npx playwright test --reporter=list` — **17 failed** tại bước chờ password input; snapshot cho thấy Demo parent dashboard đã authenticated sẵn. Đây là lệch fixture/spec thuộc TV3, đã ghi handoff trong `docs/evidence/A12-backend-review.md`; không thay đổi phần TV3.
- Chưa có Docker CLI/Windows VM/lab: chưa xác minh Compose live, Nginx/TLS thực, tích hợp agent HTTPS pinning với sync, Windows service/DNS hoặc phép đo packet/network. Agent HTTPS transport hiện được test độc lập và chưa có call site nghiệp vụ.
- Đã ghi giải thích demo TCP/HTTPS/application ACK và ma trận evidence T01/T02/T08–T11 trong `docs/evidence/A12-backend-review.md`. A12 còn phụ thuộc kết quả UI E2E/lab và handoff các phần TV2/TV3; không tuyên bố nghiệm thu toàn hệ thống.
- Docker CLI is unavailable in this environment, and no deployment certificate/host was provisioned; image build, live Compose startup, Nginx TLS handshake, and real certificate-rotation test remain **not run**. Local TLS tests cover trusted/untrusted CA, hostname mismatch, correct/backup/wrong pin, and env-based client setup.


## 2026-12-03 — TV3 hoàn thiện tích hợp API thật, nâng cấp Tray C05, sửa toàn bộ E2E C09 và bổ sung C10

### Các hạng mục đã bổ sung & khắc phục (tracking chi tiết)

1. **Đồng bộ Dashboard (`HttpOgkClient` & `App.tsx`) với FastAPI thật A03–A09 (C02–C04, C06–C08):**
   - Sửa `dashboard/src/api/client.ts`: tự động đọc `X-CSRF-Token` từ response header và cookie `ogk_csrf`; gọi đúng `GET /api/v1/auth/children`; gửi đúng `{ child_id }` cho `POST /api/v1/enrollment-codes` (`extra="forbid"`); tính `connectivity` theo ngưỡng 180 giây của A06; thêm `serializePolicyForContract()` tuân thủ tuyệt đối `contracts/schemas/policy.schema.json` (`additionalProperties: false`) và hiển thị chữ ký `Ed25519`; gửi đủ `command_id`, `dedup_key`, `expires_at`, `payload` cho `POST /api/v1/devices/{id}/commands`; tính `week_start` luôn là Thứ 2 cho `GET /api/v1/reports/weekly`; giải mã phân trang `GET /api/v1/audit`; gọi đúng `POST /api/v1/children/{id}/delete-all`; parse đầy đủ lỗi FastAPI (`detail` string & structured `409 VERSION_CONFLICT` / `QUOTA_EXCEEDED`).
   - Sửa `dashboard/src/App.tsx` & `AppsSchedulePage.tsx`: xử lý sạch quyền `child-view` (không gọi endpoint chỉ dành cho parent gây `403`), xử lý thiết bị mới chưa có policy (`404 POLICY_NOT_FOUND`), bỏ chuỗi giả SHA-256 toàn số 0, và khởi tạo `DemoOgkClient` ở trạng thái chưa đăng nhập mặc định (`startAuthenticated = false`) để khắc phục lỗi handoff A12.
   - Bổ sung unit test cho `HttpOgkClient` & lockout `DemoOgkClient` trong `dashboard/src/utils/validation.test.ts` (**14 passed**).

2. **Hoàn thiện PySide6 Tray (`agent/tray/`) & mở rộng kiểm thử (C05 / B08):**
   - `agent/tray/ipc_client.py`: hỗ trợ **Windows Named Pipe** (`\\.\pipe\OpenGuardKidsIpc` qua `pywin32`), POSIX Unix socket và `mock`; giới hạn kích thước gói tin `4096` byte; kiểm tra NT2 đệ quy chặn `window_title`, `url`, `full_url`, `screenshot`, `keylog`, `device_token`, `access_token`, `refresh_token`; tạo message chuẩn `contracts/schemas/ipc_message.schema.json`.
   - `agent/tray/models.py`: thêm `OfflineRequestStore` (SQLite) lưu bền vững yêu cầu offline qua restart; chuẩn hóa loại yêu cầu (`time_extension`, `app_exception`, `false_positive`); thêm trạng thái `online | degraded | offline` & kiểm tra telemetry quá hạn (`ADR-0001`); thêm `explain_reason_code()` hiển thị cả lý do và người đặt luật (`NT4`).
   - `agent/tray/app.py`: trích xuất `ensure_tray_available()` fail-stop (`NT1`/`F5.7`); chuyển poll IPC sang `QThread` nền không làm đơ UI; chặn lỗi báo hết giờ giả trước khi nhận telemetry đầu tiên (`initialized=False`); đổi cảnh báo 10/5/1 phút & grace 60s sang non-blocking `showMessage`; từ chối nhập URL đầy đủ ở form báo chặn nhầm (`NT2`); thay stub thoát bằng `QInputDialog` xác thực qua IPC.
   - Mở rộng `agent/tests/test_tray_state.py` lên **18 passed, 0 warnings** (bao gồm xác minh `jsonschema` Draft 2020-12 và kiểm thử vòng đời `OgkTrayApp` offscreen).

3. **Sửa toàn bộ Playwright E2E (khắc phục 17/17 lỗi từ A12) & thêm Live API E2E (C09):**
   - Viết lại toàn bộ `dashboard/e2e/fixtures.ts` và 7 spec `01` → `07`: loại bỏ 100% `test.skip()` và `.catch(() => false)`, bổ sung kiểm thử đầy đủ T01–T16 (kể cả lỗi mạng/khôi phục, mobile `390×844`, điều hướng phím `Tab`).
   - Thêm `dashboard/e2e/08-live-api.spec.ts` chạy trực tiếp Firefox thật ↔ Vite proxy ↔ FastAPI thật + SQLite + Alembic + Ed25519 + CSRF cho cả `parent` và `child-view`.

4. **Hoàn thiện tài liệu C10 & review chéo:**
   - Tạo `docs/BaoCao.docx` (báo cáo tổng hợp đồ án, phân công & tỷ trọng, kết quả kiểm thử thật và giới hạn trung thực), `demo/README.md` (kịch bản & shot list quay video 5–7 phút), `docs/evidence/C05-tray-tests.md`.
   - Cập nhật `README.md` (hướng dẫn cài & chạy máy sạch ≤15 phút), `dashboard/README.md`, `agent/tray/README.md`, `dashboard/e2e/README.md`, [C01](../evidence/C01-ui-ux-plan.md), [C02](../evidence/C02-dashboard-build.md), [C09](../evidence/C09-e2e-results.md), `docs/PRIVACY.md`, `docs/THREATMODEL.md`, `docs/design/DECISIONS.md`, [ADR-0001](../adr/ADR-0001-degraded-telemetry-accounting.md) và [ADR-0002](../adr/ADR-0002-disconnect-is-not-lock.md) (ghi nhận review TV3), `docs/REQUIREMENTS_TRACEABILITY.md`, `docs/AI_USAGE.md`.

### Kết quả kiểm chứng toàn diện 2026-12-03

- **Python (`server/tests` + `agent/tests`):** `pytest server/tests agent/tests -q` — **168 passed, 0 failed** (gồm **18/18** tray tests, T01–T02, T08–T11, DNS proxy & TLS pinning).
- **Dashboard Unit & Build:** `npm --prefix dashboard test` — **14 passed**; `npm run typecheck` — **0 errors**; `npm run build` — **PASS (322.71 kB)**.
- **Playwright E2E (Demo — Firefox 159.0):** `npx playwright test --reporter=list` — **22 passed, 0 failed, 0 skipped (20.4s)**.
- **Playwright E2E (Live FastAPI API):** `VITE_API_MODE=api npx playwright test --reporter=list` — **1 passed (8 chặng liên hoàn trong 3.3s)**.
- **Structure & Compile:** `python scripts/check_structure.py` — **PASS**; `compileall` — **PASS**.

### Hạng mục còn phụ thuộc môi trường Lab / Windows VM (không thuộc lỗi mã TV3)

- `demo/video.mp4` chưa quay hình cuối (cần Windows VM đóng gói B10 từ TV2 để quay đủ Service + DNS thật; kịch bản sẵn sàng tại `demo/README.md`).
- `docs/BaoCaoKyThuatMang.pdf` (M1–M6) chưa xuất PDF cuối vì còn chờ số đo thực tế ≥30 mẫu và ảnh Wireshark trên Windows VM từ TV1/TV2.
- Endpoint `POST /api/v1/children` và `PATCH /api/v1/children/{id}` chưa được mở phía backend TV1 (UI đã xử lý thông báo rõ ràng `ENDPOINT_NOT_IMPLEMENTED` thay vì lỗi 404 khó hiểu).

## 2026-12-06 — TV2: dựng Windows 11 VM và kiểm chứng B01

- Đã dựng `OGK-TV2-Win11` trên Oracle VirtualBox, cài Windows 11 Enterprise Evaluation, Guest Additions, CPython 3.13.17, dependency agent và hai tài khoản lab `ogklab` (Admin) / `Child` (Standard). Repo được mount chỉ đọc trong VM; NAT hoạt động.
- Spike session/SID nhận đúng Session 0, console Parent SessionId 1 và Child SessionId 2. Spike foreground/idle chạy trong chính phiên Child. Named Pipe live cho Child kết nối và từ chối Parent ngoài DACL với `Access is denied`; dry-run từ chối replay, oversized payload và timestamp cũ. DNS backup/restore plan chạy với adapter NAT DHCP mà không đổi DNS.
- Khi khóa Child bằng Win+L, WTS vẫn báo console SessionId 2 là `ACTIVE` còn foreground là `LockApp.exe`; B05 cần sự kiện lock/unlock riêng để không cộng quota nhầm. Chưa kiểm chứng fallback disconnect từ process Session 0.
- `python -m pytest -q agent/tests -p no:cacheprovider` trên Windows 11 VM: **121 passed**. Bằng chứng và giới hạn tại `docs/evidence/B01-windows11-vm-2026-12-06.md`.
- Host Hyper-V/VBS làm VirtualBox kẹt khởi động EFI khi dùng hai vCPU; Windows Setup từ chối một vCPU. VM hiện dùng một vCPU và image được áp dụng qua DISM, nên đây là lab Windows 11 **không được hỗ trợ về cấu hình CPU**. Chưa nghiệm thu B05–B10 production, DNS restore thật, lock/disconnect Session 0 hay cài/gỡ bản đóng gói.

## 2026-12-06 — TV2: rà soát B01–B10, process executor và DNS driver

- Thêm executor Windows giữ process handle và kiểm tra lại SID/session/creation time trước khi kết thúc app. Lab Child chạy thật đã từ chối identity sai và chặn app demo đổi tên bằng SHA-256. Chưa nối vào service.
- Thêm driver DNS PowerShell theo GUID, DHCP/static từng family, preflight và flush cache; đã đọc adapter VM thật. Bổ sung DNS listener loopback IPv6 UDP/TCP để khớp cấu hình `::1` trong transaction. Elevated apply/restore chưa chạy được qua guestcontrol vì thiếu interactive window station.
- Regression trên Windows VM: **129 passed**. Các khoảng trống B05–B10 được ghi cụ thể tại `docs/evidence/TV2-gap-audit-2026-12-06.md`; không đánh dấu toàn bộ TV2 hoàn thành.
- VM từng pause vì D: đầy; đã dùng VirtualBox chuyển VM cũ `Children` sang `C:\VM-Lab` và resume Windows 11, bảo toàn dữ liệu lab.

## 2026-12-06 — TV2: hoàn thiện luồng Windows B05

- Thêm SCM service LocalSystem/Session 0; chọn Child bằng SID/token, khởi chạy helper/Tray bằng WTS token đúng phiên; nhận foreground/idle, WTS lock/unlock và suspend/resume; nối counter checkpoint và app executor vào vòng chạy service.
- Named Pipe B05 có DACL LocalSystem + Child, từ chối remote, xác thực client bằng PID/SID/session thực, chỉ nhận helper được supervise; kiểm tra UUID replay, freshness, payload 4096 byte và NT2. Client xác thực server qua PID/account của service trong SCM.
- VM đã xác minh Child Session 2 / service Session 0, chặn demo đổi tên bằng SHA-256, giữ nguyên demo Parent và executable Windows, degraded khi helper chết rồi phục hồi với PID mới. Client Child khác PID bị từ chối; Parent ngoài DACL nhận Access denied; Child không ghi được config/mã service. Năm client đóng sớm không làm pipe ngừng phục vụ.
- Sửa race process thoát giữa các lần đọc native API, khôi phục pipe sau early-disconnect, tránh status PID cũ sau restart và tránh hiển thị quota 0 giả trên Tray khi B05 chưa enroll policy.
- Regression trên Windows VM: **144 passed**. Hướng dẫn tại `agent/windows/B05.md`; bằng chứng tại `docs/evidence/B05-windows-service-2026-12-06.md`. B06–B10 và nghiệm thu sleep/độ chính xác dài hạn còn theo phân công; không tuyên bố hoàn tất toàn bộ TV2.

## 2026-12-07 — TV2: tích hợp B06–B10 và nghiệm thu bản đóng gói

- Nối signed policy, engine/counter/grace, request/command và grant bền vững vào service. Thêm worker mạng tách khỏi vòng enforcement, heartbeat 60 giây, WSS notify + polling fallback, DPAPI và enroll/refresh qua API thật.
- Tray dùng usage/grace từ service; không tự trừ thời gian lúc idle/locked. Sửa việc đọc lại mẫu cũ gây hụt usage; interval sự kiện không chồng lấn và không gán nhầm app tại lần đổi foreground. Bổ sung khôi phục sau khi sửa đồng hồ dựa trên server-time đã xác thực.
- DNS có lifecycle backup/restore, phục hồi sau crash, DHCP/static IPv4/IPv6 và flush cache khi policy đổi. Công việc adapter/flush chạy nền. Windows DNS socket dùng exclusive bind để tránh tiến trình khác giành cổng bằng SO_REUSEADDR.
- Đã build PyInstaller onedir và cài/enroll bản `.exe` trong VM. DHCP/static apply/restore và DNS UDP/TCP IPv4/IPv6, SafeSearch DNS đã được kiểm chứng trong các bước lab. Hướng dẫn tại `agent/windows/DEPLOYMENT.md`; script cài/enroll/gỡ và bộ chạy nghiệm thu nằm trong `scripts/`.
- Regression Windows: **214 passed** cho agent + backend; sau đó **15 passed** cho DNS gồm hai ca socket ownership mới. Đang kiểm tra thêm thay đổi refresh và hoàn tất vòng nghiệm thu VM; chưa coi kết quả unit/API là toàn bộ nghiệm thu Windows.
- Bộ chạy lab cũ gặp lỗi ACL và backend còn tiến trình con giữ cổng. Giữ nguyên thư mục cũ, chuyển mã nghiệm thu sang bản sao được bảo vệ `C:\lab\tv2-source`; không đổi DNS hoặc bảo mật trên Windows host. Kiểm duyệt tự động từ chối phương án SYSTEM chạy mã từ UNC và đổi ownership đệ quy; hai phương án đó đã bị bỏ.
- Các bằng chứng M3–M6, đo usage một giờ, sleep phần cứng, SafeSearch trên browser và vòng restart/uninstall phải ghi theo kết quả thực tế; chưa có kết quả thì không đánh dấu pass.

- Kiểm thử hồi quy mới nhất trên Windows VM: **230 passed, 0 skipped** (134,30 giây). Bao gồm HTTPS/WSS thật, giải phóng DB connection sau WSS auth, re-enroll cùng SID giữ device/usage, xóa credential sau DELETE ACK, chặn cache junction, helper cũ tự thoát sau service recovery và hàng đợi Tray chỉ xóa sau service ACK. Có 8 cảnh báo deprecation từ thư viện.

- Sau tối ưu đường lệnh: **233 passed, 0 skipped** (127,15 giây, 7 cảnh báo deprecation). HTTPS tái sử dụng kết nối đã xác minh, không implicit reconnect/bù gửi mutation; xử lý/ACK lệnh trước outbox thường, polling dự phòng 1 giây và queue đánh thức service ngay. Ngưỡng nghiệm thu command <5 giây vẫn giữ nguyên; các lần đo trước vượt ngưỡng được giữ là không đạt.

- Tách hẳn luồng command/ACK khỏi heartbeat/policy/outbox: **234 passed** (125,93 giây), gồm ca giữ upload event để chứng minh lệnh vẫn ACK độc lập. Sau đó **16 passed** cho IPC và wakeup, gồm hai ca mới: telemetry khóa hợp lệ đánh thức service; client sai PID không thể đánh thức. Thay đổi này cũng giới hạn việc xác nhận DELETE ACK cho đúng chủ sở hữu command inbox.

- Hồi quy toàn bộ sau bổ sung barrier xóa dữ liệu: **236 passed, 0 skipped** (197,67 giây). Luồng dữ liệu phải xác nhận đã dừng ghi trước khi purge; luồng command vẫn có thể gửi ACK và phục hồi ACK sau restart. Bản trước barrier đã đo đủ 30 lệnh: max **4,416 giây**, khóa phiên thật **3,341 giây**; chiến dịch dừng sau đó do TLS timeout khi quan sát lệnh CLEAR, nên chưa đánh dấu vòng nghiệm thu hoàn tất. Mẫu thô đã chọn lọc tại `docs/evidence/TV2-latency-2026-12-07.json`.

- Backend lab chuyển sang Windows Selector loop và HTTP h11; đã xác minh cấu hình thực tế qua stack dump. Lượt sau đo 30 ACK có max **3,180 giây**, nhưng native LOCK **5,186 giây** nên lượt đó vẫn không đạt. Bổ sung helper gửi ngay telemetry khóa đã quan sát thay vì đợi tick UI tiếp theo; **8 kiểm thử helper/TLS đạt** (36,51 giây), gồm không bịa xác nhận khi native lock thất bại và phục hồi DELETE ACK sau restart mà không tải lại policy. Đang đóng gói và đo lại thay đổi helper này.

- Quan sát VM xác nhận lỗi phân loại lock: WTS báo locked trong khi input desktop vẫn là `Default`. Bổ sung đọc WTSINFOEX trực tiếp qua ctypes (pywin32 chưa hỗ trợ InfoClass 25), kiểm tra level/session/độ dài buffer và giải phóng bộ nhớ; đã quan sát cả trạng thái locked của Child và unlocked của Parent/Child bằng API thật. **11 kiểm thử session/helper/TLS đạt** (34,42 giây). Sửa thêm phân biệt lỗi IPC PermissionError để helper cũ thoát sau service crash; kiểm tra expiry trước khi nhận xác nhận khóa đến muộn (**4 kiểm thử coordinator đạt**, 1,55 giây). Log helper giờ được cấu hình khi chạy cả bản frozen.


## 2026-12-07 — TV2: xóa dữ liệu/cài lại và sửa SafeSearch theo browser

- Backend login commit AuthSession trước khi gửi cookie. Test dùng kết nối DB độc lập tại set_cookie để bắt race; 9 kiểm thử auth/live TLS đạt (48,15s).
- DELETE_ALL_DATA đã ACK (0,768s), bảng local trống và DPAPI credential bị xóa; gỡ khôi phục DNS, cài/enroll lại cùng device ID. Script lab đóng SQLite thật trước rename, checkpoint từng giai đoạn và cleanup task vắng mặt là no-op.
- CLI enroll cũng đóng SQLite trước khi reset dữ liệu đã xóa. Refresh mơ hồ luôn yêu cầu code Parent mới; không xóa marker dựa trên snapshot DB server.
- Full regression hiện tại: **245 passed, 0 skipped**, 122,33s, 9 cảnh báo deprecation. Log đã lưu tại `docs/evidence/TV2-regression-2026-12-07.txt`.
- Probe Child/Parent thật: không stop service/ghi config/chiếm cổng DNS; helper bị kill được tạo lại; app Parent được giữ nguyên. DNS thủ công, DoH, DoT và IP trực tiếp có TLS xác minh đi vòng được DNS proxy; xem `TV2-bypass-2026-12-07.json`.
- Edge từng báo NXDOMAIN dù nslookup có alias SafeSearch. Sửa proxy trả CNAME kèm địa chỉ đích A/AAAA, cache riêng lookup đích và không fallback Google thường nếu đích forced lỗi. Đang nghiệm thu lại browser và đo 30 mẫu trên binary mới.
- Reboot Windows `/r` từng kẹt trước sign-in, ACPI không phản hồi. Cold start phục hồi và service autostart Session 0/helper đúng Child đã được quan sát riêng. Không coi đây là reboot hoàn toàn tự động thành công.


- Bản cuối SHA-256 `14bb0f3dbacab8087978e3476a4c1e5d85b4b4901337ca4a5931fb12eced5a2c`: Windows stub + A/AAAA qua UDP/TCP hai family đạt; Edge hiện **Filtering on** có khóa, không đăng nhập Google hay bypass cảnh báo chứng chỉ. Đủ 30 mẫu policy max **4,605s**, command max **3,251s**, native lock **3,620s**. ZIP 56.353.880 byte đã đối chiếu CRC và manifest từng file, không kèm secret.
- Chiến dịch mở rộng lần đầu chưa lấy mẫu vì refresh mơ hồ; preflight cấp mã Parent mới cho cùng thiết bị. Probe TLS xác nhận IPv4-only backend khiến `localhost` từ chối `::1` khoảng 2s trước fallback; backend lab nay bind cả hai loopback. Lượt sau bị hủy khi helper quá hạn và bị supervisor thay trong giai đoạn khởi động; service không crash. Thêm warm-up ghi rõ quá trình ổn định trước 30 mẫu, không đổi tiêu chí một giờ hoặc ngưỡng sai số.
- Lượt hiện tại đã đủ 30 mẫu idle/loaded, đang đo một giờ với NIC mất 10 phút và API mất 10 phút. Phép đo cộng tổng machine usage xuyên ngày để không sai khi qua nửa đêm. Chưa ghi pass trước khi đủ 3600s và đối chiếu backlog UUID.

## 2026-12-08 — TV2: điều tra ổn định và bổ sung fallback có xác nhận

- Đối chiếu kết quả runtime mới nhất: chiến dịch mở rộng đã **thất bại** ở warm-up service/helper 120s, chưa đạt usage một giờ/M5. Các dòng "đang đo" phía trên là trạng thái cũ, không phải kết quả hoàn tất.
- Probe Qt trên VM xác nhận IPC chạy thread nền. Stack/log cũ chưa xác nhận nguyên nhân gốc; có WaitNamedPipe 121, TLS timeout/RemoteDisconnected và helper replacement.
- Bổ sung timing từng chặng, telemetry age/PID và probe 5 phút; bắt exception bất ngờ để poll Qt không kẹt single-flight flag. Không đổi freshness 5s hoặc sai số usage.
- Thêm fallback monotonic 2s, guard LocalSystem/Child SID/session/standard account, quan sát DISCONNECTED trước ACK `SESSION_DISCONNECTED`, expiry và crash recovery. GET command history Parent trả result_code; envelope create/poll giữ nguyên. Ca native fallback đã được thêm vào final checks nhưng **chưa chạy**.
- Snapshot hồi quy đầu đạt 256 tests. Sau sửa hợp đồng API, lượt focused cuối đạt **35 passed, 0 skipped** (40,67s), gồm live HTTPS/WSS; một lượt full suite bị GuestControl read timeout nên không ghi pass. Log tại `docs/evidence/TV2-focused-regression-2026-12-08.txt`.
- VM đã bật nhưng chưa có interactive user; GuestControl không được quyền chạy task SYSTEM. Cần người dùng đăng nhập và chạy setup nâng quyền để tiếp tục trace/build/nghiệm thu. Chưa có binary/release mới được nghiệm thu, chưa chốt ADR hay M3–M6 cuối.
- Chi tiết và lệnh tái lập: [TV2 stability audit](../evidence/TV2-stability-audit-2026-12-08.md).
- Build candidate riêng tại `runtime/releases/OGK-TV2-Candidate-2026-12-08.zip` (54.775.891 byte), CRC/manifest và SHA-256 sau copy khớp. Candidate chưa được cài/nghiệm thu native; ZIP 07/12 giữ nguyên. [Metadata/source hashes](../evidence/TV2-candidate-build-2026-12-08.json).
- Sau thao tác người dùng, đã xác nhận Child console Session 2 active, ogklab Session 1 disconnected. Lượt stability 08:19 đã timeout trước khi Child vào lúc 08:28; kèm 9 lỗi `ReenrollmentRequired`, chưa vào pha đo. [Báo cáo thô](../evidence/TV2-stability-wait-failure-2026-12-08.json). Binary do người dùng build/cài có SHA-256 `2e0d4fda618c01b6b3387b1496ff3b04364ba2d2661a16be69e2f752ef0e2457`; không phải hash candidate đã build trước đó.
- Bổ sung preflight lab dùng mã Parent mới khi service đã dừng, xác nhận cùng device/checkpoint và giữ nguyên usage/event/request rows; không replay refresh mơ hồ, không tự phục hồi device đã deleted. Test bảo toàn dữ liệu đạt 1/1 trên host (pure Python). Chỉ cần chạy lại setup `-StabilityOnly`, không cần build lại agent cho thay đổi harness này; GuestControl vẫn bị từ chối khởi chạy task SYSTEM nên đã yêu cầu người dùng chạy bước nâng quyền.
- Lượt stability mới trên binary `2e0d4f...` **đạt 300,318s**, cùng service/helper PID, max telemetry age **148ms**, đủ timing stages; preflight giữ đúng device và rows. [Raw baseline](../evidence/TV2-stability-baseline-2026-12-08.json). CPU service+helper 24,86% một core, enforcement p50 265,025ms/p95 373,213ms; helper collect p95 1,719ms, IPC p95 11,767ms. Trace có 6 TimeoutError mạng trong khoảng thu log (gồm startup), không gọi là HTTPS hoàn toàn không lỗi.
- Probe read-only xác nhận mỗi scan đọc 67.882.352 byte/19 process, riêng hash mất 215,7–258,7ms. Thêm cache discovery 5s có key process identity + metadata và bound 512; executor native vẫn rehash/revalidate trước kill. Probe lặp có cache chỉ khoảng 1ms sau lần đọc đầu, chưa suy ra CPU của binary mới. [Profile](../evidence/TV2-enforcement-hash-profile-2026-12-08.json).
- Thêm trace HTTPS connect/send/headers/body và route label tĩnh, loại bỏ ID/query/exception message khỏi log. Hồi quy cache/pinning/refresh/coordinator/live TLS đạt **37 passed** (54,66s); [log](../evidence/TV2-cache-tls-regression-2026-12-08.txt). Binary tối ưu còn chờ build/cài và nghiệm thu.
- Bộ chạy `-Rebuild -CampaignOnly` đã chuẩn bị để nối tiếp stability, 30 mẫu latency, một giờ/M5 và final native checks qua một task SYSTEM local; host watcher dùng `-Campaign campaign`. Chưa đánh dấu các pha đó đã chạy chỉ từ việc có script.
- Người dùng thực tế chạy `-Rebuild -StabilityOnly` lúc 09:08; transcript kết thúc 09:08:59, cảnh báo chờ stop service là tạm thời. Binary mới `e28e8a1162e0cf5c38e6cd998df906ece9f106c2ef71e6cf9cc2e0909118ad0e` đạt **300,357s**, giữ PID, max telemetry age **275ms**, CPU service+helper **7,42% một core**. Enforcement trong phần log còn giữ: p50 **24,326ms**, p95 **176,031ms**; helper IPC p95 **10,594ms**. [Raw result](../evidence/TV2-stability-cache-2026-12-08.json). Đây vẫn là lượt ngắn có trace, không thay M4/M5/usage một giờ; một số stage chỉ còn 123–124 mẫu do log xoay vòng.
- Bổ sung collector đọc theo file identity qua log rotation, báo trace bị thiếu; test 2/2 đạt. Harness kế tiếp kiểm tra thêm tuổi status snapshot và xuất lỗi HTTPS theo phase/route tĩnh. Chỉ thay harness, binary vừa đo giữ nguyên. Lệnh giai đoạn tiếp theo là `-CampaignOnly` (không cần build lại); chưa khởi chạy campaign nếu mới thấy file stability completed.
- Campaign tiếp theo trên `e28e8a...` đã qua stability/30 latency nhưng **thất bại** trong pha mất NIC với `Missing service telemetry`; usage cuối 577,315s/535s, helper thay nhiều lần, service PID giữ nguyên. API outage chưa chạy, NIC đã được watcher phục hồi. [Campaign](../evidence/TV2-campaign-before-wts-fix-2026-12-08.json), [extended](../evidence/TV2-extended-before-wts-fix-2026-12-08.json).
- Trace WTS service.session tới 9,503s; đối chiếu pywin32 b312 thấy các WTS wrapper không nhả GIL. Source mới dùng WinDLL, console fast path cho helper đã xác thực và lock-state probe nền; unknown/secure desktop không tạo ACK khóa giả. Native ABI/ownership smoke và 30 test tập trung qua. Bản sửa chưa build/cài/nghiệm thu; không kết luận sự cố đã hết.
- Full suite báo 278 passed nhưng tiến trình lỗi `0xC0000409` sau tổng kết, nên chưa ghi nhận lượt full pass. Chạy tách: core/server 256 passed và tray state 18 passed, exit 0; đang kiểm tra riêng request queue/Qt teardown.
- Đã tái hiện lỗi teardown trong request queue riêng. Sửa fixture Qt giữ QApplication tới cuối session và hủy native dialog trước application. Nhóm Qt 23 passed/exit 0; chạy lại **toàn bộ 278 passed, 9 warnings, 115,17s, exit 0**. [Log](../evidence/TV2-wts-regression-2026-12-08.txt). Bản WTS vẫn cần build/cài và chạy lại campaign native, không dùng số test thay bằng chứng một giờ/fallback.
- Setup thực tế tiếp theo dùng `-Rebuild -StabilityOnly`, kết thúc 16:02:22 giờ VM; cảnh báo chờ stop service là tạm thời, service đã RUNNING lại. Binary WTS mới `d165b48dfa381b5a632f4a3dbc6ed27df466e88cd04731fda844b0009ce9f71f` đã cài. Probe timeout ở chờ Child/readiness 300s, chưa vào đo; kiểm tra phiên thấy ogklab console active, Child disconnected. [Raw result](../evidence/TV2-wts-child-readiness-timeout-2026-12-08.json). Đã phục hồi cấu hình trace; bước tiếp theo chỉ cần `-CampaignOnly`, sau đó chuyển Child ngay khi setup trả dấu nhắc.
- Người dùng chạy lại `-StabilityOnly` lúc 16:19, Child console active. [Probe trên binary WTS](../evidence/TV2-stability-wts-2026-12-08.json) **đạt 300,948s**, giữ PID service/helper 1636/3516, max effective telemetry age **1016,04ms**, CPU hai process **7,77% một core**, trace_complete và đủ stage; cấu hình trace phục hồi. Log có 10 TimeoutError ở sync, nên không gọi là HTTPS hết lỗi. Đây chỉ là phép đo ngắn; campaign một giờ/hai outage/native chưa chạy trên binary này.
- Campaign thật tiếp theo bắt đầu 16:29:47 trên `d165b48...`, qua stability (CPU 7,66%, max effective telemetry age 1145,23ms) và 30 latency. [Kết quả](../evidence/TV2-campaign-wts-failure-2026-12-08.json) **thất bại** trong extended với Missing service telemetry; [bản ghi cuối](../evidence/TV2-extended-wts-failure-2026-12-08.json) 273,655s/264s, service 7468 giữ nguyên, helper đã thay. NIC được khôi phục. Log có refresh HTTPS timeout rồi ReenrollmentRequired; bản sửa WTS chưa giải quyết hết sự cố, không đạt usage/M5/native.
- Chụp stack helper riêng bằng quyền Child trong một NIC diagnostic 3 phút chưa xác định được chặng làm service mất status; đã xác nhận NIC on sau thử. Chuẩn bị profiler SYSTEM cho đúng service/helper/backend, có trigger status age/telemetry age và timestamp, không thu locals. Cần chạy `-ProfileOnly` nâng quyền để lấy stack service lúc chặn; chưa sửa thêm runtime dựa trên suy đoán.
- Người dùng đã chạy đúng `-ProfileOnly`, trở lại Child. Thu **19 snapshot**: service 7468 giữ nguyên, helper lần lượt 11624/800/7228/3520/7656; status wall age tới **18,359s**. NIC diagnostic **605,029s**, đã bật lại. Lượt này không là M5: API vốn offline sau refresh mơ hồ, profiler có overhead chưa đo riêng. [Findings](../evidence/TV2-clock-and-profile-findings-2026-12-08.md), [JSON/raw clocks](../evidence/TV2-system-profile-2026-12-08.json), [stacks](../evidence/TV2-system-profile-stacks-2026-12-08.txt).
- Probe thời gian độc lập xác nhận VM có UTC/QPC lệch lớn. Baseline sau khi NIC bật và profiler dừng: host QPC/UTC **60,117s/60,116s**, VM **60,148s/65,497s**; API UTC native xác nhận cùng hiện tượng. Thêm `scripts/tv2_clock_probe.py` chỉ đọc, có native smoke host/VM. Chưa xác định tác nhân/sole root cause; cần đối chứng trên Windows lab/VM được hỗ trợ trước khi chạy lại campaign dài. Không nới freshness hoặc sai số để lấy pass, không thay bảo mật host.
