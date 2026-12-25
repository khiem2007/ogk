# ADR-0002: WTS disconnect không đồng nghĩa khóa màn hình (D04)

- Trạng thái: **Proposed — TV3 đã review UI/Command ACK `delivered ≠ executed` (2026-12-03); còn chờ kiểm chứng Windows VM**
- Ngày: 2026-11-02
- Chủ trì: TV2

## Bối cảnh

Tray có thể bị tắt nên service cần phương án dự phòng từ Session 0. `WTSDisconnectSession` ngắt phiên khỏi trạm hiển thị, nhưng không chứng minh đã tạo trạng thái khóa theo nghĩa của UI Windows.

## Quyết định đề xuất

- Gọi kết quả API là `DISCONNECT_REQUESTED`, sau đó enumerate lại WTS để xác minh `DISCONNECTED` hoặc lỗi.
- Không phát ACK `LOCKED` chỉ vì `WTSDisconnectSession` trả về thành công.
- Tín hiệu lock/unlock phải đến từ session notification/helper và được lưu khác với connected/disconnected.
- Chỉ cho phép target phiên trẻ đã xác định bằng SessionId + SID; cấm Session 0, phiên phụ huynh và phiên hệ thống.

## Hệ quả

Command contract và UI phải phân biệt lock với disconnect. Spike hiện có guard Session 0, target và confirmation token; vẫn cần manual test trên VM với tài khoản parent Admin và child Standard trước khi ADR được Accepted.

## Hiện thực bổ sung 08/12/2026 — chưa nghiệm thu native

`agent/windows/session_control.py` xác thực caller LocalSystem Session 0, SID/token
session và tài khoản Child không thuộc Administrators trước khi yêu cầu disconnect.
Coordinator dùng monotonic để chờ 2s; kiểm tra expiry/clock trước thao tác, rồi
quan sát WTS DISCONNECTED của đúng SID trước ghi tác động bền vững và ACK
`SESSION_DISCONNECTED`. API Parent trả `result_code`; envelope lệnh gửi agent
giữ nguyên. Trạng thái `disconnected` được lưu riêng, không phát `SESSION_LOCKED`.
Intent inbox và kiểm tra phiên đã disconnected hỗ trợ crash trước commit result.

Các test guard/timer/recovery không thay cho ca native. Bộ chạy final checks đã
có ca suspend đúng helper lab và yêu cầu DISCONNECTED/ACK <5s. ADR vẫn Proposed
đến khi có bằng chứng binary đã thử và review nhóm.
