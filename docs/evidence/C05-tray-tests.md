# Evidence C05 — PySide6 Tray & IPC Tests

- **Task:** C05 — Always-Visible Tray UI & IPC Client
- **Status:** ✅ DONE (upgraded & verified 2026-12-03)

## Verification Command & Output

```powershell
$env:QT_QPA_PLATFORM='offscreen'
python -m pytest agent/tests/test_tray_state.py -v
# 18 passed in 0.70s (0 warnings, 0 failures)
python -m compileall -q agent/tray
# PASS
```

## Tính năng đã triển khai & kiểm chứng (`agent/tray/`)

1. **Fail-stop chống chạy ẩn (NT1 / F5.7):** `ensure_tray_available()` kiểm tra `QSystemTrayIcon.isSystemTrayAvailable()`; nếu `False` sẽ phát tín hiệu `tray_unavailable` và thoát `sys.exit(1)`.
2. **Thông báo khởi động & giải thích cấp 1 (NT1):** `OgkTrayApp` phát thông báo công khai khi chạy và cung cấp `InfoTabsDialog` 2 tab (*"Phần mềm này làm gì?"* + *"Hôm nay em dùng gì"*).
3. **IPC an toàn đa nền tảng (`ipc_client.py`):**
   - Hỗ trợ **Windows Named Pipe** (`\\.\pipe\OpenGuardKidsIpc` qua `pywin32`), POSIX Unix socket và `mock=True` cho CI.
   - Đóng gói envelope khớp `contracts/schemas/ipc_message.schema.json` (đã xác minh bằng `jsonschema` Draft 2020-12 cho `telemetry.sample`, `request.submit`, `command.result`).
   - Giới hạn kích thước `MAX_PAYLOAD_BYTES = 4096`.
   - Kiểm tra NT2 đệ quy (`assert_nt2_clean`) chặn `window_title`, `url`, `full_url`, `screenshot`, `keylog`, `device_token`, `access_token`, `refresh_token`.
4. **Hàng đợi offline bền vững SQLite (`OfflineRequestStore`):** Lưu yêu cầu `time_extension` / `app_exception` / `false_positive` bền vững qua restart, gắn nhãn `"Chưa gửi (N)"`, tự flush khi IPC kết nối lại; từ chối dán URL đầy đủ ở form báo chặn nhầm.
5. **Trạng thái Degraded (ADR-0001 / B08) & Worker nền:** `TrayState.check_staleness()` chuyển trạng thái sang `degraded` khi telemetry quá hạn; `_IPCPollWorker` chạy trên `QThread` tách khỏi GUI thread để UI không bị đơ khi dịch vụ Windows ngắt.
6. **Cảnh báo không chặn & NT4:** Chống lỗi báo hết giờ giả khi chưa nhận telemetry đầu tiên (`initialized=False`); phát cảnh báo non-blocking ở 10/5/1 phút và grace 60 giây; `BlockingDialog` và `show_block_notice()` hiển thị cả **lý do** (`ReasonCode`) và **người đặt luật** (`rule_owner`).
7. **Xác nhận thoát có phân quyền:** `_quit_with_auth()` yêu cầu mã xác nhận phụ huynh và gửi kiểm tra qua IPC, từ chối thoát khi offline hoặc sai mã.

## Giới hạn trung thực

- Kiểm thử trên Windows host dùng `QT_QPA_PLATFORM=offscreen` và mock/non-existent Named Pipe; chưa nối vào Windows Service Session 0 live của TV2 (B05/B08) trên VM sạch 2 tài khoản.
