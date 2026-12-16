# agent/windows

Phần tích hợp Windows do TV2 phụ trách, nối core và đồng bộ với Backend của TV1, Tray của TV3 và DNS resolver dùng chung. Service chạy bằng LocalSystem; helper chạy trong đúng phiên trẻ và trao đổi qua Named Pipe có kiểm soát quyền.

`dns_adapter.py` cung cấp biên giao dịch DNS: preflight, backup, apply, xác minh, rollback và restore theo adapter GUID. `dns_driver.py` bổ sung driver PowerShell thật, kiểm tra proxy UDP/TCP qua IPv4/IPv6 và nguồn DHCP/static. Apply/restore DHCP và static đã chạy trong VM; `dns_lifecycle.py` nối giao dịch này vào service, phục hồi backup sau crash và chỉ xác nhận policy sau khi DNS/cache sẵn sàng. `scripts/windows_dns_lab.py` giữ file phục hồi khi có lỗi.

`process_rules.py` lọc ứng dụng bị chặn bằng tên executable hoặc SHA-256 sau khi kiểm tra SID, session, PID được bảo vệ và tên tiến trình hệ thống. Đây là bộ chọn thuần Python; thao tác kết thúc process phải đọc lại identity/creation time ngay trước khi thi hành và chỉ được kiểm chứng trên VM với app demo.

LocalSystem service, helper/Tray đúng SID/session, Named Pipe có ACL và xác thực PID, process enforcement và recovery đã được tích hợp cho B05. Xem [hướng dẫn B05](B05.md) và [bằng chứng VM](../../docs/evidence/B05-windows-service-2026-12-06.md).

B06–B10 đã có luồng tích hợp: `coordinator.py` điều phối engine/counter/grace và tác động lệnh; `agent/sync/worker.py` chạy HTTPS/WSS ngoài vòng thực thi; credential dùng DPAPI, policy có chữ ký, request/event/command/grant lưu bền vững. Hướng dẫn build, cài, enroll, phục hồi DNS và gỡ tại [DEPLOYMENT.md](DEPLOYMENT.md). Kết quả nghiệm thu phải đối chiếu bằng chứng, không suy ra từ việc đã có mã.

`process_executor.py` giữ process handle, kiểm tra lại SID/session/creation time và SHA-256 trước khi kết thúc app, từ chối process critical và executable trong Windows. Executor đã nối vào service B05 với rule do admin cấu hình; VM đã xác minh chặn app demo đổi tên và giữ nguyên app Parent/Windows.
