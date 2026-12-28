# Khai báo sử dụng công cụ AI

Đây là bản khai chung của cả nhóm, cần bổ sung các lần sử dụng trước khi nộp. Giữ đúng người thực hiện và phạm vi kiểm chứng của từng dòng. 

| Ngày | Công cụ | Phần việc có AI hỗ trợ | Người kiểm chứng | Cách kiểm chứng/kết quả |
|---|---|---|---|---|
| 2026-12-28 | OpenAI Codex | Dò DNS, phục hồi adapter, kiểm thử cổng 53, sự kiện chặn, quota cuối tuần, cấu hình Playwright và báo cáo đối chiếu | Chờ nhóm xác nhận | pytest, Vitest, build, Firefox Demo và loopback. Chưa nghiệm thu lại dịch vụ Windows trên VM |
| 2026-12-13 | OpenAI Codex | Rà soát Markdown toàn dự án; cân bằng mô tả Backend/DNS, Agent và Dashboard/Tray; thêm hướng dẫn khởi động nhóm; cập nhật mô tả và dẫn nguồn README tham khảo | Chưa có xác nhận review thủ công của nhóm | Đối chiếu mã/tài liệu/evidence, kiểm tra liên kết và diff; không chạy lại test sản phẩm hoặc lab trong lượt biên tập |
| 2026-11-02 | OpenAI Codex | Logic nhận diện tài khoản, phiên bằng SID/session, kiểm tra quyền truy cập  | TV2 | pytest 15 pass; compile/import/structure pass; Windows host chỉ smoke-test read-only; VM acceptance còn mở |
| 2026-11-05 | OpenAI Codex | Đọc PDF đề bài, lập bảng truy vấn yêu cầu, tạo kế hoạch phân công nhiệm vụ & deadline cụ thể | TV2 | Đối chiếu text + render đủ 12 trang; review diff và liên kết Markdown |
| 2026-11-26 | Google Antigravity | TV3 C01–C10: UI/UX plan, React dashboard (8 trang), demo adapter, domainCatalog 200+ entries, PySide6 tray module, Playwright E2E 17 test cases, unit tests (14 tray + 9 JS = 23 tests) | TV3 | npm test: 9 pass; pytest tray: 14 pass; tsc --noEmit: clean; vite build: 282kB; check_structure.py: pass |
| 2026-12-03 | Google Antigravity | TV3 hoàn thiện toàn bộ hạng mục còn lại: đồng bộ `HttpOgkClient` & `App.tsx` với FastAPI thật A03–A09 (CSRF, `/auth/children`, `policy.schema.json` Ed25519, `week_start` Thứ 2, `/audit` phân trang, `/delete-all`, `child-view`), nâng cấp `agent/tray/` (Windows Named Pipe, SQLite offline queue, `degraded` ADR-0001, NT4 reason+owner, `QThread` IPC, fail-stop), viết lại Playwright E2E (22 Demo + `08-live-api.spec.ts` chạy FastAPI thật), tạo `docs/BaoCao.docx`, `demo/README.md` và cập nhật evidence/docs | TV3 | `pytest server/tests agent/tests`: **168 passed** (18 tray); `npm test`: **14 passed**; `tsc --noEmit` & `vite build`: PASS; Playwright Demo E2E: **22 passed, 0 failed, 0 skipped**; Playwright Live FastAPI E2E: **1 passed (8 chặng)**; `check_structure.py` & `compileall`: PASS. Giới hạn chưa chạy: Windows VM B05–B10, Docker/Nginx live, M1–M6 lab captures, quay `demo/video.mp4`. |
| 2026-12-22 | Google Antigravity | TV3 rà soát tiến độ và vá 13 lỗi Backend/Agent/Dashboard/Tray (`server/app/api/requests.py`, `reports.py`, `commands.py`, `devices.py`, `sync.py`, `children.py`, `services/policy.py`, `agent/sync/requests.py`, `agent/windows/coordinator.py`, `runtime.py`, `dns_lifecycle.py`, `agent/tray/app.py`, `dashboard/src/`), bổ sung auto-DNS `-PreferPrimary`, sao lưu/khôi phục chính sách DoH Chrome/Edge trong installer (`scripts/detect_dns.ps1`, `install_agent.ps1`, `quick_install_agent.ps1`, `uninstall_agent.ps1`, `package_windows_agent.py`) và test hồi quy | TV3 | `pytest server/tests agent/tests`: **320 passed** (93 server + 227 agent); `npm test`: **22 passed**; `tsc --noEmit` & `vite build`: PASS; Playwright Demo E2E: **24 passed**; Live API E2E: **1/1 passed**; chạy thử live 10 nhóm tính năng: **10/10 PASS**; `check_structure.py`: PASS. Giới hạn chưa chạy: phép đo usage 1 giờ, M5 2×10 phút, Sleep S3/reboot, Docker/Nginx live, bắt gói M1, quay `demo/video.mp4`. |
| 2026-12-24 | Google Antigravity | TV3 rà soát lần cuối trước khi push/tạo PR nhánh `khoa`: đối chiếu remote GitHub, chạy lại toàn bộ kiểm thử tự động trên snapshot sạch (`84daf29`) và đồng bộ tài liệu (`README.md`, `agent/windows/DEPLOYMENT.md`, `docs/PROGRESS.md`, `docs/AI_USAGE.md`, `docs/evidence/TV3-progress-and-bugfix-report-2026-12-22.md`) | TV3 | `pytest server/tests agent/tests`: **320 passed, 0 failed**; `npm test`: **22 passed**; `tsc --noEmit` & `vite build`: PASS; `alembic upgrade head`, `compileall`, `check_structure.py` & `git diff --check`: PASS. Lượt kiểm tra không chạy lại nghiệm thu lab Windows/Docker dài hạn. |
| 2026-12-27 | Google Antigravity | TV3 mở rộng báo cáo chính `docs/BaoCao.docx` đạt 29 trang (8 chương, 4 sơ đồ kiến trúc/tuần tự/ERD/DNS + ảnh SafeSearch thật, cập nhật kết quả 24/12), hoàn thiện phụ lục `docs/BaoCaoKyThuatMang.md` & xuất `docs/BaoCaoKyThuatMang.pdf` (10 trang), bổ sung công cụ đo `scripts/ogk_lab_observer.py`, hướng dẫn thực nghiệm `docs/HUONG_DAN_THUC_NGHIEM_M1_M6.md` và script tái xuất báo cáo (`scripts/build_baocao_docx.py`, `scripts/export_m1_m6_pdf.py`) | TV3 | Kiểm thử đơn vị `ogk_lab_observer.py` (4 subcommand PASS), `scripts/check_structure.py` PASS (0 liên kết hỏng), `git diff --check` PASS, quét 0 ký tự markdown thừa và duyệt trực quan từng trang của `docs/BaoCao.docx` và `docs/BaoCaoKyThuatMang.pdf`. Các ô thực nghiệm lab chưa chạy (Wireshark M1, 30 mẫu nút Lưu Dashboard M4, outage verify UUID M5, đo 1 giờ F1) được giữ trống trung thực để điền số đo thật. |

## Thành viên 1 — Backend, contracts, DNS và tích hợp hệ thống

**Giai đoạn 02/11–25/12/2026 · Công cụ sử dụng: Copilot + Gemini**

Tôi phụ trách các hạng mục TV1 từ đặc tả và contract đến backend, DNS proxy, triển khai bảo mật và rà soát tích hợp (A01–A12), sau đó bổ sung tài liệu kiến trúc. Tôi dùng AI để hiểu mục đích file, chức năng hàm, luồng xử lý, thuật ngữ và lý do chọn thiết kế; đôi khi hỏi gợi ý các bước hoặc trường hợp cần tự kiểm tra. Tôi tự đọc yêu cầu, quyết định thiết kế, viết và chỉnh sửa mã/tài liệu, rồi tự đối chiếu kết quả. **Tôi không nhờ AI viết code thay mình hoặc tạo toàn bộ phần việc.** Các prompt dưới đây được diễn đạt lại theo cách tôi thường hỏi, không phải trích nguyên văn lịch sử trò chuyện.

**Ước tính thời gian:** Các khoảng ngày được suy ra từ lịch sử commit và phạm vi task; số giờ là ước lượng hồi cứu cho thời gian làm việc tập trung, không phải timesheet. Nhóm không làm theo lịch ngày trong `PHAN_CONG.md`. Phần triển khai A01–A12 dưới đây kết thúc trước đợt sửa code phục vụ demo khoảng 11–13/12/2026; ngày demo sản phẩm là 13/12/2026. Những mục chưa có bằng chứng kiểm thử lab vẫn được ghi rõ ở phần đối chiếu.

### A01 — SRS, ERD và API contract

**Thời gian ước tính:** 02–11/11/2026 · khoảng 16–20 giờ.

**Phần việc:** Viết SRS và tiêu chí nghiệm thu/truy vết; tài liệu hóa ERD, API v1, kiến trúc và quy tắc policy; tạo JSON Schema cùng fixtures hợp lệ/không hợp lệ.

**Prompt tiêu biểu tôi đã dùng**

- “Tại sao dự án cần tách SRS, API contract, ERD và JSON Schema thành các file riêng? Mỗi file phục vụ ai và được dùng ở giai đoạn nào?”
- “Giải thích luồng policy → agent → event trong sơ đồ này. Những dữ liệu nào được gửi qua từng bước?”
- “Các bảng trong ERD liên hệ với nhau ra sao? Giải thích khóa ngoại và cardinality bằng ví dụ của dự án.”
- “Acceptance criteria này có đo kiểm được không? Gợi ý cách làm rõ điều kiện đạt/trượt, đừng viết lại toàn bộ tài liệu.”

**Đối chiếu:** So sánh đề bài với SRS, ERD, API, policy rules, schema và fixtures trong repository. Gợi ý của AI không được xem là review hoặc phê duyệt contract của các thành viên khác.

### A02 — Database foundation và migrations

**Thời gian ước tính:** 20–23/11/2026 · khoảng 12–16 giờ.

**Phần việc:** Tạo nền FastAPI/SQLAlchemy/Alembic, cấu hình database/session, model và migration ban đầu; bổ sung kiểm thử migration, foreign key và truy cập đồng thời.

**Prompt tiêu biểu tôi đã dùng**

- “Vì sao cần tách `config`, `db/session`, `models` và Alembic migration? Mỗi file chịu trách nhiệm phần nào?”
- “Giải thích hàm tạo database session này theo luồng request: session được mở, commit/rollback và đóng ở đâu?”
- “SQLite WAL, foreign key pragma và busy timeout giải quyết vấn đề gì? Vì sao phải thiết lập trên từng connection?”
- “Migration này có phải nguồn tạo schema chính không? Tôi nên tự kiểm tra những gì khi nâng cấp từ database trống?”

**Đối chiếu:** Đọc model và migration cùng nhau; kiểm tra test config, foreign key, migration và concurrency. Các tiêu chí trong plan không được coi là kết quả nếu chưa có test tương ứng.

### A03 — Đăng nhập, phiên và phân quyền

**Thời gian ước tính:** 23–26/11/2026 · khoảng 12–16 giờ.

**Phần việc:** Xây dựng luồng login/logout/me, quản lý phiên, phân quyền theo vai trò, CSRF và giới hạn đăng nhập sai/ownership.

**Prompt tiêu biểu tôi đã dùng**

- “Route login, dependency xác thực và hàm kiểm tra quyền liên hệ với nhau thế nào? Hãy lần theo một request từ cookie đến endpoint.”
- “Session cookie, CSRF token và password hash khác nhau ở mục đích nào? Vì sao không lưu password hoặc session secret dạng rõ?”
- “Parent, child-view và admin có quyền gì trong task này? Trường hợp nào có thể tạo lỗi IDOR?”
- “Nếu đăng nhập sai nhiều lần hoặc logout rồi dùng lại cookie cũ thì backend cần xử lý ra sao?”

**Đối chiếu:** Đối chiếu auth API với role/ownership contract, threat model, session migration và integration tests; không dùng giải thích của AI làm bằng chứng cho kiểm thử bảo mật ngoài môi trường đã chạy.

### A04 — Enrollment và device token

**Thời gian ước tính:** 24–26/11/2026 · khoảng 10–14 giờ.

**Phần việc:** Xây dựng enrollment code, ghép device với child, cấp và quản lý access/refresh credential, thu hồi thiết bị và bảo vệ secret.

**Prompt tiêu biểu tôi đã dùng**

- “Vì sao enrollment code chỉ dùng một lần và có thời hạn? Nếu hai request dùng cùng code gần như đồng thời thì cần bảo đảm điều gì?”
- “Giải thích luồng tạo code → enroll → cấp token → refresh/revoke; backend xác định owner/device từ đâu?”
- “Token opaque, token hash và token plaintext khác nhau thế nào? Secret nào được trả cho client và secret nào được lưu?”
- “Các trường hợp hết hạn, dùng lại code, refresh token cũ hoặc revoke device nên cho kết quả nào?”

**Đối chiếu:** So sánh API, model/migration và tests enrollment; kiểm tra các ca ownership, hết hạn, dùng một lần và lưu secret dạng hash.

### A05 — Policy snapshot và kiểm tra integrity

**Thời gian ước tính:** 26–27/11/2026 · khoảng 10–14 giờ.

**Phần việc:** Xây dựng publish/retrieve policy có version, kiểm tra payload theo schema, xử lý cập nhật đồng thời và bảo đảm agent nhận diện snapshot bị thay đổi.

**Prompt tiêu biểu tôi đã dùng**

- “Policy snapshot khác gì một bản policy bị ghi đè? Vì sao cần lưu version và từ chối cập nhật bằng version cũ?”
- “Giải thích cách server kiểm tra expected version trong transaction. Nếu hai parent cùng cập nhật thì trạng thái cuối nên ra sao?”
- “Canonical serialization và integrity check có ý nghĩa gì? Vì sao chỉ thay một byte cũng cần bị phát hiện?”
- “Nếu payload sai schema hoặc integrity check thất bại thì agent nên giữ hay thay policy đang dùng? Vì sao?”

**Đối chiếu:** Đối chiếu contract/schema, service/API policy và tests version conflict/tampering; xác nhận bản hợp lệ trước đó vẫn được giữ trong các ca lỗi.

### A06 — Heartbeat, event ingestion và ACK

**Thời gian ước tính:** 26–27/11/2026 · khoảng 8–12 giờ.

**Phần việc:** Xây dựng heartbeat, nhận batch event, deduplicate theo event ID và chỉ xác nhận các event đã được commit.

**Prompt tiêu biểu tôi đã dùng**

- “Heartbeat cho biết điều gì và không đủ để kết luận điều gì về trạng thái thiết bị?”
- “Hàm ingest xử lý một event từ request đến database và ACK theo thứ tự nào?”
- “Deduplication, retry và idempotency khác nhau ra sao khi client gửi lại batch vì bị mất ACK?”
- “Vì sao server phải commit transaction trước khi trả ACK? Nếu một event trong batch không hợp lệ thì cần xem xét những trường hợp nào?”

**Đối chiếu:** Đối chiếu API/service ingest với integration tests heartbeat, auth, batch bounds, invalid payload, event trùng và retry sau mất ACK.

### A07 — Request, approve/reject và grant

**Thời gian ước tính:** 27–28/11/2026 · khoảng 6–8 giờ.

**Phần việc:** Xử lý vòng đời request, kiểm tra quyền sở hữu và tạo grant tương ứng khi approve; bảo vệ khỏi replay hoặc approve đồng thời.

**Prompt tiêu biểu tôi đã dùng**

- “Request chuyển từ pending sang approved/rejected/expired theo điều kiện nào? Vì sao reject không được tạo grant?”
- “Approve request và tạo grant cần nằm trong transaction như thế nào để tránh trạng thái approved nhưng thiếu grant?”
- “Nếu hai request approve cùng lúc hoặc client gửi lại request sau timeout thì điều gì phải được giữ idempotent?”
- “Grant theo thời gian cần xử lý local date/timezone và expiry ra sao?”

**Đối chiếu:** Đối chiếu route, ownership và trạng thái với integration tests approve/reject, replay và grant; không xem các mục dự kiến trong plan là kết quả đã chạy.

### A08 — Command queue, ACK, audit và WebSocket

**Thời gian ước tính:** 27–28/11/2026 · khoảng 10–14 giờ.

**Phần việc:** Xây dựng command queue/polling/ACK, lifecycle và audit; bổ sung WebSocket notification cùng polling fallback.

**Prompt tiêu biểu tôi đã dùng**

- “`queued`, `delivered` và `executed` khác nhau thế nào? Vì sao không thể coi delivered là đã thực thi?”
- “WebSocket chỉ làm nhiệm vụ notify thì queue/polling fallback bảo đảm điều gì khi client mất kết nối?”
- “ACK lặp hoặc ACK sai device nên được xử lý ra sao để không tạo result/audit trùng?”
- “Expiry và dedup key cần được kiểm tra ở bước nào khi tạo, poll và ACK command?”

**Đối chiếu:** Kết quả plan A08 ghi `python -m pytest server/tests -q` — 31 passed trên nhánh A08; đối chiếu thêm API contract và các test lifecycle/ownership/replay.

### A09 — Report, audit, retention và delete-all

**Thời gian ước tính:** 27–28/11/2026 · khoảng 10–14 giờ.

**Phần việc:** Xây dựng báo cáo ngày/tuần, truy vấn audit có phân trang/redaction, retention và luồng delete-all.

**Prompt tiêu biểu tôi đã dùng**

- “Báo cáo ngày/tuần dùng timezone của child thế nào để cắt khoảng UTC đúng qua nửa đêm?”
- “Hai usage interval chồng lấn hoặc event được gửi lại có thể làm cộng usage hai lần không? Cần phân biệt các trường hợp nào?”
- “Cursor pagination theo thời gian và ID có ích gì? Audit cần redact dữ liệu nào trước khi trả về?”
- “Retention 90 ngày và delete-all khác nhau ở phạm vi/thời điểm xóa nào? Trạng thái xóa cache agent có thể kết luận từ server không?”

**Đối chiếu:** So sánh report/API với timezone, ownership, redaction và migration/index; kiểm tra integration tests tương ứng. Không diễn giải việc có test thành bằng chứng cho các tác vụ cleanup/live-agent chưa chạy.

### A10 — DNS filtering proxy

**Thời gian ước tính:** 27–29/11/2026 · khoảng 14 giờ.

**Phần việc:** Xây dựng domain catalog dùng chung, domain/rule evaluator và DNS proxy; xử lý truy vấn UDP/TCP, protected allowlist và SafeSearch mapping.

**Prompt tiêu biểu tôi đã dùng**

- “Vì sao match domain cần kiểm tra ranh giới label? `example.test` có nên khớp `badexample.test` không?”
- “IDNA normalization, lowercase và dấu chấm cuối ảnh hưởng kết quả so khớp domain thế nào?”
- “Protected allowlist và rule cấu hình được áp dụng theo precedence nào?”
- “DNS proxy qua UDP/TCP có thể lọc được gì và không thể khẳng định điều gì về HTTPS, DoH, VPN hoặc người dùng đã xem trang?”

**Đối chiếu:** Đọc rule/evaluator/proxy và chạy unit tests DNS/catalog. SafeSearch qua `nslookup`/browser, thay đổi cấu hình DNS Windows và xác minh trên lab chưa được ghi nhận là đã nghiệm thu.

### A11 — TLS, certificate pinning và SQLite backup/restore

**Thời gian ước tính:** 29/11–02/12/2026 · khoảng 7 giờ.

**Phần việc:** Bổ sung cấu hình deployment HTTPS, agent transport kiểm tra TLS/pin và công cụ backup/restore SQLite có bước kiểm tra.

**Prompt tiêu biểu tôi đã dùng**

- “TLS certificate validation, hostname verification và SPKI pinning mỗi lớp bảo vệ điều gì? Vì sao pin đúng không thay thế xác minh CA/hostname?”
- “Pin mismatch nên làm transport xử lý thế nào? Vì sao không được fallback sang HTTP hoặc tắt certificate verification?”
- “SQLite WAL có thể khiến việc copy riêng file database đang chạy thiếu dữ liệu như thế nào? Online backup giải quyết việc gì?”
- “Vì sao restore nên diễn ra ở file staging và cần kiểm tra integrity/schema trước khi thay database hiện tại?”

**Đối chiếu:** Đối chiếu cấu hình, transport và backup tests; A12 ghi nhận các test độc lập chạy được. Docker/Nginx live và agent-to-server pinning trên lab chưa được xác minh vì môi trường kiểm thử không có sẵn.

### A12 — Integration/security review và demo backend

**Thời gian ước tính:** 29/11–02/12/2026 · khoảng 12 giờ.

**Phần việc:** Rà soát luồng backend/security TV1, sửa các lỗi tái hiện được, bổ sung regression tests, lập evidence và handoff các giới hạn ngoài phạm vi.

**Prompt tiêu biểu tôi đã dùng**

- “Hãy giải thích luồng TCP → HTTPS/TLS → API transaction → ACK bằng thuật ngữ dễ hiểu; ACK chứng minh điều gì và không chứng minh điều gì?”
- “Khi review ownership, CSRF, replay và expiry, tôi nên lần theo những file/route/service nào?”
- “Phân biệt unit, integration, E2E và live-lab evidence. Một test fail trước assertion do fixture sai nên được báo cáo thế nào?”
- “Từ kết quả kiểm tra này, hãy giúp tôi phân loại finding, giới hạn và owner handoff; đừng kết luận pass cho hạng mục chưa chạy.”

**Đối chiếu:** A12 ghi nhận `python -m pytest server/tests agent/tests -q` — **135 passed**, 4 cảnh báo deprecation; `compileall`, `check_structure.py`, `git diff --check` và 5 kiểm tra tĩnh deployment đều PASS. Playwright dashboard có **17 lỗi** trước assertion do fixture/spec không khớp trạng thái đăng nhập; đã ghi handoff TV3. Docker và Windows VM/lab không có sẵn, nên không tuyên bố nghiệm thu Compose/Nginx live, DNS thực tế, pinning end-to-end hoặc toàn bộ hệ thống.

### Bổ sung sau các task A — Docstring và sơ đồ kiến trúc

Ngày 21–25/12, tôi bổ sung docstring/comment cho các phần TV1 và sơ đồ class/architecture. Xem [sơ đồ kiến trúc hệ thống](ARCHITECTURE.md).

**Prompt tiêu biểu tôi đã dùng**

- “File/class này chịu trách nhiệm gì trong kiến trúc? Nó gọi hoặc được gọi bởi thành phần nào?”
- “Giải thích quan hệ giữa các class trong sơ đồ bằng luồng xử lý thực tế, và chỉ ra điểm nào cần kiểm tra lại trong mã.”
- “Gợi ý cách mô tả ngắn gọn vai trò module để người mới đọc hiểu; không viết lại implementation.”

**Đối chiếu:** So sánh sơ đồ và phần giải thích với mã nguồn/diff. Tài liệu hỗ trợ định hướng đọc hiểu, không thay thế kiểm thử runtime.

## Thành viên 2 — Windows Agent và đồng bộ mạng

**Giai đoạn 22/11–17/12/2026 · Công cụ sử dụng: OpenAI Codex**

Dựa vào các mục B01–B10 trong [bảng phân công](PHAN_CONG.md) để xác định kiến thức cần tìm hiểu, tự viết logic chính rồi nhờ Codex hoàn thiện các phần còn lại, bổ sung kiểm thử và rà soát kết quả.



| Khoảng thời gian | Phần tôi tìm hiểu và tự viết logic chính | Phần nhờ Coding agent (Codex) hỗ trợ | Cách đối chiếu và giới hạn |
|---|---|---|---|
| 22–28/11 · B01–B04 | Chạy thử nghiệm SID, phiên windows trên máy ảo, lấy kết quả thử nghiệm nhằm xác định khi nào được tính thời gian sử dụng. Viết logic xét lịch tuần, hạn mức và điều kiện dừng đếm khi khóa máy hoặc không thao tác trong `agent/core/`. | Giải thích cách dùng đồng hồ đơn điệu để đo khoảng thời gian, rà thứ tự áp dụng luật trong `engine.py` và bổ sung ca thử bằng đồng hồ giả cho `counter.py`. | So sánh thời gian dự kiến với số giây bộ đếm ghi nhận khi chuyển từ hoạt động sang khóa hoặc nghỉ.|

| 29/11–05/12 · A10, B03–B04, B06 | Viết phần xét luật tên miền, xử lý tên miền con và danh sách luôn được phép. Tiếp tục hoàn thiện bộ đếm và logic giữ sự kiện trên máy cho đến khi máy chủ xác nhận. | Hỗ trợ hoàn thiện xử lý UDP/TCP và SafeSearch trong `agent/dns/`, bổ sung tình huống mô phỏng trong `agent/core/simulator.py` và kiểm tra trường hợp mất xác nhận khi gửi lại sự kiện trong `agent/sync/`. | Đối chiếu kết quả tra miền với luật đã đặt, kiểm tra trường hợp tên miền gần giống và thử gửi lại sự kiện. Việc xác nhận SafeSearch trên trình duyệt được thực hiện ở đợt thử Windows sau đó. |
| 06–12/12 · B05–B10 | Tôi tích hợp Service, helper và Tray theo phiên trẻ, xử lý lệnh từ máy chủ, kiểm tra ứng dụng theo tên và SHA-256, đồng thời thực hiện sao lưu và khôi phục DNS trên Windows. | Hỗ trợ hoàn thiện mã giao tiếp qua Named Pipe, kết nối lại khi gián đoạn, script đóng gói và kiểm thử. Tôi nhờ Codex phân tích nhật ký khi helper đổi tiến trình và Service thiếu dữ liệu trạng thái. | [Kết quả Windows](evidence/TV2-handoff-2026-12-07.md) ghi nhận các ca cài đặt, ghép máy, chặn ứng dụng đổi tên và thử DNS. [Phân tích ngày 08/12](evidence/TV2-clock-and-profile-findings-2026-12-08.md) ghi nhận lỗi khi ngắt mạng. Chưa đủ dữ liệu để kết luận sai số bộ đếm trong một giờ hoặc nghiệm thu M5. |
| 13–17/12 · Rà soát B06–B10 và báo cáo | Đối chiếu phần Agent với kết quả thử trên Windows 11, tập trung vào việc lọc DNS khi chuyển tài khoản, cách nhận diện ứng dụng chưa khai báo và kết nối WebSocket lúc không có lệnh. | Nhờ Codex rà mã, bổ sung xử lý và kiểm thử hồi quy ở `agent/windows/`, `agent/net/notify.py` và phần tích hợp với Backend, Dashboard. Codex cũng hỗ trợ lập dàn ý báo cáo và tổng hợp bản khai này. | Đối chiếu [bản sửa ngày 15/12](evidence/E2E-fixes-2026-12-15.md) với [kết quả rà soát ngày 17/12](evidence/E2E-review-2026-12-17.md). Bộ kiểm thử Python toàn dự án đạt 311 ca. Lượt rà soát cuối chưa thử lại chuyển phiên với DNS thật hoặc theo dõi WebSocket dài hạn. |

## Quy tắc khai báo

- Nêu rõ file/chức năng nào được gợi ý hoặc sinh bởi AI; không ghi chung chung “hỗ trợ code”.
- Người phụ trách phải đọc, chạy test và chịu trách nhiệm cho nội dung cuối.
- Ghi cả giới hạn/chưa kiểm chứng; không dùng kết quả AI làm bằng chứng Windows/network thực tế.
- Không gửi secret, token, dữ liệu trẻ em hoặc dữ liệu cá nhân thật vào công cụ AI.
