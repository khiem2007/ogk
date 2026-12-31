# Kiểm thử tự động — OpenGuard Kids (OGK)

Để giữ một nguồn sự thật duy nhất (không sao chép trùng lặp mã kiểm thử giữa nhiều thư mục), toàn bộ kiểm thử tự động của OGK được đặt gắn với từng phân hệ và tổng hợp chỉ mục tại đây.

## 1. Danh mục các bộ kiểm thử

| Phân hệ | Đường dẫn nguồn | Công cụ | Quy mô hiện có | Phạm vi chính |
|---|---|---|---|---|
| **Backend & Database** | [server/tests/](../server/tests/) (18 module + `conftest.py`) | `pytest` | **111 tests** | SQLite WAL/FK, 7 Alembic migration (`001`–`007`), auth/CSRF/per-IP rate limit, AES-256-GCM at-rest, enrollment, Ed25519 policy, 9 loại sự kiện F3.1 + dedup/ACK, đồng bộ `quota.py`, báo cáo Top 10 allowed/blocked, tự động dọn 90 ngày, backup/restore, TLS/WSS live |
| **Windows Agent, DNS & Tray** | [agent/tests/](../agent/tests/) (44 module) | `pytest` | **247 tests** | Core engine/clock/counter/grace (`OUTSIDE_SCHEDULE` không chờ 60s), DNS proxy UDP/TCP & 220 miền + 5 DoH + Firefox canary + SafeSearch, HTTPS SPKI pinning, SQLite outbox/requests/commands, Windows coordinator/IPC/process/firewall/DNS driver, PySide6 Tray (`offscreen`, NT1–NT4, fail-stop mã 78) |
| **Dashboard Unit & Regressions** | [dashboard/src/utils/validation.test.ts](../dashboard/src/utils/validation.test.ts), [regressions.test.ts](../dashboard/src/utils/regressions.test.ts) | `vitest` | **27 tests** | Ma trận lịch 7×48, danh mục 220 miền & NT6, bật/tắt lọc web, xuất CSV chống tiêm công thức, múi giờ địa phương, xử lý lỗi API |
| **Dashboard E2E (Playwright)** | [dashboard/e2e/](../dashboard/e2e/) (8 spec) | Playwright (Firefox) | **25 kịch bản** (24 Demo + 1 Live FastAPI 8 chặng) | Toàn bộ luồng T01–T16 (đăng nhập, ghép thiết bị, lịch 7×48, yêu cầu, lệnh, lọc web 6 nhóm & NT6, báo cáo/audit, `child-view`, mobile, tích hợp API thật) |

Cấu hình discovery mặc định của Python nằm tại [pytest.ini](../pytest.ini) (`testpaths = server/tests agent/tests`).

## 2. Lệnh chạy kiểm thử

### Kiểm tra cấu trúc và liên kết tài liệu

```powershell
python scripts/check_structure.py
```

### Python (Server + Agent + Tray)

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
.venv\Scripts\python.exe -m pytest server/tests agent/tests -q
```

### Dashboard (Unit, Typecheck, Build và E2E)

```powershell
cd dashboard
npm ci
npm test
npm run typecheck
npm run build

# E2E chế độ Demo (24 kịch bản trên Firefox)
npx playwright install firefox
npx playwright test --reporter=list
```

Xem chi tiết hướng dẫn chạy E2E (gồm chế độ Live API `08-live-api.spec.ts`) tại [dashboard/e2e/README.md](../dashboard/e2e/README.md) và bằng chứng kiểm thử tại [docs/evidence/README.md](../docs/evidence/README.md).
