# OpenGuard Kids (OGK)

OpenGuard Kids là ứng dụng giúp phụ huynh cùng trẻ quản lý thời gian sử dụng máy tính Windows. Phụ huynh đặt lịch và quy tắc trên web; ứng dụng trên máy trẻ hiển thị thời gian còn lại, giải thích khi bị hạn chế và cho phép gửi yêu cầu xin thêm giờ.

Hệ thống gồm Backend, Dashboard, Windows Agent, Tray và bộ lọc DNS. Agent lưu chính sách cục bộ để tiếp tục áp dụng khi mất kết nối; dữ liệu và yêu cầu được đồng bộ lại khi có mạng. OGK chỉ ghi nhận dữ liệu cần cho việc tính thời gian và báo cáo, không thu nội dung riêng tư hay chạy ở chế độ ẩn.

## Chọn cách chạy

1. **Xem giao diện** trên Windows có Node.js và npm bằng [run_demo.bat](run_demo.bat). Dữ liệu Demo chỉ dùng thử, không cài dịch vụ hay thay đổi DNS.
2. **Thử hệ thống thật** trên máy Windows lab theo [hướng dẫn cài đặt](agent/windows/DEPLOYMENT.md). Chạy `scripts/quick_start_lab.ps1` để phục vụ cả Dashboard và API qua HTTPS. Sau khi build Agent, dùng `scripts/quick_install_agent.ps1 -ChildAccount Child` với đúng tên tài khoản thử (mặc định tự nhận diện adapter DNS chính và tắt tạm chính sách DoH của Chrome/Edge có sao lưu; thêm `-SkipDns` hoặc `-SkipBrowserDoh` nếu muốn bỏ qua). Dùng `scripts/quick_cleanup.ps1` để gỡ Agent và khôi phục lại DNS cùng chính sách DoH. Dữ liệu máy chủ lab vẫn được giữ.
3. **Trình diễn khi bảo vệ** theo [kịch bản demo](demo/README.md). Khi thử lọc web, kiểm tra WARP/VPN, Secure DNS và bộ nhớ đệm trình duyệt theo hướng dẫn lab. Khôi phục thiết lập sau khi thử.

## Chức năng chính

- Đăng nhập, quản lý hồ sơ trẻ và ghép thiết bị bằng mã dùng một lần.
- Đặt lịch theo tuần, hạn mức mỗi ngày và quy tắc cho ứng dụng.
- Lọc tên miền theo danh mục, bảo vệ các trang cần thiết và hỗ trợ SafeSearch qua DNS.
- Hiển thị trạng thái, cảnh báo sắp hết giờ và lý do chặn ngay trên máy trẻ.
- Gửi, duyệt yêu cầu xin thêm giờ; theo dõi kết quả lệnh điều khiển từ xa.
- Xem báo cáo ngày/tuần, nhật ký thay đổi và xóa dữ liệu. Trẻ có quyền xem báo cáo của mình qua `child-view`.

## Các phần của dự án

| Phần việc | Nội dung | Phụ trách chính |
|---|---|---|
| [Backend và dữ liệu](server/README.md) | FastAPI, SQLite, xác thực, chính sách, sự kiện, yêu cầu/lệnh, báo cáo; contracts, DNS resolver và triển khai server | Thành viên 1 |
| [Windows Agent](agent/README.md) | Bộ đếm và quy tắc, Service/helper, đồng bộ, cấu hình và khôi phục DNS, đóng gói Windows | Thành viên 2 |
| [Dashboard](dashboard/README.md) và [Tray](agent/tray/README.md) | Giao diện phụ huynh/trẻ, trạng thái đồng bộ, kiểm thử luồng sử dụng, hướng dẫn và video demo | Thành viên 3 |

Cả nhóm cùng thống nhất API/IPC, kiểm thử tích hợp và hoàn thiện báo cáo. Chi tiết đầu việc, người review và lịch dự kiến nằm trong [bảng phân công](docs/PHAN_CONG.md).

## Tiến độ và phần còn mở

Theo các bản ghi đến **24/12/2026**, Backend đã có các luồng nghiệp vụ chính, tự tạo policy khi ghép máy và phục vụ Dashboard đã build; Dashboard có chế độ Demo và kết nối API thật; Agent/Tray/DNS và script cài nhanh đã tích hợp. Các đợt rà soát ngày 15–17/12 và 22/12 đã xử lý nhiều lỗi tích hợp, phân quyền `child-view`, múi giờ, telemetry chặn ứng dụng/miền và tự cấu hình DNS/DoH có hoàn tác (xem [kiểm tra hồi quy 15/12](docs/evidence/E2E-fixes-2026-12-15.md) và [báo cáo rà soát 22/12](docs/evidence/TV3-progress-and-bugfix-report-2026-12-22.md)). Hệ thống còn các ca nghiệm thu dài hạn trên Windows, triển khai Docker thực tế, hoàn thiện báo cáo Word/PDF và quay `demo/video.mp4`.

| Hạng mục | Kết quả đã ghi nhận | Cần hoàn thiện |
|---|---|---|
| Backend, contracts và DNS | Kiểm thử API/bảo mật, DNS core; luồng HTTPS và khởi tạo lab; policy v1 tự ký khi ghép máy | Review contract còn mở, Docker/Nginx thực tế, phần bắt gói và so sánh phương án trong báo cáo mạng |
| Windows Agent | Cài/enroll, Service/IPC, chặn app theo hash, DNS/SafeSearch và gỡ/cài lại đã được quan sát trong VM | Lượt kiểm thử dài 08/12 lỗi telemetry khi mất NIC; chưa đạt phép đo usage một giờ/M5, còn ca khóa dự phòng, sleep/resume và reboot |
| Dashboard và Tray | Unit tests, build, E2E Demo và E2E với FastAPI đã có kết quả | Nghiệm thu giao diện cùng Agent trên bản cuối; hoàn thiện báo cáo và quay `demo/video.mp4` |

Xem [tiến độ chi tiết](docs/PROGRESS.md), [bằng chứng kiểm thử của cả nhóm](docs/evidence/README.md) và [checklist Windows](agent/windows/CHECKLIST.md). Mỗi kết quả gắn với ngày chạy và phiên bản được thử.

## Tài liệu bắt đầu

- [Hướng dẫn triển khai và kiểm thử toàn hệ thống](agent/windows/DEPLOYMENT.md) — phần mềm cần cài, Demo, backend HTTPS/tài khoản lab, Dashboard API thật, Agent/Tray/DNS, 32 ca nghiệm thu và điều kiện đánh giá ổn định.
- [Đề bài](docs/DoAn_UD_QL_SD_PC_TreEm.pdf) và [ma trận truy vết yêu cầu](docs/REQUIREMENTS_TRACEABILITY.md).
- [Bảng phân công chi tiết, kiến thức cần học và lịch 5 tuần](docs/PHAN_CONG.md).
- [Chuẩn bị tuần đầu cho cả nhóm](docs/KHOI_DONG_NHOM.md) — Backend/contracts, Windows/core và Dashboard/UX.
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
  deploy/                 # cấu hình Compose/Nginx và env example
  docs/                   # brief, phân công, kiến trúc, ADR, ảnh, evidence
  requirements-dev.txt
  pytest.ini
  .github/                # mẫu issue/PR và kiểm tra cấu trúc
```

## Bắt đầu chạy thử

Muốn thử giao diện: chạy Dashboard với `VITE_API_MODE=demo`, không cần VM/backend. Muốn thử khóa phiên, usage hoặc DNS thật: làm theo **toàn bộ mục 4–9** của [hướng dẫn triển khai](agent/windows/DEPLOYMENT.md). Hướng dẫn đó có bước tạo tài khoản, policy đầu tiên, CA/SPKI/Ed25519 và cấu hình proxy; chỉ chạy Uvicorn + Tray riêng lẻ bên dưới chưa tạo thành hệ thống đã enrollment. VM không bắt buộc cho thao tác thủ công; bộ script kiểm thử Windows tự động có sẵn yêu cầu lab VirtualBox riêng.

Các lệnh dưới là tham khảo development/kiểm thử từng module, không thay quy trình triển khai toàn hệ thống. Kiểm tra `.venv` là CPython x64 trước khi dùng; không dùng lại venv PyPy hiện có. Thời gian tải/cài tùy máy và mạng.

### 1. Python (Server + Agent + Tray)

Yêu cầu Python 3.12–3.13 (khuyến nghị `uv`):

```powershell
uv venv .venv --python 3.13 --seed
uv pip install --python .venv\Scripts\python.exe -r requirements-dev.txt

# Khởi tạo database SQLite bằng Alembic
.venv\Scripts\python.exe -m alembic -c server/alembic.ini upgrade head

# Kiểm tra cấu trúc tài liệu và chạy unit/integration tests Python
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

# Unit tests, kiểm tra TypeScript và production build
npm test
npm run typecheck
npm run build

# Chạy Dashboard (mặc định Demo; đặt VITE_API_MODE=api để nối tới FastAPI 127.0.0.1:8000)
npm run dev

# Cài Firefox cho Playwright và chạy E2E ở chế độ Demo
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

Kế hoạch ban đầu của nhóm gồm 3 người, **5 tuần từ 26/10 đến hết 29/11/2026**, trung bình **27,2 giờ/người/tuần** (136 giờ/người). Các đợt tích hợp và kiểm thử sau mốc này được ghi trong nhật ký tiến độ; tài liệu dùng TV1–TV3 cho đến khi bổ sung tên thành viên.
Demo một máy, một phiên trẻ standard user; quota theo từng thiết bị.
Không thu URL đầy đủ, tiêu đề cửa sổ, screenshot/keylogger/tin nhắn; không có chế độ ẩn hoặc shell từ xa; không hứa chặn tuyệt đối admin/DoH/VPN.
