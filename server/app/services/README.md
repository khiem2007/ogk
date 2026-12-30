# server/app/services

Các service nghiệp vụ dùng chung của Backend, do TV1 phụ trách:

- `policy.py`: tạo và ký snapshot chính sách theo phiên bản để Agent xác minh trước khi áp dụng.
- `ingest.py`: xử lý heartbeat/sự kiện, chống ghi trùng và trả ACK sau khi lưu dữ liệu.
- `retention.py`: dọn dữ liệu quá hạn theo quy định của dự án.

Luồng duyệt yêu cầu, lệnh và báo cáo được triển khai trong các router ở `server/app/api/`. Dashboard gọi API để quản lý/xem dữ liệu; Agent gửi sự kiện và xác nhận kết quả thực thi. Xem [API](../../../docs/design/API.md) và [tiến độ](../../../docs/management/PROGRESS.md).
