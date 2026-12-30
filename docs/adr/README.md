# Các quyết định kiến trúc

ADR ghi lại bối cảnh, lựa chọn và hệ quả của quyết định ảnh hưởng nhiều thành phần. Cả nhóm cùng review; người đề xuất không tự thay kết quả kiểm chứng bằng trạng thái “đã chấp nhận”.

- [ADR-0001 — Tính thời gian khi thiếu telemetry](ADR-0001-degraded-telemetry-accounting.md): ảnh hưởng bộ đếm Agent, báo cáo Backend và nhãn trạng thái Dashboard/Tray.
- [ADR-0002 — Ngắt phiên khác với khóa máy](ADR-0002-disconnect-is-not-lock.md): ảnh hưởng thực thi trên Windows, command ACK và thông báo trên giao diện.

Hai ADR vẫn ghi trạng thái đề xuất với các phần review/kiểm chứng còn mở. Xem từng tài liệu để biết người chủ trì, phản hồi đã có và bằng chứng cần bổ sung; các điểm cần chốt khác nằm trong [DECISIONS.md](../design/DECISIONS.md).
