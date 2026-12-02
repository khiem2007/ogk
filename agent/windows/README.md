# agent/windows

Phụ trách: **TV2**.

LocalSystem service, helper đúng SID/session, named pipe ACL, process enforcement, phục hồi helper và adapter DNS.

`dns_adapter.py` cung cấp biên giao dịch DNS có fake driver để kiểm thử preflight, backup, apply, xác minh, rollback và restore theo adapter GUID. Driver thao tác Windows thật chưa được triển khai; không gọi hàm này để sửa DNS host khi chưa có driver và nghiệm thu VM.

`process_rules.py` lọc ứng dụng bị chặn bằng tên executable hoặc SHA-256 sau khi kiểm tra SID, session, PID được bảo vệ và tên tiến trình hệ thống. Đây là bộ chọn thuần Python; thao tác kết thúc process phải đọc lại identity/creation time ngay trước khi thi hành và chỉ được kiểm chứng trên VM với app demo.

LocalSystem service, helper đúng SID/session, named pipe ACL, process enforcement và recovery vẫn chưa được tích hợp. Xem [bảng phân công](../../docs/PHAN_CONG.md).
