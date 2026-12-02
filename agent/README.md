# agent

Phụ trách: **TV2**; DNS resolver A10 do **TV1** triển khai theo contract dùng chung.

Agent Python gồm core thuần Python, Windows adapter, Tray và DNS. DNS core hiện có evaluator domain và proxy loopback UDP/TCP; chưa cài Windows service hoặc thay DNS host.

## Cấu trúc

- `agent/core/`: policy, counter, clock và integrity.
- `agent/dns/`: domain rules, SafeSearch DNS mapping, cache và loopback proxy; xem [DNS README](dns/README.md).
- `agent/windows/`: checklist, các spike và biên giao dịch B09 với fake driver; chưa có Windows DNS driver thực.
- `agent/sync/`: event outbox, signed policy cache và command inbox SQLite; xem [sync README](sync/README.md).
- `agent/tray/`: Tray UI và IPC client.

## Kiểm thử

```powershell
python -m pytest agent/tests -q
```

Test core không import Windows API và không dùng `sleep` thật. DNS tests bind cổng loopback tạm thời và dùng upstream giả.

Xem [bảng phân công](../docs/PHAN_CONG.md) và [tiến độ thực tế](../docs/PROGRESS.md).
