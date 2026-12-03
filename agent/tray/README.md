# OpenGuard Kids — Tray Agent Module

## Mô tả

`agent/tray/` là ứng dụng PySide6 chạy trong session của trẻ, hiển thị icon trên system tray bar.
Đây là giao diện duy nhất trẻ nhìn thấy và tương tác trực tiếp.

## Kiến trúc

```
agent/tray/
├── __init__.py      # Package marker
├── models.py        # TrayState, ADR-0001 degraded staleness, NT4 explanations, SQLite OfflineRequestStore
├── ipc_client.py    # IPCClient — Windows Named Pipe (\\.\pipe\OpenGuardKidsIpc), POSIX socket & mock
├── app.py           # OgkTrayApp (PySide6) — non-blocking QThread IPC worker, fail-stop guard, RequestDialog
└── README.md        # (tài liệu này)
```

## Cài đặt

```powershell
uv venv .venv --python 3.13
uv pip install --python .venv\Scripts\python.exe -r agent/requirements.txt
```

## Chạy (development)

```powershell
$env:QT_QPA_PLATFORM='offscreen'
.venv\Scripts\python.exe -m agent.tray.app   # headless/CI
# hoặc bình thường trên Windows (có system tray)
.venv\Scripts\python.exe -m agent.tray.app
```

## Chạy Tests

```powershell
$env:QT_QPA_PLATFORM='offscreen'
.venv\Scripts\python.exe -m pytest agent/tests/test_tray_state.py -v
```

Kết quả thực tế (03/12/2026): **18 passed, 0 warnings**

## Quy tắc bắt buộc

| Rule | Mô tả |
|------|--------|
| **NT1** | Tab "Phần mềm này làm gì?" dùng ngôn ngữ cấp 1 tiếng Việt; thông báo khởi động công khai |
| **NT2** | Chặn đệ quy `window_title`, `url`, `full_url`, `screenshot`, `keylog`, `device_token`, `access_token`, `refresh_token`; form báo chặn nhầm từ chối URL đầy đủ |
| **NT3** | Gửi yêu cầu chuẩn hợp đồng (`time_extension`, `app_exception`, `false_positive`); hàng đợi offline bền vững SQLite hiển thị `"Chưa gửi (N)"` |
| **NT4** | Mọi hộp thoại/thông báo khóa/chặn hiển thị rõ mã lý do (`ReasonCode`) và người đặt luật (`rule_owner`) |
| **ADR-0001** | Tự chuyển trạng thái sang `degraded` khi telemetry quá hạn hoặc mất kết nối dịch vụ; không làm treo GUI nhờ `QThread` |
| **Tray guard** | Nếu `QSystemTrayIcon.isSystemTrayAvailable()` = False → emit `tray_unavailable` và `sys.exit(1)` (không chạy ẩn) |

## Luồng hoạt động

1. `OgkTrayApp` khởi động → kiểm tra tray availability
2. `QTimer` 1 giây: giảm `remaining_seconds`, tính `warning_level`
3. Ngưỡng cảnh báo: 10 phút → 5 phút → 1 phút → grace 60s → `BlockingDialog`
4. `IPCClient._poll_ipc()`: nhận `telemetry.sample` từ agent core → cập nhật state
5. Nhận `command.lock` → `manual_lock = True` → hiện `BlockingDialog`
6. Trẻ click "Xin thêm giờ" → `RequestDialog` → gửi `request.submit` IPC
   - Nếu offline: enqueue → hiện "Chưa gửi" → flush khi reconnect
