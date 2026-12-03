# OpenGuard Kids — E2E Tests (Playwright)

## Yêu cầu

- Node.js 20+, npm
- Dashboard dependencies (`cd dashboard && npm ci`)
- Playwright Firefox (`npx playwright install firefox`)

## Chạy E2E Tests

```powershell
cd dashboard

# 1. Chạy toàn bộ 22 test cases chế độ Demo (Vite tự khởi động trên 127.0.0.1:5173)
npx playwright test --reporter=list

# 2. Chạy E2E tích hợp trực tiếp với FastAPI backend thật của TV1 (cần FastAPI ở 127.0.0.1:8000)
$env:VITE_API_MODE='api'
npx playwright test --reporter=list

# Xem báo cáo HTML
npx playwright show-report
```

## Cấu hình

Xem [`dashboard/playwright.config.ts`](../playwright.config.ts):
- `baseURL`: `http://127.0.0.1:5173`
- Browser: Firefox (headless)
- Chế độ mặc định (`VITE_API_MODE=demo`): chạy 7 file (`01` → `07`, tổng 22 ca, **0 skipped**, không bỏ qua assertion)
- Chế độ tích hợp (`VITE_API_MODE=api`): chạy `08-live-api.spec.ts` kiểm chứng toàn luồng thật với FastAPI + SQLite + Ed25519 + CSRF

## Danh sách Test Cases (22 Demo + 1 Live API)

| File | Test IDs | Mô tả |
|------|----------|-------|
| `01-login.spec.ts` | T01a–T01d | Mật khẩu < 10 ký tự bị chặn; chuyển Demo/API; đăng nhập → Overview → đăng xuất; vào nhanh `child-view` |
| `02-children-pairing.spec.ts` | T02a–T02c | Tạo hồ sơ trẻ & mã ghép 8 ký tự; mã hết hạn bị từ chối; ghép 1 lần thành công & từ chối dùng lại |
| `03-schedule-policy.spec.ts` | T03a–T03b | Ma trận 7×48 (đủ 336 ô), chặn qua nửa đêm & trùng giờ, lưu tăng phiên bản; xử lý xung đột `409 VERSION_CONFLICT` |
| `04-requests.spec.ts` | T09a–T09b | Duyệt yêu cầu atomic (`pending → approved`, xóa nút duyệt tránh duyệt trùng); từ chối báo chặn nhầm |
| `05-commands.spec.ts` | T10a–T10c | `LOCK_SESSION` vào `queued` (không toast thành công sớm); `delivered ≠ executed` → `SESSION_STATE_CONFIRMED`; `expired` & `failed` |
| `06-webfilter.spec.ts` | T11a–T11c | Bảng 215 miền / 6 nhóm + tìm kiếm & lọc; NT6 khóa cứng `tongdai111.vn`; cảnh báo SafeSearch chưa xác minh lab |
| `07-reports-childview.spec.ts` | T12–T16 | `child-view` NT5 ẩn toàn bộ thao tác sửa; Delete-all 2 bước + purge; mô phỏng lỗi mạng & khôi phục; mobile `390×844` không tràn ngang; điều hướng phím `Tab` |
| `08-live-api.spec.ts` | Live API | 8 chặng liên hoàn trực tiếp với FastAPI thật của TV1 (Login/CSRF, Enrollment, Policy Ed25519 v1→v2, Request Approve, Command `LOCK_SESSION`, Reports/Audit, `child-view`, Delete-all) |
