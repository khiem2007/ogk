# agent/sync

Lớp đồng bộ nối Windows Agent với Backend: nhận chính sách/lệnh, gửi sự kiện và chuyển yêu cầu của trẻ từ Tray lên server. TV2 phụ trách phía Agent, phối hợp với TV1 về API/ACK và TV3 về trạng thái hiển thị. Kết nối thật dùng `PinnedHTTPSClient` trong `agent/net/https.py`.

- `outbox.py`: lưu event vào SQLite trước khi gửi, chỉ xóa ID có ACK từ API; replay cùng ID không được đổi nội dung.
- `requests.py`: lưu yêu cầu của trẻ khi offline, gửi lại cùng request ID và chỉ xóa sau phản hồi khớp từ API.
- `policy_cache.py`: xác minh Ed25519, device ID và phiên bản trước khi lưu; xác minh lại khi đọc cache offline.
- `commands.py`: lưu lệnh trước khi thi hành, lưu kết quả trước khi ACK; xử lý lại ACK sau restart. Executor phải idempotent theo `command_id` và chỉ trả kết quả sau khi helper xác nhận tác động trên phiên trẻ.
- `cycle.py`: một chu kỳ heartbeat → kiểm tra/fetch policy → flush event/request → poll/thi hành/ACK command. Caller cung cấp phiên bản policy đã **áp dụng thật**, không lấy phiên bản cache làm ACK giả.

`worker.py` đã nối các thành phần này vào vòng đồng bộ của Service, gồm enroll/token refresh, heartbeat, thông báo WebSocket và polling dự phòng. `credentials.py` quản lý credential; `effects.py` lưu tác động lệnh. Các unit test dùng transport giả; kết quả HTTPS/Windows thật và lỗi phục hồi khi mất mạng xem trong [tiến độ](../../docs/management/PROGRESS.md) và [bằng chứng lab](../../docs/evidence/README.md). SQLite và bí mật trên máy thật cần ACL đúng cho Service.
