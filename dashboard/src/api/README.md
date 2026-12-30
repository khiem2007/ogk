# dashboard/src/api

`client.ts` cung cấp hai cách truy cập dữ liệu cho Dashboard: `DemoOgkClient` dùng dữ liệu mẫu và `HttpOgkClient` gọi Backend thật. HTTP client xử lý cookie, CSRF, lỗi API và chuyển dữ liệu sang kiểu mà giao diện sử dụng.

TV3 phụ trách client, phối hợp với TV1 khi thay API và TV2 khi thay trạng thái thiết bị/policy/command. Giao diện cần phân biệt chính sách đã lưu với đã áp dụng, lệnh đã nhận với đã thực thi.

Xem [cách chọn chế độ Demo/API](../../README.md), [API v1](../../../docs/design/API.md) và [kiểm thử E2E](../../e2e/README.md).
