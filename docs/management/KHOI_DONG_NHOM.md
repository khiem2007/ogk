# Chuẩn bị tuần đầu — OpenGuard Kids

Tuần đầu trong kế hoạch là **26/10–01/11/2026**. Mục tiêu chung là thống nhất luồng sử dụng, dữ liệu trao đổi và thử sớm những cơ chế có rủi ro. Tài liệu này dùng để học và bàn giao giữa ba thành viên; kết quả thực hiện được ghi riêng tại [PROGRESS.md](PROGRESS.md).

Trước khi bắt đầu, cả nhóm đọc [tổng quan dự án](../../README.md), [yêu cầu](../design/SRS.md), [kiến trúc](../design/ARCHITECTURE.md) và [phân công](PHAN_CONG.md). Mỗi người cần hiểu luồng: phụ huynh đặt quy tắc → server lưu chính sách → Agent áp dụng → Tray giải thích cho trẻ → sự kiện được gửi về báo cáo.

## Thành viên 1 — Backend, dữ liệu và contracts

Tuần đầu tập trung A01–A02 và bắt đầu A03: đặc tả yêu cầu, thiết kế dữ liệu/API, dựng nền FastAPI/SQLite và chuẩn bị xác thực.

- Ôn HTTP, JSON Schema, SQL/khóa ngoại, transaction, session cookie và CSRF.
- Chuẩn bị schema và fixture cho policy, event, request, grant và command; thống nhất UUID, thời gian UTC, phiên bản và trạng thái ACK với hai thành viên còn lại.
- Tạo database trống bằng Alembic; kiểm tra ràng buộc dữ liệu và cách tách dữ liệu giữa hai gia đình.
- Bàn giao tài liệu API, fixture, lệnh chạy server và kết quả kiểm thử. DNS resolver và triển khai TLS thuộc các tuần sau, nhưng cần thống nhất sớm cách nối resolver với Windows adapter.

Tài liệu: [Server](../../server/README.md), [API](../design/API.md), [ERD](../design/ERD.md), [contracts](../../contracts/README.md).

## Thành viên 2 — Core và tích hợp Windows

B01–B02 kiểm chứng Windows Session 0, danh tính tài khoản/phiên và xây dựng model/clock dùng cho bộ đếm.

- Ôn SID, WTS, foreground/idle, Named Pipe ACL và sự khác nhau giữa khóa với ngắt phiên.
- Thử đọc tín hiệu trong đúng phiên trẻ; kiểm tra IPC hợp lệ/sai danh tính và cách sao lưu DNS trong lab.
- Thiết kế `Decision`, policy model và fake clock; core phải chạy test mà không import Windows API.
- Bàn giao script, fixture, kết quả thử và các điểm còn cần thống nhất với Backend/Tray.

Tài liệu chi tiết ở [Agent Core](../../agent/core/README.md) và [Windows Agent](../../agent/windows/README.md).

## Thành viên 3 — Dashboard, trải nghiệm và kiểm thử giao diện

C01–C02 tập trung luồng phụ huynh/trẻ, đối chiếu prototype với đề bài và dựng Dashboard React/TypeScript.

- Ôn React state, biểu mẫu, gọi API, xử lý lỗi và các trạng thái loading/empty/offline/degraded.
- Vẽ luồng đăng nhập, ghép thiết bị, sửa lịch, duyệt yêu cầu và xem báo cáo; chỉ rõ mỗi bước cần dữ liệu gì từ server hoặc Agent.
- Dựng layout và API client dùng fixture khi backend chưa sẵn sàng. Chế độ Demo cần được ghi nhãn trên giao diện.
- Chuẩn bị kịch bản kiểm thử; thống nhất thông báo, reason code và IPC cho Tray với người làm Windows Agent.

Tài liệu: [Dashboard](../../dashboard/README.md), [Tray](../../agent/tray/README.md), [UI/UX và kế hoạch kiểm thử](../guides/UI_UX_TEST_PLAN.md).

## Buổi ghép đầu tiên

1. Cùng đọc một policy fixture và giải thích lịch, quota, version và thời hạn ngoại lệ.
2. Đi qua luồng xin thêm giờ: Tray gửi yêu cầu, server duyệt, Agent áp dụng, Dashboard hiển thị kết quả.
3. Kiểm tra dữ liệu mẫu không chứa URL đầy đủ, tiêu đề cửa sổ, token hay thông tin cá nhân thật.
4. Ghi các điểm chưa thống nhất vào [DECISIONS.md](../design/DECISIONS.md); lưu kết quả thử vào [evidence](../evidence/README.md).

Mỗi thành viên tự kiểm thử phần mình viết rồi nhờ người dùng API/IPC đó review. Những thao tác khóa phiên, kết thúc ứng dụng hoặc đổi DNS cần chạy trong lab có thể khôi phục.
