# OpenGuard Kids — Dashboard

## Giới thiệu

Dashboard React (TypeScript + Vite) giúp phụ huynh đặt lịch, quản lý thiết bị, duyệt yêu cầu và xem báo cáo. Trẻ có chế độ `child-view` để xem dữ liệu và nhật ký của mình.

TV3 phụ trách giao diện, phối hợp với TV1 về API/xác thực/dữ liệu và TV2 về trạng thái Agent, chính sách đã áp dụng và kết quả lệnh. Dashboard có chế độ Demo dùng dữ liệu mẫu và chế độ API nối Backend thật; xem [tiến độ chung](../docs/management/PROGRESS.md) để biết phạm vi đã kiểm thử.

## Cài đặt

```bash
cd dashboard
npm install
```

## Chạy development

```bash
npm run dev
# Truy cập: http://localhost:5173
# Demo mode: không cần backend — dùng DemoOgkClient tích hợp sẵn
```

## Biến môi trường

| Variable | Mô tả | Mặc định |
|----------|--------|----------|
| `VITE_API_MODE` | `demo` (không cần server) hoặc `api` (kết nối thật) | `demo` |
| `OGK_DEV_API_TARGET` | Backend của Vite proxy `/api` (chỉ development) | `http://127.0.0.1:8000` |
| `NODE_EXTRA_CA_CERTS` | File CA PEM bổ sung cho Node khi proxy tới HTTPS lab; đặt trước khi khởi động Vite | Không đặt |

Quy trình chạy thật đầy đủ, gồm tài khoản/CA/policy đầu tiên và Agent, nằm trong [hướng dẫn triển khai toàn hệ thống](../agent/windows/DEPLOYMENT.md). Với backend HTTPS lab, dùng `OGK_DEV_API_TARGET=https://127.0.0.1:8443` và CA tương ứng; vẫn giữ TLS verification. Đây là cấu hình dev proxy, không tự triển khai frontend lên Docker/Nginx.

## Chạy Unit Tests (Vitest) & Typecheck

```bash
npm test
# 18 passed ngày 15/12/2026, gồm hồi quy múi giờ, quota và category rules
npm run typecheck
```

## Build Production

Để nối API thật, đặt `VITE_API_MODE=api` trước khi build (PowerShell: `$env:VITE_API_MODE='api'`). FastAPI tự phục vụ `dashboard/dist` khi thư mục này có `index.html`; Dockerfile đã build và copy frontend trong cùng image server. Vite vẫn dành cho development. Không đưa khóa, tài khoản hay dữ liệu lab vào `dist`.

```bash
npm run build
# Output: dist/ (~323 kB JS, ~91 kB gzip)
```

## Chạy E2E Tests (Playwright — Firefox)

```bash
# 22 ca E2E chế độ Demo (Vite tự khởi động trên 127.0.0.1:5173)
cd dashboard && npx playwright test --reporter=list

# E2E tích hợp với Backend FastAPI thật (cần server chạy ở 127.0.0.1:8000)
VITE_API_MODE=api npx playwright test --reporter=list

# Hoặc xem HTML report:
npx playwright test --reporter=html
```

## Cấu trúc thư mục

```
dashboard/
├── src/
│   ├── api/client.ts          # HttpOgkClient + DemoOgkClient
│   ├── components/            # StatusBadges, shared UI
│   ├── data/
│   │   ├── demoFixtures.ts    # Demo state (cô lập, không lẫn production)
│   │   └── domainCatalog.ts   # 200+ domain entries, NT6 protected list
│   ├── pages/                 # 8 trang chính (Login, Overview, Apps, ...)
│   ├── styles/app.css         # Sage green design system
│   ├── types/ogk.ts           # TypeScript types từ contracts/
│   └── utils/validation.ts    # Schedule/domain validation
└── e2e/                       # Playwright tests
```

## Các trang chính

| Trang | Chức năng |
|-------|-----------|
| Login | Auth với ≥10 ký tự, Demo/API toggle |
| Overview | Metric cards, weekly bar chart |
| Children & Devices | Child profiles, enrollment code 8-char/10-min |
| Apps & Schedule | Ma trận 7×48, quota, app rules, policy version |
| Requests | Duyệt/từ chối yêu cầu (atomic transition) |
| Commands | LOCK_SESSION, exemption (5-state, không "success" trước ACK) |
| Reports | Daily/weekly chart, audit log, child-view |
| Web Filter | 6 category rules, SafeSearch, NT6 protected allowlist |
| Profiles | 3 age-band templates, NT1 transparency |
