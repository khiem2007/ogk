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

Tôi phụ trách các hạng mục TV1 từ đặc tả và contract đến backend, DNS proxy, triển khai bảo mật và rà soát tích hợp (A01–A12), sau đó bổ sung tài liệu kiến trúc. Tôi dùng AI để hiểu mục đích file, chức năng hàm, luồng xử lý, thuật ngữ và lý do chọn thiết kế; đôi khi hỏi gợi ý các bước hoặc trường hợp cần tự kiểm tra. Tôi tự đọc yêu cầu, quyết định thiết kế, viết và chỉnh sửa mã/tài liệu, rồi tự đối chiếu kết quả. **Tôi không nhờ AI viết code thay mình hoặc tạo toàn bộ phần việc.** Prompt trong các mục A01–A12 được lấy từ phần prompt mẫu của plan tương ứng; đây là ví dụ soạn bổ sung, không phải trích nguyên văn hay xác nhận đã dùng trong lịch sử trò chuyện. Prompt ở mục “Bổ sung sau các task A” được giữ riêng vì thuộc phần docstring/sơ đồ, không nằm trong 12 plan.

**Ước tính thời gian:** Các khoảng ngày được suy ra từ lịch sử commit và phạm vi task; số giờ là ước lượng hồi cứu cho thời gian làm việc tập trung, không phải timesheet. Nhóm không làm theo lịch ngày trong `PHAN_CONG.md`. Phần triển khai A01–A12 dưới đây kết thúc trước đợt sửa code phục vụ demo khoảng 11–13/12/2026; ngày demo sản phẩm là 13/12/2026. Những mục chưa có bằng chứng kiểm thử lab vẫn được ghi rõ ở phần đối chiếu.

### A01 — SRS, ERD và API contract

**Thời gian ước tính:** 02–11/11/2026 · khoảng 16–20 giờ.

**Phần việc:** Viết SRS và tiêu chí nghiệm thu/truy vết; tài liệu hóa ERD, API v1, kiến trúc và quy tắc policy; tạo JSON Schema cùng fixtures hợp lệ/không hợp lệ.

**Prompt mẫu lấy từ `plans/A01_plan.md`**

1. “Trong task A01, SRS, ERD, API contract và JSON Schema khác nhau ở mục đích nào? Dùng
   ví dụ giả lập một phụ huynh, một trẻ và một thiết bị để giải thích từng tài liệu được
   thành phần nào sử dụng.”
2. “Hãy giải thích luồng giả lập `parent tạo policy → server kiểm tra → agent nhận và áp
   dụng → agent gửi event`. Mỗi bước dùng giao thức hoặc dữ liệu gì, và đâu là ranh giới
   giữa HTTP ứng dụng với TCP/TLS?”
3. “Với dữ liệu giả `user_id=U-101`, `child_id=C-202`, `device_id=D-303`, quan hệ ERD
   parent → child → device hoạt động thế nào? Server cần kiểm tra ownership ở bước nào
   trước khi trả dữ liệu?”
4. “Cho một payload policy giả có `version=4` và client gửi `expected_version=3`. Giải
   thích optimistic concurrency hoạt động ra sao, server nên phản hồi thế nào, và vì sao
   không ghi đè snapshot mới hơn?”
5. “JSON Schema Draft 2020-12 kiểm tra payload giả `{event_id: ..., observed_at: ...}`
   như thế nào? Hãy nêu ví dụ trường bắt buộc bị thiếu và giải thích vì sao reject trường
   không được khai báo giúp hai client diễn giải dữ liệu nhất quán.”
6. “Mô tả cách enrollment code giả `ABCD-EFGH` đi từ lúc được tạo đến lúc agent enroll.
   Vì sao code cần hết hạn, chỉ dùng một lần và được gắn với một child cụ thể?”
7. “Nếu agent gửi event giả `EVT-001` nhưng mất phản hồi ACK rồi retry cùng ID, dedup,
   transaction và ACK phối hợp thế nào để server không ghi nhận usage hai lần?”
8. “Cho hai request giả cùng cập nhật policy từ version 4 lên version 5. Hãy mô tả các
   bước transaction và giải thích request thứ hai nhận conflict trong trường hợp nào.”
9. “Trong API giả, parent dùng session cookie còn agent dùng device bearer token. Hai
   credential xác định danh tính và giới hạn quyền khác nhau thế nào? Vì sao server không
   nên tin `device_id` do client gửi trong body?”
10. “Với command giả `CMD-010`, giải thích các trạng thái `queued`, `delivered`,
    `executed`, `failed` và `expired`. Vì sao phản hồi delivered chưa chứng minh lệnh đã
    thực thi trên thiết bị?”
11. “Dùng một event giả chỉ có `start_utc`, `end_utc`, `active_seconds` và `reason_code`
    để giải thích privacy-by-design của A01. Những dữ liệu nào không cần gửi nếu mục tiêu
    chỉ là tổng hợp thời lượng sử dụng?”
12. “Nếu request giả thiếu `request_id` hoặc có timestamp sai định dạng, lỗi nên được
    phát hiện ở schema, API hay database? Giải thích trách nhiệm từng lớp và cách error
    envelope giúp client xử lý lỗi.”

**Đối chiếu:** So sánh đề bài với SRS, ERD, API, policy rules, schema và fixtures trong repository. Gợi ý của AI không được xem là review hoặc phê duyệt contract của các thành viên khác.

### A02 — Database foundation và migrations

**Thời gian ước tính:** 20–23/11/2026 · khoảng 12–16 giờ.

**Phần việc:** Tạo nền FastAPI/SQLAlchemy/Alembic, cấu hình database/session, model và migration ban đầu; bổ sung kiểm thử migration, foreign key và truy cập đồng thời.

**Prompt mẫu lấy từ `plans/A02_plan.md`**

1. “Trong A02, FastAPI/ASGI nhận một request giả tới `/health` qua những bước nào từ lúc
   server mở port đến khi trả HTTP response?”
2. “Giải thích vai trò của SQLAlchemy `Base`, model metadata và Alembic migration bằng
   ví dụ một bảng giả `devices`. Vì sao runtime không nên tự gọi `create_all()`?”
3. “Khi tạo database SQLite rỗng, migration `upgrade head` làm gì? Mô tả cách phân biệt
   schema được tạo từ migration với dữ liệu được thêm bởi request.”
4. “Vì sao foreign key pragma cần được bật trên từng SQLite connection? Cho ví dụ giả
   về việc thêm một device tham chiếu tới child không tồn tại.”
5. “SQLite WAL giúp reader và writer giả hoạt động đồng thời như thế nào? WAL không
   loại bỏ những loại tranh chấp nào?”
6. “`busy_timeout=5000` có ý nghĩa gì khi một transaction giả đang giữ write lock?
   Điều gì xảy ra nếu lock kéo dài quá thời gian chờ?”
7. “Vì sao deployment SQLite của task này giới hạn một worker? Nếu chạy hai worker,
   rủi ro nằm ở kết nối, ghi dữ liệu hay migration?”
8. “Health endpoint trả `200` nhưng database không mở được thì service đã thật sự
   sẵn sàng chưa? Phân biệt liveness với readiness bằng ví dụ giả.”
9. “Một request giả tạo child rồi ghi dữ liệu qua nhiều lớp. DB session được mở, commit
   hoặc rollback và đóng ở thời điểm nào?”
10. “Khi hai request giả cùng đọc một hàng, rồi một request cập nhật còn request kia
    ghi sau, WAL và transaction boundary giúp gì và không tự giải quyết gì?”
11. “Phân biệt bind backend vào loopback với bind ra interface LAN. Trong deployment có
    reverse proxy, vì sao không nên public trực tiếp port app?”
12. “Nếu migration mới thất bại giữa chừng trên database test giả, nên kiểm tra revision,
    transaction và schema hiện tại ra sao trước khi chạy lại?”

**Đối chiếu:** Đọc model và migration cùng nhau; kiểm tra test config, foreign key, migration và concurrency. Các tiêu chí trong plan không được coi là kết quả nếu chưa có test tương ứng.

### A03 — Đăng nhập, phiên và phân quyền

**Thời gian ước tính:** 23–26/11/2026 · khoảng 12–16 giờ.

**Phần việc:** Xây dựng luồng login/logout/me, quản lý phiên, phân quyền theo vai trò, CSRF và giới hạn đăng nhập sai/ownership.

**Prompt mẫu lấy từ `plans/A03_plan.md`**

1. “Vì sao backend lưu Argon2id password hash thay vì mật khẩu rõ? Dùng mật khẩu giả
   `DemoPass-123!` để giải thích vai trò của salt và kiểm tra đăng nhập.”
2. “Mô tả luồng login giả của `parent@example.test`: nhận thông tin, xác minh hash, tạo
   session server-side và phát cookie. Cookie chứa gì và server giữ trạng thái gì?”
3. “HttpOnly, SameSite=Lax và Secure bảo vệ cookie session giả ở những tình huống nào?
   Vì sao các flag này không thay thế authorization?”
4. “Trình duyệt tự gửi session cookie trong mutation giả. CSRF token được kiểm tra ra sao
   để phân biệt request hợp lệ với request bị gửi từ site khác?”
5. “CORS và CSRF giải quyết vấn đề nào khác nhau? Vì sao chỉ giới hạn CORS không đủ để
   bảo vệ endpoint đổi policy?”
6. “Parent giả `U-101` đăng nhập thành công rồi gọi API lấy child `C-202`. Authentication
   xác định điều gì, còn ownership check phải xác nhận điều gì?”
7. “Tại sao lỗi login cho email tồn tại và email không tồn tại nên có cùng thông báo?
   Điều gì có thể bị suy ra nếu response khác nhau?”
8. “Rate limit khóa sau 5 lần sai theo `(email, IP)`. Nếu request có header `X-Forwarded-For`
   do client tự gửi, khi nào server được phép tin IP trong header đó?”
9. “Session giả hết hạn sau 12 giờ hoặc bị logout thì server-side revoke diễn ra thế nào?
   Vì sao chỉ xóa cookie trên browser chưa đủ?”
10. “Hai gia đình giả `U-101` và `U-202` cùng gọi endpoint `/children`. Hãy nêu nơi cần
    áp dụng ownership filter để tránh một gia đình đọc dữ liệu của gia đình kia.”
11. “Một child-view giả chỉ được xem child gắn với account. Hãy giải thích khác biệt giữa
    role check và kiểm tra resource ownership trong request.”
12. “Trong test auth, cần kiểm tra những negative case nào để chứng minh thiếu CSRF,
    session bị revoke hoặc truy cập chéo đều bị từ chối mà không lộ dữ liệu?”

**Đối chiếu:** Đối chiếu auth API với role/ownership contract, threat model, session migration và integration tests; không dùng giải thích của AI làm bằng chứng cho kiểm thử bảo mật ngoài môi trường đã chạy.

### A04 — Enrollment và device token

**Thời gian ước tính:** 24–26/11/2026 · khoảng 10–14 giờ.

**Phần việc:** Xây dựng enrollment code, ghép device với child, cấp và quản lý access/refresh credential, thu hồi thiết bị và bảo vệ secret.

**Prompt mẫu lấy từ `plans/A04_plan.md`**

1. “Vì sao enrollment code giả `ABCD-EFGH` cần ngẫu nhiên, hết hạn sau 10 phút và chỉ
   dùng một lần? Mỗi quy tắc giảm rủi ro nào?”
2. “Server lưu HMAC verifier của code với pepper thay vì plaintext như thế nào? Pepper
   khác salt ở mục đích và cách quản lý ra sao?”
3. “Mô tả transaction giả kiểm tra code, tạo device `D-303` rồi consume code. Điều gì
   phải được commit cùng nhau để không có device nửa chừng?”
4. “Hai request enroll giả cùng dùng code `ABCD-EFGH` gần như đồng thời. Transaction
   nguyên tử hoặc unique constraint giúp ngăn tạo hai device như thế nào?”
5. “Opaque access token `AT-001` và token verifier/hash trong database khác nhau ra sao?
   Vì sao plaintext token chỉ nên trả cho client một lần?”
6. “Giải thích vòng đời access token 15 phút và refresh token 30 ngày bằng một chuỗi
   request giả enroll → refresh → revoke.”
7. “Refresh token rotation tiêu thụ token cũ ra sao? Nếu token giả `RT-001` đã dùng lại
   sau khi rotate, vì sao có thể cần revoke cả credential family?”
8. “Khi agent gửi bearer token, server suy ra device identity từ đâu? Vì sao không dùng
   `device_id` tự khai trong JSON body làm authority?”
9. “Parent giả `U-101` yêu cầu tạo code cho child `C-202` của owner khác. Ownership cần
   được kiểm tra ở đâu trước khi tạo code?”
10. “HTTPS bảo vệ enrollment code và token trên đường truyền thế nào, và những việc nào
    HTTPS không thay thế như expiry, one-time use hay rate limit?”
11. “Vì sao token không nên xuất hiện trong URL, access log hoặc telemetry? Hãy dùng
    request giả để phân biệt header Authorization với query string.”
12. “Parent thu hồi device `D-303` thì access token, refresh token và các endpoint agent
    cần phản ứng thế nào để credential cũ không còn dùng được?”

**Đối chiếu:** So sánh API, model/migration và tests enrollment; kiểm tra các ca ownership, hết hạn, dùng một lần và lưu secret dạng hash.

### A05 — Policy snapshot và kiểm tra integrity

**Thời gian ước tính:** 26–27/11/2026 · khoảng 10–14 giờ.

**Phần việc:** Xây dựng publish/retrieve policy có version, kiểm tra payload theo schema, xử lý cập nhật đồng thời và bảo đảm agent nhận diện snapshot bị thay đổi.

**Prompt mẫu lấy từ `plans/A05_plan.md`**

1. “Server nhận policy giả có `version=5` thì JSON Schema giúp kiểm tra những loại lỗi
   nào trước khi snapshot được lưu?”
2. “Client gửi `If-Match: "4"` trong khi version hiện tại là 5. Hãy giải thích optimistic
   concurrency và response conflict giúp tránh ghi đè update ra sao.”
3. “Canonical JSON là gì? Vì sao server và agent cần tạo cùng một chuỗi byte từ policy
   giả dù object có thứ tự key khác nhau?”
4. “Ed25519 signature chứng minh điều gì về snapshot giả và điều gì không chứng minh?
   Phân biệt integrity với confidentiality.”
5. “Private signing key ở server và trusted public key ở agent có vai trò nào? Vì sao
   không được phân phối private key tới agent?”
6. “Nếu một byte trong policy giả bị thay sau khi ký, bước verify phát hiện điều đó thế
   nào và agent nên phản ứng ra sao?”
7. “Policy version 4 đã áp dụng, nhưng agent nhận lại snapshot version 3 có chữ ký hợp
   lệ. Vì sao version high-water vẫn cần từ chối snapshot này?”
8. “Khi server cập nhật policy và ghi audit, vì sao compare version, insert snapshot mới
   và audit cần có transaction boundary nhất quán?”
9. “Signature không hợp lệ hoặc schema sai thì fail-closed nghĩa là gì? Vì sao agent nên
   giữ policy tốt trước thay vì thay bằng policy rỗng?”
10. “Key ID `key-2026-a` được thay bằng `key-2026-b`. Trusted public key rotation cần
    phối hợp thế nào để agent chuyển key mà không chấp nhận key lạ?”
11. “HTTPS và chữ ký Ed25519 bảo vệ những thuộc tính khác nhau nào khi policy đi từ server
    tới device `D-303`?”
12. “Nếu hai parent giả cùng sửa policy version 5, server phân biệt conflict thế nào và
    điều gì phải giữ nguyên khi một cập nhật bị từ chối?”

**Đối chiếu:** Đối chiếu contract/schema, service/API policy và tests version conflict/tampering; xác nhận bản hợp lệ trước đó vẫn được giữ trong các ca lỗi.

### A06 — Heartbeat, event ingestion và ACK

**Thời gian ước tính:** 26–27/11/2026 · khoảng 8–12 giờ.

**Phần việc:** Xây dựng heartbeat, nhận batch event, deduplicate theo event ID và chỉ xác nhận các event đã được commit.

**Prompt mẫu lấy từ `plans/A06_plan.md`**

1. “Heartbeat giả nhận từ device `D-303` cho server biết những gì? Vì sao không có
   heartbeat 180 giây chưa đủ kết luận máy đã shutdown?”
2. “Server lấy danh tính device từ bearer credential như thế nào? Vì sao trường
   `device_id` trong body heartbeat không được dùng để quyết định quyền?”
3. “Batch có 100 event giả giúp giảm overhead request ra sao? Cần giới hạn kích thước và
   validate payload thế nào để tránh batch quá lớn?”
4. “Agent gửi event `EVT-001`, mất ACK rồi gửi lại cùng ID. Dedup theo
   `(device_id,event_id)` ngăn ghi nhận trùng như thế nào?”
5. “Vì sao client phải giữ event ID ổn định qua retry? Điều gì xảy ra nếu mỗi lần retry
   agent tạo một UUID mới?”
6. “ACK chỉ được trả sau database commit. Mô tả lỗi dữ liệu có thể xảy ra nếu server ACK
   `EVT-001` trước khi transaction commit.”
7. “Nếu một batch có event hợp lệ và event sai schema, server nên áp dụng quy tắc ingest
   nào để tránh partial write ngoài ý muốn?”
8. “`server_time` trong response hỗ trợ agent đối chiếu clock ra sao? Vì sao timestamp
   client khai và timeout server đo là hai khái niệm khác nhau?”
9. “Health allowlist có thể chứa những trạng thái tối thiểu nào? Vì sao không nên gửi URL,
   title hoặc secret trong heartbeat?”
10. “Phân biệt at-least-once delivery với exactly-once bằng ví dụ giả agent bị mất kết
    nối ngay sau khi server commit event.”
11. “Nếu hai event giả có cùng ID nhưng thuộc hai device khác nhau, unique key nào giúp
    tránh nhầm lẫn giữa hai thiết bị?”
12. “Timeout heartbeat và lỗi xác thực bearer biểu thị hai tình huống nào khác nhau?
    Backend nên tránh gộp chúng thành cùng trạng thái online/offline ra sao?”

**Đối chiếu:** Đối chiếu API/service ingest với integration tests heartbeat, auth, batch bounds, invalid payload, event trùng và retry sau mất ACK.

### A07 — Request, approve/reject và grant

**Thời gian ước tính:** 27–28/11/2026 · khoảng 6–8 giờ.

**Phần việc:** Xử lý vòng đời request, kiểm tra quyền sở hữu và tạo grant tương ứng khi approve; bảo vệ khỏi replay hoặc approve đồng thời.

**Prompt mẫu lấy từ `plans/A07_plan.md`**

1. “Agent gửi request giả `REQ-101` rồi timeout trước response. Stable request ID giúp
   retry mà không tạo request thứ hai như thế nào?”
2. “Giải thích state machine `pending → approved|rejected|expired`. Vì sao terminal
   decision không nên quay lại pending?”
3. “Approve một request giả cần tạo decision, grant và audit cùng transaction ra sao để
   tránh approved nhưng không có grant?”
4. “Hai parent request giả approve và reject cùng một `REQ-101` đồng thời. Conditional
   update và affected-row count quyết định bên nào thành công thế nào?”
5. “Grant giả có scope `time_extension` và `valid_until` cụ thể. Vì sao scope, thời điểm
   bắt đầu/kết thúc và local date cần được lưu rõ?”
6. “Nếu client retry cùng grant sau timeout, vì sao server không được cộng thêm thời gian
   hoặc kéo dài `valid_until` lần nữa?”
7. “Giải thích khác biệt giữa UTC timestamp và local date khi grant giả đi qua nửa đêm
   theo timezone `Asia/Ho_Chi_Minh`.”
8. “Một time exemption được duyệt có được bỏ manual lock hoặc total quota không? Hãy
   diễn giải precedence bằng dữ liệu policy giả.”
9. “Parent giả `U-101` quyết định request từ device của gia đình `U-202`. Kiểm tra
   ownership cần diễn ra ở đâu trước khi state transition?”
10. “Agent bearer token và parent session xác định hai actor nào trong luồng request?
    Vì sao server cần xác minh cả device scope lẫn owner scope?”
11. “Request status `approved` chứng minh điều gì? Vì sao nó chưa chứng minh agent đã
    nhận hoặc enforcement đã được áp dụng?”
12. “Nếu request giả hết hạn trong lúc parent đang mở màn hình duyệt, server nên xử lý
    quyết định đến muộn ra sao để grant không vượt expiry?”

**Đối chiếu:** Đối chiếu route, ownership và trạng thái với integration tests approve/reject, replay và grant; không xem các mục dự kiến trong plan là kết quả đã chạy.

### A08 — Command queue, ACK, audit và WebSocket

**Thời gian ước tính:** 27–28/11/2026 · khoảng 10–14 giờ.

**Phần việc:** Xây dựng command queue/polling/ACK, lifecycle và audit; bổ sung WebSocket notification cùng polling fallback.

**Prompt mẫu lấy từ `plans/A08_plan.md`**

1. “Vì sao API chỉ nhận command type trong allowlist như `LOCK_DEVICE` thay vì nhận
   command shell tùy ý? Dùng một command giả để giải thích giới hạn payload.”
2. “Command giả `CMD-101` đi từ lúc parent tạo đến lúc agent nhận và ACK như thế nào?
   Database queue giữ intent ra sao nếu WebSocket bị ngắt?”
3. “`expires_at` được kiểm tra ở những bước nào để command hết hạn không bị giao hoặc
   thực thi muộn?”
4. “WebSocket `command.created` là notification chứ không phải queue. Polling fallback
   giúp bảo đảm pending command thế nào khi notification bị mất?”
5. “Vì sao bearer token của WebSocket nên đặt trong Authorization header thay vì URL?
   URL có thể bị lưu lại ở những nơi nào?”
6. “ACK `executed` cho `CMD-101` được retry hai lần. Idempotency giúp giữ result và audit
   nhất quán thế nào?”
7. “Giải thích khác biệt giữa `queued`, `delivered`, `executed`, `failed` và `expired`
   bằng một timeline command giả.”
8. “TCP/WebSocket reconnect không bảo đảm hiệu ứng OS chỉ chạy đúng một lần. Phân biệt
   idempotency phía server với exactly-once effect trên thiết bị.”
9. “Nếu device mất mạng rồi kết nối lại, backoff/reconnect và poll pending command nên
   phối hợp thế nào để không mất intent hoặc gây request dồn dập?”
10. “Latency command giả dưới 5 giây cần đo từ mốc nào đến mốc nào? Vì sao unit test
    không đủ làm bằng chứng live latency?”
11. “Hai command giả có cùng `(device_id,dedup_key)` nhưng payload khác nhau thì server
    cần phát hiện và xử lý conflict ra sao?”
12. “UI nhận trạng thái `delivered` nhưng chưa có kết quả thực thi. Vì sao chưa nên hiển
    thị thành công cho parent?”

**Đối chiếu:** Kết quả plan A08 ghi `python -m pytest server/tests -q` — 31 passed trên nhánh A08; đối chiếu thêm API contract và các test lifecycle/ownership/replay.

### A09 — Report, audit, retention và delete-all

**Thời gian ước tính:** 27–28/11/2026 · khoảng 10–14 giờ.

**Phần việc:** Xây dựng báo cáo ngày/tuần, truy vấn audit có phân trang/redaction, retention và luồng delete-all.

**Prompt mẫu lấy từ `plans/A09_plan.md`**

1. “Child giả dùng timezone `Asia/Ho_Chi_Minh`. Daily report đổi local midnight sang
   khoảng UTC như thế nào để lấy đúng interval của ngày?”
2. “Weekly report bắt đầu từ Monday và kéo dài 7 local days. DST hoặc đổi timezone có
   thể ảnh hưởng ranh giới UTC ra sao?”
3. “Hai `UsageInterval` giả chồng lấn và một event bị replay. Dedup theo event ID và
   interval union giúp tránh cộng đôi thế nào?”
4. “Một interval đi qua local midnight cần được cắt thành phần ngày nào trước khi tổng
   hợp daily report?”
5. “Machine total, app breakdown và category breakdown liên hệ ra sao? Vì sao không nên
   cộng tổng app vào machine total lần nữa?”
6. “Nếu heartbeat bị thiếu trong một khoảng thời gian, report nên thể hiện telemetry gap
   thế nào thay vì kết luận usage bằng 0?”
7. “Top 10 domain giả trong báo cáo cần được allowlist/redact ra sao để không làm lộ
   thông tin nhạy cảm hoặc full URL?”
8. “Cursor pagination theo `(created_at,id)` ổn định hơn offset như thế nào khi audit log
   có record mới trong lúc client đang đọc?”
9. “Audit response cần redact token, password, CSRF, SID, URL và title ở lớp nào? Vì sao
   chỉ ẩn các trường trên UI là chưa đủ?”
10. “Retention 90 ngày với cutoff cố định và batch 1000 hoạt động ra sao? Record đúng
    tại ranh giới cutoff có được xóa không?”
11. “Delete-all giả xóa dữ liệu server nhưng agent đang offline. Vì sao response nên phân
    biệt `server_data_deleted` với `agent_cache_status=pending`?”
12. “Nếu delete-all được retry, dedup key theo child/device giúp tránh tạo command xóa
    trùng thế nào mà vẫn cho biết trạng thái agent chưa ACK?”

**Đối chiếu:** So sánh report/API với timezone, ownership, redaction và migration/index; kiểm tra integration tests tương ứng. Không diễn giải việc có test thành bằng chứng cho các tác vụ cleanup/live-agent chưa chạy.

### A10 — DNS filtering proxy

**Thời gian ước tính:** 27–29/11/2026 · khoảng 14 giờ.

**Phần việc:** Xây dựng domain catalog dùng chung, domain/rule evaluator và DNS proxy; xử lý truy vấn UDP/TCP, protected allowlist và SafeSearch mapping.

**Prompt mẫu lấy từ `plans/A10_plan.md`**

1. “DNS proxy trong A10 nhận query domain giả `safe.example.test` rồi quyết định forward
   hay block ra sao? Giới hạn nào khiến DNS không biết nội dung trang HTTPS?”
2. “Vì sao `example.test` không được match nhầm với `badexample.test`? Giải thích kiểm
   tra ranh giới label bằng các tên miền giả.”
3. “IDNA normalization, lowercase và dấu chấm cuối ảnh hưởng việc so sánh
   `EXAMPLE.TEST.` với `example.test` như thế nào?”
4. “Giải thích thứ tự áp dụng protected allowlist, hard block và category rule bằng các
   domain fixture giả. Vì sao policy không được ghi đè protected entry?”
5. “DNS qua UDP và TCP khác nhau ở đâu? Vì sao resolver cần hỗ trợ cả hai và xử lý
   timeout upstream giả?”
6. “Cache TTL trong DNS proxy làm gì? Khi TTL hết hạn, query được xử lý lại thế nào để
   thay đổi rule không bị cache cũ che quá lâu?”
7. “Vì sao upstream DNS không được là chính loopback proxy? Mô tả self-forward loop bằng
   ví dụ cấu hình giả.”
8. “SafeSearch DNS mapping chứng minh điều gì và không chứng minh điều gì? Vì sao cần
   kiểm tra cả `nslookup` lẫn browser trước khi UI báo đã xác minh?”
9. “Dataset giả có 6 category và hơn 200 domain cần provenance cho mục đích gì? Làm sao
   bảo đảm catalog dashboard và proxy dùng cùng một nguồn dữ liệu?”
10. “Protected domain, educational domain và configurable rule được kiểm thử thế nào để
    đo false positive bằng fixture an toàn?”
11. “Vì sao A10 không nên ghi full query log hoặc thay đổi DNS adapter hệ thống? Phần
    backup/apply/rollback thuộc boundary nào?”
12. “DoH, VPN, DNS cache và connection đã mở có thể làm giới hạn DNS filter ra sao? Hãy
    nêu cách mô tả giới hạn mà không hứa chặn tuyệt đối.”

Kiểm thử tự động dự kiến: test DNS mới, sau đó `python -m pytest agent/tests -q`; vì catalog dùng chung, chạy thêm từ `dashboard/`: `npm test`, `npm run typecheck`, `npm run build`. Ca adapter/restore T14–T15 thuộc B09; A10 chỉ cung cấp proxy và bằng chứng boundary T13.

**Đối chiếu:** Đọc rule/evaluator/proxy và chạy unit tests DNS/catalog. SafeSearch qua `nslookup`/browser, thay đổi cấu hình DNS Windows và xác minh trên lab chưa được ghi nhận là đã nghiệm thu.

### A11 — TLS, certificate pinning và SQLite backup/restore

**Thời gian ước tính:** 29/11–02/12/2026 · khoảng 7 giờ.

**Phần việc:** Bổ sung cấu hình deployment HTTPS, agent transport kiểm tra TLS/pin và công cụ backup/restore SQLite có bước kiểm tra.

**Prompt mẫu lấy từ `plans/A11_plan.md`**

1. “TLS certificate chain validation và hostname verification bảo vệ điều gì? Dùng
   server giả `api.example.test` để giải thích lỗi nếu chứng chỉ thuộc hostname khác.”
2. “SPKI SHA-256 pin bổ sung lớp kiểm tra nào bên cạnh CA/hostname validation? Vì sao
   pin đúng không thay thế xác minh TLS chuẩn?”
3. “Agent có active pin `PIN-A` và backup pin `PIN-B`. Quy trình xoay certificate giả
   cần diễn ra thế nào để tránh mất kết nối?”
4. “Nếu certificate giả hợp lệ theo CA nhưng pin không khớp, transport nên phản ứng ra
   sao? Vì sao không được fallback sang HTTP hoặc `verify=False`?”
5. “Trong Compose giả, reverse proxy nhận HTTPS rồi chuyển request đến app nội bộ thế
   nào? Vì sao không public trực tiếp port FastAPI?”
6. “Vì sao certificate/private key mount read-only và `.env.example` không chứa secret?
   Production thiếu signing key hoặc pepper nên fail-fast ra sao?”
7. “SQLite đang chạy WAL có thể có dữ liệu chưa checkpoint trong file `-wal` thế nào?
   Vì sao copy riêng file database đang hoạt động có thể không nhất quán?”
8. “SQLite online backup API tạo bản backup nhất quán ra sao khi có reader/writer giả
   đang hoạt động?”
9. “Vì sao restore nên đi vào staging path trước? Hãy mô tả thứ tự integrity check,
   schema/migration check, chuyển đổi và rollback.”
10. “`integrity_check` pass có chứng minh ứng dụng đọc đúng toàn bộ dữ liệu và schema
    không? Những validation nào cần bổ sung trên backup giả?”
11. “Bearer token, refresh token và private key có thể vô tình xuất hiện trong log lỗi
    transport ở đâu? Cần phân biệt thông tin chẩn đoán với secret thế nào?”
12. “Unit test pinning và backup khác live lab evidence ra sao? Nêu ví dụ điều kiện cần
    chạy với certificate mismatch hoặc deployment thật.”

**Đối chiếu:** Đối chiếu cấu hình, transport và backup tests; A12 ghi nhận các test độc lập chạy được. Docker/Nginx live và agent-to-server pinning trên lab chưa được xác minh vì môi trường kiểm thử không có sẵn.

### A12 — Integration/security review và demo backend

**Thời gian ước tính:** 29/11–02/12/2026 · khoảng 12 giờ.

**Phần việc:** Rà soát luồng backend/security TV1, sửa các lỗi tái hiện được, bổ sung regression tests, lập evidence và handoff các giới hạn ngoài phạm vi.

**Prompt mẫu lấy từ `plans/A12_plan.md`**

1. “Phân biệt unit test, integration test, E2E và live-lab evidence bằng một ví dụ giả
   cho luồng đăng nhập rồi đọc report.”
2. “Ma trận evidence cho T01 giả nên ghi yêu cầu, môi trường, command, expected, actual,
   artifact và owner như thế nào để người khác tái lập?”
3. “Hai gia đình giả `U-101` và `U-202` cùng gọi API device. Những negative test nào
   chứng minh ownership không cho đọc chéo?”
4. “Mutation giả không có CSRF token trả lỗi. Evidence cần lưu gì để chứng minh test đã
   thực sự chạy thay vì chỉ dựa vào mô tả?”
5. “Agent gửi lại event `EVT-001` sau lost ACK. A12 cần kiểm tra transaction, dedup và
   acknowledged IDs ra sao để kết luận không ghi trùng?”
6. “Command giả đang `delivered` nhưng chưa `executed`. Vì sao report/demo không được
   đánh dấu action thành công?”
7. “Một Playwright test bị skip hoặc assertion bị bắt lỗi rồi tiếp tục. Vì sao trường hợp
   đó không được ghi `PASS`, và nên phân loại trạng thái nào?”
8. “Demo A12 cần dùng synthetic data ra sao để kiểm tra cross-family access mà không
   đưa dữ liệu gia đình thật vào log hoặc artifact?”
9. “Một blocker được tái hiện trong module TV1. Làm sao xác định phạm vi sửa, thêm
   regression test hẹp và tránh sửa nhầm phần sở hữu của TV2/TV3?”
10. “Giải thích luồng giả TCP → TLS/HTTPS → API transaction → database commit → ACK.
    ACK chứng minh điều gì và không chứng minh điều gì?”
11. “Nếu Windows VM hoặc Docker lab chưa sẵn sàng, ghi `BLOCKED`/`NOT RUN` thế nào để
    nêu rõ lý do, owner nhận bàn giao và bước cần làm tiếp?”
12. “Backend evidence cần bàn giao cho TV3/C10 gồm những gì? Vì sao A12 không được coi
    là đã hoàn tất video hoặc nghiệm thu UI thay cho owner?”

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
