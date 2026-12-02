# agent/sync

Phụ trách: **TV2**. Các module này là biên đồng bộ cục bộ, dùng `PinnedHTTPSClient` của `agent/net/https.py` làm transport khi chạy thật.

- `outbox.py`: lưu event vào SQLite trước khi gửi, chỉ xóa ID có ACK từ API; replay cùng ID không được đổi nội dung.
- `requests.py`: lưu yêu cầu của trẻ khi offline, gửi lại cùng request ID và chỉ xóa sau phản hồi khớp từ API.
- `policy_cache.py`: xác minh Ed25519, device ID và phiên bản trước khi lưu; xác minh lại khi đọc cache offline.
- `commands.py`: lưu lệnh trước khi thi hành, lưu kết quả trước khi ACK; xử lý lại ACK sau restart. Executor phải idempotent theo `command_id` và chỉ trả kết quả sau khi helper xác nhận tác động trên phiên trẻ.
- `cycle.py`: một chu kỳ heartbeat → kiểm tra/fetch policy → flush event/request → poll/thi hành/ACK command. Caller cung cấp phiên bản policy đã **áp dụng thật**, không lấy phiên bản cache làm ACK giả.

Đây là các thành phần thử được bằng fake transport. Chưa có vòng chạy service định kỳ, enroll/token refresh, heartbeat hẹn giờ 60 giây, WebSocket notify và Windows command executor. Việc mở SQLite/khóa bí mật trên máy thật cần ACL đúng SID service.
