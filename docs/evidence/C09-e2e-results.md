# Evidence C09 — E2E Playwright Results (Demo + Live FastAPI API)

- **Task:** C09 — Playwright E2E, Accessibility, Network Error & Live API Integration
- **Status:** ✅ PASSED (verified 2026-12-03, 0 failed, 0 skipped)

## Khắc phục lỗi handoff từ A12

- Trước 03/12/2026 (báo cáo trong [A12-backend-review.md](A12-backend-review.md)), toàn bộ 17 E2E tests bị lỗi timeout tại `input[type="password"]` vì `DemoOgkClient` tự động đăng nhập sẵn và các spec không dùng `fixtures.ts` mà còn lạm dụng `.catch(() => false)` / `test.skip()`.
- Đã sửa `DemoOgkClient` khởi tạo ở trạng thái chưa đăng nhập mặc định (`startAuthenticated = false`), chuẩn hóa toàn bộ 7 spec sử dụng `dashboard/e2e/fixtures.ts`, xóa sạch `test.skip()` và `.catch(() => false)`, và bổ sung spec `08-live-api.spec.ts` chạy trực tiếp với FastAPI backend thật của TV1.

## 1. Kết quả Demo Mode E2E (Firefox 159.0)

- **Lệnh chạy:** `cd dashboard && npx playwright test --reporter=list`
- **Kết quả:** **22 passed, 0 failed, 0 skipped (20.4s)**

| File | Test IDs | Số ca | Trạng thái |
|---|---|---|---|
| `01-login.spec.ts` | T01a (mật khẩu <10 ký tự), T01b (chuyển Demo/API), T01c (login → Overview → logout), T01d (`child-view` quick login) | 4 | ✅ PASS |
| `02-children-pairing.spec.ts` | T02a (tạo trẻ + mã ghép 8 ký tự), T02b (mã hết hạn bị từ chối), T02c (ghép thành công 1 lần + từ chối replay) | 3 | ✅ PASS |
| `03-schedule-policy.spec.ts` | T03a (ma trận 7×48 = 336 ô, chặn qua nửa đêm & trùng, lưu v3→v4), T03b (`409 VERSION_CONFLICT`) | 2 | ✅ PASS |
| `04-requests.spec.ts` | T09a (duyệt atomic + ẩn nút tránh duyệt trùng), T09b (từ chối báo chặn nhầm) | 2 | ✅ PASS |
| `05-commands.spec.ts` | T10a (`LOCK_SESSION` → `queued`, không toast thành công giả), T10b (`delivered ≠ executed` → `SESSION_STATE_CONFIRMED`), T10c (`expired` & `failed`) | 3 | ✅ PASS |
| `06-webfilter.spec.ts` | T11a (215 mục / 6 nhóm + tìm kiếm/lọc), T11b (NT6 `tongdai111.vn` khóa không thể chặn), T11c (cảnh báo SafeSearch chưa xác minh lab) | 3 | ✅ PASS |
| `07-reports-childview.spec.ts` | T12 (`child-view` NT5 ẩn nút sửa), T13 (Delete-all 2 bước + purge), T14 (lỗi mạng + khôi phục), T15 (mobile 390×844 không tràn ngang), T16 (điều hướng phím Tab) | 5 | ✅ PASS |

## 2. Kết quả Live Backend Integration E2E (`08-live-api.spec.ts`)

- **Môi trường:** FastAPI thật (`server.app.main:app`, cổng `127.0.0.1:8000`) + Alembic upgrade head (`20261128_005`) + SQLite WAL + Ed25519 signing + Argon2id + Vite proxy (`VITE_API_MODE=api`) + Firefox thật.
- **Kết quả:** **1 passed (8 chặng liên hoàn trong 3.3s, 0 lỗi console/API)**

1. `POST /api/v1/auth/login` — xác thực Argon2id, nhận cookie `HttpOnly` và `X-CSRF-Token`.
2. `POST /api/v1/enrollment-codes` — tạo mã ghép 8 ký tự hợp lệ kèm CSRF.
3. `GET` & `PUT /api/v1/devices/{id}/policy` — tải snapshot ký số `Ed25519`, thêm khung giờ và lưu `v1 → v2` qua `If-Match`.
4. `POST /api/v1/requests/{id}/decision` — duyệt yêu cầu thật và tạo `Grant` trong SQLite.
5. `POST /api/v1/devices/{id}/commands` — tạo lệnh `LOCK_SESSION` hợp lệ với `expires_at` & `dedup_key` ở trạng thái `queued`.
6. `GET /api/v1/reports/weekly?week_start=<Monday>`, `/reports/daily` & `/audit` — hiển thị đúng usage (`Scratch Desktop`), block (`blocked.example.test`) và audit phân trang.
7. `POST /api/v1/auth/logout` → đăng nhập `child-view` thật — hiển thị cùng báo cáo & audit (NT5), không lỗi `403` trên endpoint chỉ dành cho parent.
8. `POST /api/v1/children/{id}/delete-all` — xóa dữ liệu server và đưa lệnh `DELETE_ALL_DATA` vào hàng đợi agent.
