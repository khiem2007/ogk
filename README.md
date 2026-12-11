# OpenGuard Kids (OGK)

Đồ án quản lý thời gian và hoạt động sử dụng máy tính của trẻ trên Windows, có cấu hình từ xa và hoạt động khi mất mạng.

**Trạng thái (08/12/2026): Backend, Dashboard API thật/Demo, Tray và mã Windows Agent B01–B10 đã tích hợp; đã có bản PyInstaller được chạy trên VM hai tài khoản. TV2 chưa nghiệm thu hoàn tất.**
Lab 07/12 đã xác minh nhiều ca service/IPC/app hash/DNS/SafeSearch và lifecycle. Campaign 08/12 trên cả bản tối ưu hash và bản sửa WTS đều qua stability/latency nhưng thất bại vì telemetry trễ trong pha mất NIC; chưa đạt usage một giờ/M5. Bản WTS đã cài, [278 tests hồi quy đạt](docs/evidence/TV2-wts-regression-2026-12-08.txt); [profiler và đối chứng clock](docs/evidence/TV2-clock-and-profile-findings-2026-12-08.md) ghi helper replacement và UTC/QPC lệch lớn trong VM, chưa xác định sole root cause hoặc chốt release. Xem [checklist Windows](agent/windows/CHECKLIST.md), [tiến độ](docs/PROGRESS.md) và [audit 08/12](docs/evidence/TV2-stability-audit-2026-12-08.md). Docker/Nginx TLS thực tế, báo cáo M1–M6 cuối và `demo/video.mp4` vẫn chưa chốt. Các số test trong hướng dẫn dưới là mốc cũ; kết quả mới phải đối chiếu log evidence.

## Tài liệu bắt đầu

- [Hướng dẫn triển khai và kiểm thử toàn hệ thống](agent/windows/DEPLOYMENT.md) — phần mềm cần cài, Demo, backend HTTPS/tài khoản lab, Dashboard API thật, Agent/Tray/DNS, 32 ca nghiệm thu và điều kiện đánh giá ổn định.
- [Đề bài chính thức ngày 05/11/2026](docs/DoAn_UD_QL_SD_PC_TreEm.pdf) và [ma trận truy vết yêu cầu](docs/REQUIREMENTS_TRACEABILITY.md).
- [Bảng phân công chi tiết, kiến thức cần học và lịch 5 tuần](docs/PHAN_CONG.md).
- [Nội dung cốt lõi tuần 1 dành cho Thành viên 2](docs/TV2_TUAN_1_COT_LOI.md) — kiến thức, bài thực hành và checklist B01–B02.
- [Kế hoạch và bộ prompt hiện hành](docs/PROJECT_BRIEF.md); [bản nguồn ban đầu](docs/reference/Ke-hoach-va-prompt-OGK.original.md).
- [Lịch Calendar để gửi nhóm](docs/calendar/README.md) — 26/10–29/11/2026, file `.ics` toàn nhóm và từng thành viên.
- [Mục lục 9 ảnh tham chiếu](docs/reference/README.md).
- [SRS](docs/SRS.md), [ERD](docs/ERD.md), [API v1](docs/API.md), [kiến trúc](docs/ARCHITECTURE.md), [các điểm cần chốt](docs/DECISIONS.md), [hợp đồng tích hợp](contracts/README.md).
- [Báo cáo tổng hợp đồ án (`docs/BaoCao.docx`)](docs/BaoCao.docx), [khung báo cáo kỹ thuật mạng M1–M6](docs/BaoCaoKyThuatMang.md) và [kịch bản quay video demo](demo/README.md).
- [Quyền riêng tư](docs/PRIVACY.md), [threat model](docs/THREATMODEL.md), [khai báo AI](docs/AI_USAGE.md).
- [Quy trình làm việc nhóm](CONTRIBUTING.md), [tiến độ thực tế](docs/PROGRESS.md), [checklist Windows](agent/windows/CHECKLIST.md).

## Cấu trúc

```text
ogk/
  server/                 # app, migrations, tests, alembic.ini, requirements.txt
  dashboard/              # src, e2e
  agent/
    core/                 # policy, counter, clock, sync, outbox
    tray/                 # PySide6
    windows/              # service, helper, IPC, process, adapter DNS
    spikes/               # spike Windows chạy thủ công
    tests/                # unit tests của agent
    requirements.txt
  contracts/              # schemas và fixtures dùng chung
  scripts/                # check_structure.py, export_calendar.py
  deploy/                 # kế hoạch compose/reverse proxy; env example
  docs/                   # brief, phân công, kiến trúc, ADR, ảnh, evidence
  requirements-dev.txt
  pytest.ini
  .github/                # mẫu issue/PR và kiểm tra cấu trúc
```

## Bắt đầu chạy thử

Muốn thử giao diện: chạy Dashboard với `VITE_API_MODE=demo`, không cần VM/backend. Muốn thử khóa phiên, usage hoặc DNS thật: làm theo **toàn bộ mục 4–9** của [hướng dẫn triển khai](agent/windows/DEPLOYMENT.md). Hướng dẫn đó có bước tạo tài khoản, policy đầu tiên, CA/SPKI/Ed25519 và cấu hình proxy; chỉ chạy Uvicorn + Tray riêng lẻ bên dưới chưa tạo thành hệ thống đã enrollment. VM không bắt buộc cho thao tác thủ công; harness TV2 có sẵn yêu cầu lab VirtualBox riêng.

Các lệnh dưới là tham khảo development/kiểm thử từng module, không thay quy trình triển khai toàn hệ thống. Kiểm tra `.venv` là CPython x64 trước khi dùng; không dùng lại venv PyPy hiện có. Thời gian tải/cài tùy máy và mạng.

### 1. Python (Server + Agent + Tray)

Yêu cầu Python 3.12–3.13 (khuyến nghị `uv`):

```powershell
uv venv .venv --python 3.13
uv pip install --python .venv\Scripts\python.exe -r requirements-dev.txt

# Khởi tạo database SQLite bằng Alembic
.venv\Scripts\python.exe -m alembic -c server/alembic.ini upgrade head

# Chạy kiểm thử cấu trúc & toàn bộ 168 unit/integration tests Python
.venv\Scripts\python.exe scripts/check_structure.py
$env:QT_QPA_PLATFORM='offscreen'
.venv\Scripts\python.exe -m pytest server/tests agent/tests -q

# Khởi chạy Backend FastAPI (dev)
.venv\Scripts\python.exe -m uvicorn server.app.main:app --host 127.0.0.1 --port 8000

# Khởi chạy Tray PySide6 (trong phiên người dùng của trẻ)
.venv\Scripts\python.exe -m agent.tray.app
```

### 2. Dashboard Web & Playwright E2E

Yêu cầu Node.js 20+ và npm:

```powershell
cd dashboard
npm ci

# Unit tests (14 tests), TypeScript check & production build
npm test
npm run typecheck
npm run build

# Chạy Dashboard (mặc định Demo; đặt VITE_API_MODE=api để nối tới FastAPI 127.0.0.1:8000)
npm run dev

# Cài Firefox cho Playwright và chạy 22 E2E tests (Demo)
npx playwright install firefox
npx playwright test --reporter=list
```

Xem thêm chi tiết tại [dashboard/README.md](dashboard/README.md), [agent/tray/README.md](agent/tray/README.md) và [dashboard/e2e/README.md](dashboard/e2e/README.md).

## Phạm vi triển khai

FastAPI + SQLAlchemy + Alembic, SQLite WAL; React/TypeScript/Vite; agent Python + pywin32/psutil;
Tray PySide6; DNS loopback UDP/TCP. Agent chủ động kết nối HTTPS ra server.
MVP gồm auth/pairing, policy/quota, foreground usage, app block, request/grant, command,
offline outbox, report/audit, DNS có restore, SafeSearch qua DNS và WebSocket cho lệnh khẩn dưới 5 giây.
2FA, template tuổi, CSV và proxy HTTP(S)/WFP là mở rộng.

Kế hoạch nhóm 3 người, **5 tuần từ 26/10 đến hết 29/11/2026**, trung bình **27,2 giờ/người/tuần** (136 giờ/người); tên thành viên chưa được cung cấp nên dùng TV1–TV3.
Demo một máy, một phiên trẻ standard user; quota theo từng thiết bị.
Không thu URL đầy đủ, tiêu đề cửa sổ, screenshot/keylogger/tin nhắn; không có chế độ ẩn hoặc shell từ xa; không hứa chặn tuyệt đối admin/DoH/VPN.
