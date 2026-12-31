# OpenGuard Kids (OGK)

**OpenGuard Kids (OGK)** là ứng dụng mã nguồn mở hỗ trợ phụ huynh đồng hành cùng trẻ (tập trung nhóm 6–11 tuổi) trong việc quản lý thời gian sử dụng máy tính Windows theo nguyên tắc **minh bạch hai chiều — không theo dõi lén**. Phụ huynh đặt lịch, hạn mức, quy tắc ứng dụng và lọc tên miền trên Web Dashboard; ứng dụng trên máy trẻ luôn hiển thị biểu tượng ở khay hệ thống (System Tray), đếm ngược thời gian còn lại, giải thích rõ lý do khi bị hạn chế và cho phép trẻ gửi yêu cầu xin thêm giờ hoặc báo chặn nhầm.

Hệ thống gồm bốn phần liên thông: **Backend API** (FastAPI + SQLite WAL + Alembic), **Web Dashboard** (React + TypeScript + Vite), **Windows Agent** (LocalSystem Service + Helper phiên trẻ + đồng bộ HTTPS/WSS + chặn tiến trình + Loopback DNS Proxy) và **Tray UI** (PySide6). Agent lưu bản chính sách đã xác minh chữ ký Ed25519 và đệm sự kiện/yêu cầu trong SQLite cục bộ để tiếp tục thực thi khi mất mạng và tự đồng bộ lại khi kết nối phục hồi.

---

## Mục lục

- [1. Nguyên tắc thiết kế & chức năng chính](#1-nguyên-tắc-thiết-kế--chức-năng-chính)
- [2. Cài đặt & chạy nhanh (trong 15 phút trên máy sạch)](#2-cài-đặt--chạy-nhanh-trong-15-phút-trên-máy-sạch)
- [3. Cài đặt môi trường phát triển & chạy kiểm thử](#3-cài-đặt-môi-trường-phát-triển--chạy-kiểm-thử)
- [4. Triển khai Backend bằng Docker Compose & Nginx TLS](#4-triển-khai-backend-bằng-docker-compose--nginx-tls)
- [5. Cấu trúc repository](#5-cấu-trúc-repository)
- [6. Hiện trạng hoàn thiện, kiểm thử & phần còn mở](#6-hiện-trạng-hoàn-thiện-kiểm-thử--phần-còn-mở)
- [7. Danh mục tài liệu & sản phẩm bàn giao](#7-danh-mục-tài-liệu--sản-phẩm-bàn-giao)
- [8. Thành viên & phân công](#8-thành-viên--phân-công)
- [9. Phạm vi công nghệ & giới hạn trung thực](#9-phạm-vi-công-nghệ--giới-hạn-trung-thực)

---

## 1. Nguyên tắc thiết kế & chức năng chính

### Sáu nguyên tắc bắt buộc (NT1–NT6)

- **NT1 — Minh bạch công khai:** Luôn hiển thị biểu tượng Tray khi Agent chạy; có màn hình *"Phần mềm này làm gì?"* viết bằng ngôn ngữ dễ hiểu cho học sinh cấp 1; không chạy ẩn và tự dừng giám sát kèm khôi phục DNS khi không thể tạo biểu tượng khay (fail-stop mã `78`).
- **NT2 — Tối thiểu dữ liệu:** Chỉ ghi nhận tên ứng dụng, tên miền bậc hai, thời lượng và dấu thời gian. Không thu URL đầy đủ, tiêu đề cửa sổ, ảnh chụp màn hình, keylogger hay nội dung tin nhắn.
- **NT3 — Tương tác hai chiều:** Trẻ có thể gửi yêu cầu *"Xin thêm giờ"*, *"Ngoại lệ ứng dụng"* hoặc *"Báo chặn nhầm"* ngay trên Tray (có hàng đợi SQLite khi ngoại tuyến).
- **NT4 — Giải thích rõ ràng:** Mọi thông báo khóa/chặn hiển thị lý do cụ thể (`ReasonCode`) và người đặt luật (`rule_owner`).
- **NT5 — Minh bạch báo cáo & kiểm toán:** Trẻ có vai trò `child-view` để xem cùng báo cáo ngày/tuần và nhật ký sửa luật (chỉ đọc) như phụ huynh.
- **NT6 — Miễn chặn khẩn cấp bất biến:** Luôn miễn chặn cổng giáo dục, Tổng đài 111 (`tongdai111.vn`) và dịch vụ cứu hộ; khóa phiên không chặn chức năng khẩn cấp của hệ điều hành.

### Chức năng đã triển khai

- **Xác thực & quản lý gia đình:** Đăng nhập mật khẩu ≥ 10 ký tự (Argon2id), khóa 15 phút sau 5 lần sai + giới hạn độc lập theo IP (`429`), phiên cookie `HttpOnly`/`Secure`/`SameSite=Lax` + CSRF token, phân quyền `parent` / `child-view` chống IDOR, ghép thiết bị Windows bằng mã 8 ký tự (hạn 10 phút, dùng 1 lần).
- **Lịch, hạn mức & thực thi phiên:** Lịch khung giờ 7×48 (bước 30 phút), hạn mức ngày thường và cuối tuần, hạn mức theo nhóm ứng dụng, đồng bộ thời gian còn lại giữa Backend (`quota.py`) – Dashboard – Tray, cảnh báo 10/5/1 phút, ân hạn 60 giây khi hết quota, khóa ngay khi ngoài khung giờ (không chờ 60 giây), chống chỉnh lùi đồng hồ (`monotonic` + `ServerTimeGuard`).
- **Kiểm soát ứng dụng & lọc web DNS:** Chặn ứng dụng theo tên thực thi và mã băm SHA-256 (không thể lách bằng đổi tên file); Loopback DNS Proxy (`127.0.0.1:53` & `[::1]:53`, UDP/TCP) dùng chung bảng phân loại **220 tên miền** thuộc 6 nhóm (gồm 5 endpoint DoH chuẩn), trả `NXDOMAIN` cho Firefox canary (`use-application-dns.net`), hỗ trợ bật/tắt lọc web kèm quản lý kết nối đang mở, cưỡng chế SafeSearch cho `www.google.com`, chỉ áp dụng lọc khi phiên Windows thuộc tài khoản trẻ (`child_session_only`) và tự sao lưu/khôi phục DNS gốc theo adapter GUID.
- **Yêu cầu, lệnh khẩn & chịu lỗi ngoại tuyến:** Duyệt/từ chối yêu cầu nguyên tử (atomic); gửi lệnh `LOCK_SESSION`, `TEMPORARY_TIME_EXEMPTION`, `DELETE_ALL_DATA` qua WebSocket bảo mật (WSS) có polling dự phòng và vòng đời 5 trạng thái (`queued → delivered → executed / failed / expired`), không báo thành công trước khi có ACK.
- **Báo cáo, kiểm toán & bảo mật dữ liệu:** Đủ 9 loại sự kiện chuẩn F3.1 (bản ghi 7 trường NT2), báo cáo ngày/tuần (Top 10 ứng dụng & Top 10 tên miền gồm cả lượt được phép lẫn bị chặn), xuất CSV an toàn công thức, nhật ký kiểm toán lưu IP nguồn và diff trước/sau, tự động dọn dữ liệu quá 90 ngày (`RetentionScheduler`), nút xóa toàn bộ dữ liệu hai bước (server + lệnh xóa cache Agent), ký chính sách Ed25519, ghim chứng chỉ SPKI SHA-256 (TLS 1.2+) và mã hóa **AES-256-GCM** at-rest cho trường nhạy cảm (`Child.display_name`, `Device.windows_sid` kèm blind index, `Request.reason`, `AuditLog.ip_address`).

---

## 2. Cài đặt & chạy nhanh (trong 15 phút trên máy sạch)

Chọn một trong hai kịch bản tùy mục đích kiểm tra:

### Cách A — Xem nhanh giao diện Dashboard ở chế độ Demo (~2 phút, không cần Backend/Admin)

**Yêu cầu:** Windows (hoặc macOS/Linux) có **Node.js 20+** và **npm**.

- **Trên Windows:** Chạy trực tiếp [run_demo.bat](run_demo.bat) tại thư mục gốc repo.
- **Hoặc chạy dòng lệnh (mọi hệ điều hành):**

```powershell
cd dashboard
npm ci
$env:VITE_API_MODE = 'demo'
npm run dev -- --host 127.0.0.1
```

Mở trình duyệt tại `http://127.0.0.1:5173`. Chế độ Demo dùng `DemoOgkClient` cục bộ, không cài dịch vụ Windows và không thay đổi DNS:
- **Tài khoản Demo:** Nhập email minh họa bất kỳ (ví dụ `parent@example.test`) và mật khẩu bất kỳ **≥ 10 ký tự** (ví dụ `DemoPass123!`), hoặc bấm chuyển nhanh sang vai trò **`child-view`** ngay trên giao diện.

---

### Cách B — Cài đặt & chạy đầy đủ hệ thống thật trên máy Windows sạch (~10–15 phút)

> **Lưu ý an toàn:** Không cài thử dịch vụ khóa phiên hoặc đổi DNS trên máy đang làm việc chính; nên dùng máy Windows lab hoặc máy ảo có **2 tài khoản Windows**: một tài khoản phụ huynh có quyền **Administrator** và một tài khoản trẻ **Standard User** (ví dụ `Child`). Xem hướng dẫn chi tiết từng bước và 32 ca nghiệm thu tại [agent/windows/DEPLOYMENT.md](agent/windows/DEPLOYMENT.md).

**Yêu cầu cài sẵn trên máy Windows x64:**
1. **Git** để clone mã nguồn.
2. **CPython 3.13 x64** (cài qua [python.org](https://www.python.org/downloads/) kèm Python Launcher `py` và `pip`; không dùng PyPy).
3. **Node.js 20+ LTS** (đi kèm `npm`).

**Bước 1 — Clone mã nguồn và khởi chạy Backend HTTPS + Dashboard API** (mở PowerShell với quyền **Administrator** ở tài khoản phụ huynh):

```powershell
git clone https://github.com/khiem2007/ogk.git
cd ogk
.\scripts\quick_start_lab.ps1
```

Script `quick_start_lab.ps1` tự động:
- Tạo môi trường `runtime\lab-venv` (CPython 3.13 x64), cài `server/requirements.txt`, build Dashboard (`dashboard/dist`) với `VITE_API_MODE=api`.
- Khởi tạo thư mục `%ProgramData%\OpenGuardKidsProjectLab` (ACL chỉ cho phép `SYSTEM` và `Administrators`) qua `scripts/init_project_lab.py`: sinh CA & chứng chỉ HTTPS cục bộ (`ca.pem`, `server.pem`), khóa ký Ed25519, khóa mã hóa trường `OGK_FIELD_ENCRYPTION_KEY` (AES-256-GCM), chạy đủ 7 migration Alembic (`20261123_001` → `20261229_007`) và tạo 2 tài khoản lab với mật khẩu ngẫu nhiên.
- Khởi chạy FastAPI phục vụ cả Dashboard lẫn API tại **`https://127.0.0.1:8443`**.

**Lấy thông tin đăng nhập lab:** Mở tệp `%ProgramData%\OpenGuardKidsProjectLab\accounts.json` bằng PowerShell Administrator (mật khẩu được sinh ngẫu nhiên, không hardcode trong mã nguồn):

```powershell
Get-Content "$env:ProgramData\OpenGuardKidsProjectLab\accounts.json"
```

- Tài khoản phụ huynh: `lab-parent@ogk.local` (`parent_password` trong `accounts.json`)
- Tài khoản trẻ (`child-view`): `lab-child@ogk.local` (`child_password` trong `accounts.json`)
- Tin cậy chứng chỉ CA lab `%ProgramData%\OpenGuardKidsProjectLab\ca.pem` trên trình duyệt thử nghiệm theo hướng dẫn trong [agent/windows/DEPLOYMENT.md](agent/windows/DEPLOYMENT.md) rồi truy cập `https://127.0.0.1:8443`.

**Bước 2 — Đóng gói, cài đặt Windows Agent & ghép thiết bị** (mở cửa sổ PowerShell Administrator thứ hai tại gốc repo):

```powershell
# Đóng gói runtime\dist\OpenGuardKids\OpenGuardKids.exe
.\scripts\build_windows_agent.ps1 -PythonExe .\runtime\lab-venv\Scripts\python.exe

# Cài dịch vụ OpenGuardKidsB05, tự dò DNS tuyến chính, tắt tạm DoH trình duyệt có sao lưu và ghép thiết bị
.\scripts\quick_install_agent.ps1 -ChildAccount Child
```

*(Thay `Child` bằng đúng tên tài khoản Windows Standard User của trẻ; thêm `-SkipDns` hoặc `-SkipBrowserDoh` nếu muốn bỏ qua bước cấu hình DNS/DoH. Khi được nhắc mã ghép, vào Dashboard → **Trẻ & Thiết bị** để tạo mã 8 ký tự rồi dán vào terminal.)*

**Bước 3 — Gỡ cài đặt & khôi phục DNS sau khi thử:**

```powershell
.\scripts\quick_cleanup.ps1
```

Lệnh này dừng dịch vụ `OpenGuardKidsB05`, khôi phục DNS gốc và chính sách DoH của Chrome/Edge từ bản sao lưu rồi gỡ Agent (dữ liệu lab tại `%ProgramData%\OpenGuardKidsProjectLab` được giữ lại để đối chiếu; thêm `-PurgeAgentData` nếu muốn xóa sạch cả dữ liệu Agent cục bộ).

---

## 3. Cài đặt môi trường phát triển & chạy kiểm thử

Các lệnh dưới đây chạy cô lập ở chế độ phát triển/kiểm thử (không cần quyền Administrator, không cài Windows Service và không đổi cấu hình DNS máy thật).

### 3.1. Python (Backend, Agent Core, DNS & Tray)

Yêu cầu **CPython 3.12–3.13 x64** (khuyến nghị `uv`):

```powershell
uv venv .venv --python 3.13 --seed
uv pip install --python .venv\Scripts\python.exe -r requirements-dev.txt

# Khởi tạo database SQLite (7 migrations: 20261123_001 -> 20261229_007)
.venv\Scripts\python.exe -m alembic -c server/alembic.ini upgrade head

# Kiểm tra cấu trúc repo & toàn bộ liên kết Markdown nội bộ
.venv\Scripts\python.exe scripts/check_structure.py

# Chạy toàn bộ 358 kiểm thử Python (111 server + 247 agent/DNS/Tray)
$env:QT_QPA_PLATFORM = 'offscreen'
.venv\Scripts\python.exe -m pytest server/tests agent/tests -q

# Chạy Backend dev (HTTP cục bộ)
.venv\Scripts\python.exe -m uvicorn server.app.main:app --host 127.0.0.1 --port 8000

# Chạy Tray PySide6 độc lập (dev)
.venv\Scripts\python.exe -m agent.tray.app
```

### 3.2. Dashboard Web & Playwright E2E

Yêu cầu **Node.js 20+** và **npm**:

```powershell
cd dashboard
npm ci

# Chạy 27 unit tests (Vitest), kiểm tra kiểu TypeScript và build production
npm test
npm run typecheck
npm run build

# Chạy Dashboard dev (mặc định Demo; đặt VITE_API_MODE=api để nối tới FastAPI 127.0.0.1:8000)
npm run dev

# Cài Firefox và chạy 24 ca Playwright E2E chế độ Demo
npx playwright install firefox
npx playwright test --reporter=list
```

Xem thêm chỉ mục kiểm thử tại [tests/README.md](tests/README.md) và hướng dẫn chi tiết từng phân hệ tại [server/README.md](server/README.md), [agent/README.md](agent/README.md), [dashboard/README.md](dashboard/README.md), [dashboard/e2e/README.md](dashboard/e2e/README.md).

---

## 4. Triển khai Backend bằng Docker Compose & Nginx TLS

`deploy/Dockerfile` thực hiện multi-stage build (tự build Dashboard ở chế độ `VITE_API_MODE=api` và nhúng `dashboard/dist` vào image FastAPI) và chạy sau Nginx `1.28-alpine` với TLS 1.2/1.3.

```powershell
# 1. Sao chép deploy/.env.example thành deploy/.env và điền đầy đủ bí mật production
#    (OGK_ENROLLMENT_PEPPER, OGK_POLICY_SIGNING_KEY_ID, OGK_POLICY_SIGNING_PRIVATE_KEY, OGK_FIELD_ENCRYPTION_KEY)
# 2. Đặt chứng chỉ TLS (fullchain.pem, privkey.pem) vào deploy/certs/
# 3. Khởi chạy từ thư mục gốc repo:
docker compose --env-file deploy/.env -f deploy/docker-compose.yml up -d --build
```

Xem quy trình sinh khóa, ghim chứng chỉ SPKI (`agent.net.pin_tool`), xoay chứng chỉ và sao lưu/khôi phục SQLite WAL tại [deploy/README.md](deploy/README.md).

---

## 5. Cấu trúc repository

```text
ogk/
├── server/                         # Backend FastAPI, SQLAlchemy, Alembic & tests
│   ├── app/
│   │   ├── api/                    # Router /api/v1 (auth, children, devices, policies, requests, commands, sync, reports)
│   │   ├── auth/                   # Argon2id, session/CSRF, per-IP rate limit, AES-256-GCM encryption
│   │   ├── db/                     # SQLite WAL engine/session, online backup & restore
│   │   ├── models/                 # ORM entities
│   │   └── services/               # Policy signing/diff, quota.py, ingest, 90-day RetentionScheduler
│   ├── migrations/                 # 7 Alembic migrations (20261123_001 -> 20261229_007)
│   ├── tests/                      # 18 module kiểm thử Backend (111 tests)
│   ├── alembic.ini
│   └── requirements.txt
├── agent/                          # Windows Agent, Loopback DNS Proxy & Tray PySide6
│   ├── core/                       # Policy engine, monotonic UsageCounter, GraceController, ServerTimeGuard
│   ├── dns/                        # Loopback DNS Proxy UDP/TCP IPv4/IPv6, SafeSearch, DoH canary, catalog loader
│   ├── net/                        # PinnedHTTPSClient (SPKI SHA-256) & WebSocket command notify
│   ├── sync/                       # SQLite outbox/requests/commands/signed policy cache, DPAPI credentials, worker
│   ├── tray/                       # PySide6 System Tray UI, IPC client, fail-stop guard, NT1-NT4 dialogs
│   ├── windows/                    # LocalSystem Service, helper Named Pipe, process/hash blocker, DNS driver, DEPLOYMENT.md
│   ├── spikes/                     # 4 spike kỹ thuật Windows độc lập (dry-run mặc định)
│   ├── tests/                      # 44 module kiểm thử Agent/DNS/Tray (247 tests)
│   └── requirements.txt
├── dashboard/                      # Web Dashboard (React 19 + TypeScript 5.7 + Vite 6)
│   ├── src/                        # 9 trang (Login, Overview, Children/Devices, Apps/Schedule, Requests, Commands, Reports, WebFilter, Profiles), Demo/HTTP client, CSV export, 27 Vitest tests
│   └── e2e/                        # 8 Playwright Firefox specs (24 Demo + 1 Live FastAPI)
├── contracts/                      # JSON Schema Draft 2020-12, fixtures, Ed25519 policy_signing, telemetry & 220-domain catalog
├── tests/                          # Chỉ mục tập trung trỏ về các bộ kiểm thử nguồn (README.md)
├── scripts/                        # 41 script: check_structure, quick_start_lab, build/install/cleanup Agent, observer M1-M6, xuất báo cáo, VM harness
├── deploy/                         # Dockerfile, docker-compose.yml, nginx.conf, .env.example, README.md
├── demo/                           # Kịch bản trình diễn & phân cảnh quay video 5-7 phút
├── docs/                           # Tài liệu nộp chính & tài liệu kỹ thuật (xem docs/README.md)
│   ├── BaoCao.docx                 # Báo cáo tổng hợp đồ án (tạo từ scripts/build_baocao_docx.py)
│   ├── BaoCaoKyThuatMang.pdf       # Phụ lục kỹ thuật hệ thống và mạng M1-M6 (nguồn: BaoCaoKyThuatMang.md)
│   ├── DoAn_UD_QL_SD_PC_TreEm.pdf  # Đề bài chính thức của đồ án
│   ├── PRIVACY.md                  # Chính sách quyền riêng tư & bản cho trẻ
│   ├── THREATMODEL.md              # Mô hình mối đe dọa STRIDE (12 mục) & checklist ASVS
│   ├── AI_USAGE.md                 # Khai báo và nhật ký sử dụng công cụ AI
│   ├── REQUIREMENTS_TRACEABILITY.md# Ma trận truy vết yêu cầu F1-F5, NT1-NT6, M1-M6
│   ├── design/                     # SRS, ARCHITECTURE, KIEN_TRUC_TONG_HOP, ERD, API, POLICY_RULES, DECISIONS
│   ├── guides/                     # BACKEND_GUIDE, HuongDanThucNghiemM1-M6, UI_UX_TEST_PLAN
│   ├── management/                 # PHAN_CONG, PROGRESS, PROJECT_BRIEF, KHOI_DONG_NHOM
│   ├── adr/                        # Architectural Decision Records (ADR-0001, ADR-0002)
│   ├── evidence/                   # Bằng chứng kiểm thử tự động, VM lab & thực nghiệm M1-M6
│   ├── hcmus-report/               # Mã nguồn LaTeX mẫu HCMUS & bản xuất BaoCao_OpenGuardKids_HCMUS (.pdf/.docx)
│   └── reference/                  # 9 ảnh prototype tham chiếu từ đề bài
├── .github/                        # Mẫu issue/PR và GitHub Actions kiểm tra cấu trúc (structure.yml)
├── CONTRIBUTING.md                 # Quy trình làm việc nhóm & nguyên tắc viết tài liệu
├── pytest.ini                      # Cấu hình pytest (testpaths = server/tests agent/tests)
├── requirements-dev.txt            # Tổng hợp dependencies chạy server + agent + test
└── run_demo.bat                    # Khởi chạy nhanh Dashboard chế độ Demo trên Windows
```

---

## 6. Hiện trạng hoàn thiện, kiểm thử & phần còn mở

### Kết quả kiểm thử tự động mới nhất

Chạy kiểm chứng trên môi trường sạch (Windows x64, CPython `3.13.18`, Node.js / Vite `6.1.1`, `QT_QPA_PLATFORM=offscreen`, đối chiếu nhánh `main` sau mốc commit `a5490c4` ngày 30/12/2026):

| Bộ kiểm thử | Lệnh chạy | Kết quả |
|---|---|---|
| Cấu trúc & liên kết Markdown | `python scripts/check_structure.py` | **PASS** (15 thư mục bắt buộc, 6 tài liệu bắt buộc, 9 ảnh tham chiếu, 0 liên kết hỏng) |
| Alembic Migrations | `alembic -c server/alembic.ini upgrade head` | **PASS** (7/7 migration: `20261123_001` → `20261229_007`) |
| Python Backend (`server/tests/`) | `pytest server/tests -q` | **111/111 PASS** (0 lỗi, 0 skip) |
| Python Agent, DNS & Tray (`agent/tests/`) | `pytest agent/tests -q` | **247/247 PASS** (0 lỗi, 0 skip) |
| Dashboard Unit (`vitest`) | `npm test` | **27/27 PASS** (`validation.test.ts` 14 + `regressions.test.ts` 13) |
| Dashboard Typecheck & Build | `npm run typecheck` & `npm run build` | **PASS** (`tsc --noEmit` + Vite production bundle `343.08 kB` / `96.77 kB` gzip) |
| Dashboard E2E (`dashboard/e2e/`) | `npx playwright test --reporter=list` | **25/25 PASS** (24 Demo + 1 Live FastAPI 8 chặng — ghi nhận mốc 29/12 trong [ch7_kiemthu.tex](docs/hcmus-report/content/ch7_kiemthu.tex)) |

### Trạng thái theo phân hệ & Phụ lục M1–M6

| Hạng mục | Đã hoàn thiện & có bằng chứng | Phần còn mở / giới hạn cần lưu ý |
|---|---|---|
| **Backend, Contracts & DNS Core** | Đủ API v1 & schema Draft 2020-12 cho F1–F5: 7 migration, 9 loại sự kiện F3.1, Top 10 allowed+blocked, đồng bộ `quota.py`, auto-retention 90 ngày, audit IP/diff, per-IP rate limit, AES-256-GCM at-rest, 220 miền + 5 DoH + Firefox canary; 111 server tests PASS | Nghiệm thu chạy thực tế Docker Compose + Nginx TLS và xoay chứng chỉ SPKI live |
| **Windows Agent & Tray** | Service LocalSystem, helper Named Pipe ACL, chặn app theo tên/SHA-256, khóa ngoài lịch không chờ 60s, quản lý kết nối khi bật/tắt lọc web, DNS/SafeSearch/restore adapter, fail-stop mã `78`, bản vá khởi tạo Qt6; 247 agent/tray tests PASS | Nghiệm thu trực tiếp trên Windows VM cho ca fail-stop mã `78` native, khóa ngoài lịch bằng đồng hồ bấm tay (`≤ 5s`) và ranh giới ngoại tuyến 7 ngày (D09) |
| **Dashboard Web** | 9 trang đầy đủ (Demo & API thật), hỗ trợ mobile, `child-view`, xuất CSV an toàn công thức, 3 template theo độ tuổi, 27 Vitest + 25 Playwright E2E | Cập nhật ảnh chụp kết quả kiểm thử tổng hợp nếu cần bổ sung gói nộp cuối |
| **Thực nghiệm M1–M6** | Đã có [BaoCaoKyThuatMang.pdf](docs/BaoCaoKyThuatMang.pdf) và dữ liệu gốc trong `docs/evidence/M1/`–`M6/`: M1 Wireshark (`dns-block.pcapng` + 4 ảnh) & F2 cổng 53 (`50/50` chặn, `0/20` chặn nhầm), M2 bảng so sánh 4 phương án, M3 9 probe VM + proxy loopback + 5 ảnh, M4 30 mẫu CPU/RAM/DNS & 30 lượt Lưu Dashboard (`P50 = 8,751s`, `P95 = 14,500s`, `max = 19,001s`), M5 ảnh API/mạng gián đoạn & khôi phục, M6 lùi giờ 3h + lượt đo 1 giờ 29/12 (`3.571s / 3.600s`, lệch `−29s` / `0,8056%`) | M4 tách riêng lệnh khẩn qua WSS thuần (không polling 1s); M5 đối chiếu UUID hàng đợi sau outage kéo dài; M6-A xác minh mốc bấm tay đến giây + Helper ổn định ở phút 60 và 3 ca M6-B (`Win+L` 120s, Idle 420s, Sleep S3) |
| **Báo cáo & Video Demo** | Đã có [docs/BaoCao.docx](docs/BaoCao.docx), [docs/BaoCaoKyThuatMang.pdf](docs/BaoCaoKyThuatMang.pdf), bản LaTeX/PDF/DOCX mẫu HCMUS tại [docs/hcmus-report/](docs/hcmus-report/main.tex) và [kịch bản demo](demo/KichBanQuayDemo.md) | Chưa ghi hình và đưa tệp `demo/video.mp4` (5–7 phút) vào kho mã |

Chi tiết từng lần kiểm thử và mốc lịch sử xem tại [docs/management/PROGRESS.md](docs/management/PROGRESS.md), [docs/evidence/README.md](docs/evidence/README.md) và [agent/windows/CHECKLIST.md](agent/windows/CHECKLIST.md).

---

## 7. Danh mục tài liệu & sản phẩm bàn giao

| Tài liệu | Nội dung |
|---|---|
| [agent/windows/DEPLOYMENT.md](agent/windows/DEPLOYMENT.md) | Hướng dẫn triển khai đầy đủ trên Windows (Demo, HTTPS lab, Agent/Tray/DNS, 32 ca nghiệm thu, backup/restore) |
| [docs/DoAn_UD_QL_SD_PC_TreEm.pdf](docs/DoAn_UD_QL_SD_PC_TreEm.pdf) | Đề bài chính thức của đồ án (12 trang) |
| [docs/BaoCao.docx](docs/BaoCao.docx) | Báo cáo tổng hợp đồ án (bản nộp chính) |
| [docs/hcmus-report/BaoCao_OpenGuardKids_HCMUS.pdf](docs/hcmus-report/BaoCao_OpenGuardKids_HCMUS.pdf) | Báo cáo đồ án biên soạn theo mẫu LaTeX HCMUS (kèm bản `.docx` và mã nguồn `.tex`) |
| [docs/BaoCaoKyThuatMang.pdf](docs/BaoCaoKyThuatMang.pdf) | Phụ lục kỹ thuật hệ thống và mạng M1–M6 (nguồn Markdown: [docs/BaoCaoKyThuatMang.md](docs/BaoCaoKyThuatMang.md)) |
| [docs/REQUIREMENTS_TRACEABILITY.md](docs/REQUIREMENTS_TRACEABILITY.md) | Ma trận truy vết yêu cầu F1–F5, NT1–NT6 và M1–M6 |
| [docs/PRIVACY.md](docs/PRIVACY.md) | Chính sách quyền riêng tư, lưu trữ 90 ngày và bản giải thích cho trẻ |
| [docs/THREATMODEL.md](docs/THREATMODEL.md) | Mô hình mối đe dọa STRIDE (12 mối đe dọa) & checklist ASVS |
| [docs/AI_USAGE.md](docs/AI_USAGE.md) | Khai báo công cụ AI, phạm vi hỗ trợ và quy trình kiểm chứng của 3 thành viên |
| [docs/README.md](docs/README.md) | Chỉ mục toàn bộ tài liệu thiết kế (`design/`), hướng dẫn (`guides/`), quản lý (`management/`), `adr/`, `evidence/` và `reference/` |
| [contracts/README.md](contracts/README.md) | Hợp đồng dữ liệu JSON Schema Draft 2020-12, Ed25519 và catalog 220 tên miền |
| [demo/README.md](demo/README.md) | Điều kiện chuẩn bị và phân cảnh quay video demo 5–7 phút |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Quy trình làm việc nhóm, quy ước nhánh/PR và nguyên tắc viết tài liệu |

---

## 8. Thành viên & phân công

| Thành viên | MSSV | Phân hệ phụ trách chính | Tài liệu module |
|---|---|---|---|
| **TV1 — Trần Hoàng Huy Anh** | `25122061` | Backend FastAPI, SQLite/Alembic (`001`–`007`), xác thực/CSRF/rate-limit, AES-256-GCM, contracts, DNS core & catalog 220 miền, Docker/Nginx | [server/README.md](server/README.md), [contracts/README.md](contracts/README.md), [deploy/README.md](deploy/README.md) |
| **TV2 — Hoàng Ngọc Nhật Khiêm** | `25122073` | Agent core/counter/clock, Windows Service & Helper IPC, đồng bộ HTTPS/WSS & `quota.py`, DNS driver/SafeSearch Windows, đóng gói PyInstaller, thực nghiệm VM M1 & M3–M6 | [agent/README.md](agent/README.md), [agent/windows/README.md](agent/windows/README.md), [scripts/README.md](scripts/README.md) |
| **TV3 — Nguyễn Đình Ngọc Khoa** | `25122075` | Dashboard React/TypeScript (9 trang, `child-view`, CSV), Tray PySide6, Playwright E2E, vá lỗi tích hợp, nâng cấp bộ cài DNS/DoH, tổng hợp báo cáo & kịch bản demo | [dashboard/README.md](dashboard/README.md), [agent/tray/README.md](agent/tray/README.md), [demo/README.md](demo/README.md) |

Chi tiết đầu việc, người review và lịch dự kiến (kế hoạch nội bộ 5 tuần 26/10–29/11/2026 trên khung môn học 6 tuần) xem tại [docs/management/PHAN_CONG.md](docs/management/PHAN_CONG.md).

---

## 9. Phạm vi công nghệ & giới hạn trung thực

- **Ngăn xếp kỹ thuật:** Python `3.13` (FastAPI `0.128`, SQLAlchemy `2.0`, Alembic `1.17`, SQLite WAL, `argon2-cffi`, `cryptography` Ed25519 + AES-256-GCM, `dnslib`, `pywin32`, `psutil`, PySide6 `6.12`), React `19` + TypeScript `5.7` + Vite `6.1` + Vitest `3.0` + Playwright, Docker Compose + Nginx `1.28-alpine`.
- **Phạm vi triển khai:** Tập trung kịch bản một máy Windows, một phiên trẻ Standard User, hạn mức tính theo từng thiết bị; Agent chủ động gọi HTTPS/WSS ra Backend.
- **Giới hạn kỹ thuật được thừa nhận thẳng thắn:**
  - Lọc tên miền ở user-mode qua Loopback DNS Proxy không giải mã HTTPS và không đọc URL path; lưu lượng dùng DNS trực tiếp tới IP ngoài, DoT, VPN, proxy riêng hoặc truy cập bằng IP trực tiếp vẫn có thể đi vòng bộ lọc (đã phân tích kèm bằng chứng tại mục **M3** trong [docs/BaoCaoKyThuatMang.pdf](docs/BaoCaoKyThuatMang.pdf)).
  - SafeSearch qua DNS hiện áp dụng cho `www.google.com`, chưa bao phủ toàn bộ tên miền Google theo từng quốc gia hay YouTube Restricted Mode.
  - Không tuyên bố chống được tài khoản Windows Administrator, Safe Mode hoặc khởi động từ USB; không sử dụng rootkit hay chế độ ẩn.
  - Các hướng mở rộng ngoài phạm vi hiện tại: xác thực hai yếu tố (2FA/TOTP), xuất báo cáo PDF, lọc tầng mạng WFP/egress firewall và ký số Authenticode cho bộ cài Windows.
