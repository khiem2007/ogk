# agent/windows

Phụ trách: **TV2**.

LocalSystem service, helper đúng SID/session, named pipe ACL, process enforcement, phục hồi helper và adapter DNS.

`dns_adapter.py` cung cấp biên giao dịch DNS có fake driver để kiểm thử preflight, backup, apply, xác minh, rollback và restore theo adapter GUID. Driver thao tác Windows thật chưa được triển khai; không gọi hàm này để sửa DNS host khi chưa có driver và nghiệm thu VM.

LocalSystem service, helper đúng SID/session, named pipe ACL, process enforcement và recovery vẫn chưa được tích hợp. Xem [bảng phân công](../../docs/PHAN_CONG.md).
