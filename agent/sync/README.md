# agent/sync

Lớp đồng bộ nối Windows Agent với Backend: nhận chính sách/lệnh, gửi sự kiện và chuyển yêu cầu của trẻ từ Tray lên server. TV2 phụ trách phía Agent, phối hợp với TV1 về API/ACK và TV3 về trạng thái hiển thị. Kết nối thật dùng `PinnedHTTPSClient` trong `agent/net/https.py`.

- `outbox.py`: lưu event vào SQLite trước khi gửi, chỉ xóa ID có ACK từ API; replay cùng ID không được đổi nội dung.
- `requests.py`: lưu yêu cầu của trẻ khi offline, gửi lại cùng request ID và chỉ xóa sau phản hồi khớp từ API.
- `policy_cache.py`: xác minh Ed25519, device ID và phiên bản trước khi lưu; xác minh lại khi đọc cache offline.
- `commands.py`: lưu lệnh trước khi thi hành, lưu kết quả trước khi ACK; xử lý lại ACK sau restart. Executor phải idempotent theo `command_id` và chỉ trả kết quả sau khi helper xác nhận tác động trên phiên trẻ.
- `cycle.py`: một chu kỳ heartbeat → kiểm tra/fetch policy → flush event/request → poll/thi hành/ACK command. Caller cung cấp phiên bản policy đã **áp dụng thật**, không lấy phiên bản cache làm ACK giả.

`worker.py` đã nối các thành phần này vào vòng đồng bộ của Service, gồm enroll/token refresh, heartbeat, thông báo WebSocket và polling dự phòng. `credentials.py` quản lý credential; `effects.py` lưu tác động lệnh. Các unit test dùng transport giả; kết quả HTTPS/Windows thật và lỗi phục hồi khi mất mạng xem trong [tiến độ](../../docs/PROGRESS.md) và [bằng chứng lab](../../docs/evidence/README.md). SQLite và bí mật trên máy thật cần ACL đúng cho Service.

## Mã hóa dữ liệu cục bộ

SQLite của Agent lưu policy, event/request outbox, command intent, grant và định danh ứng dụng của bộ đếm bằng AES-GCM; ID, trạng thái, ngày/giây và khóa tra cứu HMAC vẫn có thể đọc để đồng bộ/tính toán. Ciphertext có version/key ID; sửa ciphertext hoặc dùng sai khóa/ngữ cảnh bị từ chối. Key của Service được DPAPI machine-scope bảo vệ tại `storage-key.dpapi` trong thư mục state (ACL chỉ SYSTEM/Administrators). Hàng đợi Tray có key DPAPI user-scope riêng cạnh `requests.sqlite`, để chỉ user Windows sở hữu profile giải mã được.

Runtime từ chối mở DB hiện hữu còn plaintext hoặc schema bộ đếm cũ. Với Agent đã có dữ liệu, dừng Service và đóng Tray trước khi nâng phiên bản; tạo backup ở thư mục hạn chế quyền đọc. Chạy migration service bằng Parent Admin từ root repository:

```powershell
Stop-Service OpenGuardKidsB05
$state = Join-Path $env:ProgramData 'OpenGuardKidsB05'
$backup = Join-Path $state 'pre-encryption-backups'
python -m agent.sync.storage_migration --state-dir $state --backup-dir $backup --confirm
```

Nếu Tray đã tạo hàng đợi offline, đăng nhập Child, đảm bảo Tray đã đóng, rồi migrate queue bằng DPAPI user scope trong cùng phiên Child:

```powershell
$queue = Join-Path $env:LOCALAPPDATA 'OpenGuardKidsB05\requests.sqlite'
$backup = Join-Path $env:LOCALAPPDATA 'OpenGuardKidsB05\pre-encryption-backups'
python -m agent.sync.storage_migration --tray-database $queue --backup-dir $backup --confirm
```

Mỗi database được backup và kiểm tra trước khi cập nhật; nếu lượt migration dừng giữa nhiều file, giữ Service/Tray dừng và khôi phục từ các backup tương ứng. Backup pre-encryption còn plaintext, nên giữ trên volume mã hóa và xóa theo quy trình retention sau khi xác nhận khôi phục được. DB mới được mã hóa ngay khi ghi.
