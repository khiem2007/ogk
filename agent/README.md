# Windows Agent, Tray và DNS

Agent là phần OGK chạy trên máy trẻ: nhận chính sách từ server, tính thời gian, áp dụng quy tắc và hiển thị trạng thái qua Tray. Phần này có đóng góp của cả ba thành viên: TV2 làm core/Windows/đồng bộ, TV1 làm DNS resolver và giao thức với server, TV3 làm giao diện Tray.

Service, helper, đồng bộ HTTPS, Tray và DNS đã được nối vào runtime Windows và thử trong VM. Các ca dài về độ chính xác bộ đếm, mất mạng và phục hồi vẫn còn mở; xem [tiến độ](../docs/management/PROGRESS.md) trước khi dùng kết quả lab để đánh giá bản hiện tại.

## Cấu trúc

- `agent/core/`: policy, counter, clock và integrity.
- `agent/dns/`: domain rules, SafeSearch DNS mapping, cache và loopback proxy; xem [DNS README](dns/README.md).
- `agent/windows/`: Service/helper, IPC, thực thi quy tắc và driver cấu hình DNS có backup/rollback.
- `agent/sync/`: event outbox, signed policy cache và command inbox SQLite; xem [sync README](sync/README.md).
- `agent/tray/`: Tray UI và IPC client.
- `agent/net/`: HTTPS có xác minh chứng chỉ/SPKI pin và thông báo lệnh qua WebSocket.
- `agent/spikes/`: các thử nghiệm Windows độc lập, dùng để học và kiểm chứng cơ chế.

## Kiểm thử

```powershell
python -m pytest agent/tests -q
```

Test core không import Windows API và không dùng `sleep` thật. DNS tests bind cổng loopback tạm thời và dùng upstream giả.

Xem [bảng phân công](../docs/management/PHAN_CONG.md) và [tiến độ thực tế](../docs/management/PROGRESS.md).
