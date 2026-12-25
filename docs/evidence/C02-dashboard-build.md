# Evidence C02 — Dashboard Build & Unit Tests

- **Task:** C02–C04, C06–C08 — React TypeScript Vite Dashboard & API Alignment
- **Status:** ✅ DONE (re-verified 2026-12-03)

## Verification Results (2026-12-03)

```text
> npm --prefix dashboard test
 ✓ src/utils/validation.test.ts (14 tests) 25ms
 Test Files  1 passed (1)
      Tests  14 passed (14)

> npm --prefix dashboard run typecheck
 tsc --noEmit  # 0 errors

> npm --prefix dashboard run build
 dist/index.html                   0.44 kB │ gzip:  0.33 kB
 dist/assets/index--s_oH684.css    6.71 kB │ gzip:  1.93 kB
 dist/assets/index-BpgD-SlT.js   322.71 kB │ gzip: 91.32 kB
 ✓ built in 748ms
```

## Phạm vi unit tests (14 tests)

- **Schedule 7×48 (`C04`):** chấp nhận slot nửa mở hợp lệ; từ chối khung giờ qua nửa đêm, trùng lặp, và rỗng.
- **Domain catalog (`C08` / `F2.3` / `NT6`):** xác minh ≥ 200 mục duy nhất (215 mục) đủ 6 nhóm nội dung, có nguồn/provenance, khóa Protected Allowlist (`tongdai111.vn`), chuẩn hóa domain và từ chối URL đầy đủ.
- **DemoOgkClient (`C03–C07`):** khởi tạo chưa đăng nhập, kiểm tra mật khẩu ≥ 10 ký tự + lockout 5 lần sai, `409 VERSION_CONFLICT`, duyệt request 1 lần (atomic) và chặn thao tác ghi ở `child-view`.
- **HttpOgkClient (`A03–A09` alignment):** tính đúng `week_start` là Thứ 2 cho mọi ngày trong tuần, serialize policy chặt theo `contracts/schemas/policy.schema.json` (`additionalProperties: false`), parse lỗi FastAPI (`detail` string & structured `409 VERSION_CONFLICT`), đọc/gửi `X-CSRF-Token`, gọi đúng `/api/v1/auth/children`, `/api/v1/enrollment-codes`, `/api/v1/devices/{id}/commands`, `/api/v1/reports/weekly`, `/api/v1/audit` phân trang và `/api/v1/children/{id}/delete-all`.

## Tech stack

- React 19.0.0 / TypeScript 5.7.3 / Vite 6.1.1 / Vitest 3.0.7 / Node.js v22.14.0
