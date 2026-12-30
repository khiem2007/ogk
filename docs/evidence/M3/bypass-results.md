# M3 – Quyền thay đổi DNS và proxy HTTP

Ngày 28/12/2026, Windows 11 build 26100, Python 3.13.14, mã DNS tại commit `836ad9f`. Xem [kết quả thô](proxy-loopback.json), [mã chạy thử](../../../scripts/m3_loopback_lab.py) và [các ca trên máy ảo ngày 07/12](../TV2-bypass-2026-12-07.json).

## Proxy HTTP trong môi trường cục bộ

Chương trình mở ba dịch vụ trên các cổng tạm thời của 127.0.0.1 gồm DNSProxyServer của OGK, proxy HTTP giới hạn ở hai URL thử và máy chủ HTTP. Luật chặn bắt buộc áp dụng cho `blocked.example.test`. Bộ phân giải phía sau OGK và bảng ánh xạ độc lập của proxy đều dùng dữ liệu thử cục bộ. Chương trình kiểm tra mã giao dịch DNS và nội dung phản hồi HTTP theo từng tên miền.

| Đường truy cập | blocked.example.test | allowed.example.test |
|---|---|---|
| Trước khi dùng proxy, hỏi OGK qua UDP | NXDOMAIN, không gửi HTTP | NOERROR, HTTP 200 |
| Qua proxy HTTP có bảng ánh xạ riêng | HTTP 200 | HTTP 200 |
| Sau khi bỏ proxy, hỏi lại OGK qua UDP | NXDOMAIN, không gửi HTTP | NOERROR, HTTP 200 |

Chỉ miền đối chứng được chuyển đến bộ phân giải phía sau OGK, tổng cộng hai lần. Trong pha proxy, trường `ogk_dns` là `null` vì chương trình gửi yêu cầu HTTP thẳng tới proxy. Proxy tự xác định đích nên luật DNS cục bộ không chặn được yêu cầu đó. Có thể giảm rủi ro bằng cách quản lý cấu hình proxy và các kết nối ra ngoài trong mạng lab.

Lượt chạy lại cho kết quả trùng cả 6 quan sát trong bảng. Đây là phép thử tích hợp bằng socket thật với dữ liệu tên miền cố định. Phép thử chưa xác nhận hành vi của trình duyệt, VPN, bộ điều hợp Windows hay dịch vụ Agent trong phiên Child.

Đợt kiểm thử hồi quy cùng ngày đạt 34/34 ca trong 6,51 giây với bốn tệp thuộc `agent/tests` gồm `test_dns_adapter.py`, `test_windows_dns_driver.py`, `test_dns_proxy.py` và `test_session_dns.py`. Các ca tự động này không đo quyền chỉnh DNS của tài khoản Windows thực.

## Quyền đổi DNS của bộ điều hợp

Chưa thử. VirtualBox không liệt kê máy ảo đã đăng ký. Máy hiện tại chưa có phiên Child với Agent hoạt động để quan sát yêu cầu nâng quyền. Kết quả truy vấn trực tiếp ngày 07/12 không xác định quyền chỉnh sửa bộ điều hợp. Cần kiểm tra theo [quy trình M3](../../guides/HuongDanThucNghiemM1-M6.md#quyền-đổi-dns-thủ-công) trong phiên Child tiêu chuẩn.

## Chạy lại từ thư mục gốc

Trong môi trường Python có các thư viện của Agent, chạy lệnh sau để in JSON ra màn hình. Các dịch vụ tạm đóng khi kết thúc. Cấu hình DNS và proxy Windows được giữ nguyên.

```powershell
.\runtime\test-venv\Scripts\python.exe -m scripts.m3_loopback_lab
```
