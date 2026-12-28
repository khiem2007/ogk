# Quyền riêng tư của gia đình trong OpenGuard Kids

Ứng dụng dành cho phụ huynh quản lý máy tính của trẻ trong gia đình sau khi đã giải thích việc thu thập dữ liệu và có sự đồng ý phù hợp. Không dùng để theo dõi bí mật người lớn, nhân viên hoặc người dùng khác. Biểu tượng khay hệ thống phải luôn hiển thị khi giám sát.

OpenGuard Kids là công cụ đồng hành minh bạch, không phải phần mềm theo dõi lén. Không thu thập URL đầy đủ, tiêu đề cửa sổ, nội dung gõ phím, tin nhắn/email/tài liệu, ảnh chụp màn hình, webcam hoặc nội dung trang.

## Dữ liệu được sử dụng

Phụ huynh chỉ xem thông tin của gia đình mình. Trẻ dùng tài khoản `child-view` để xem báo cáo và nhật ký liên quan đến mình. Quyền xem báo cáo không bao gồm quyền đọc trực tiếp cơ sở dữ liệu, mã xác thực hoặc nội dung hàng đợi. Quản trị viên có quyền xem nhật ký theo vai trò.

Bảng dưới đối chiếu [lược đồ máy chủ](../server/app/models/entities.py) với [quy tắc dọn dữ liệu](../server/app/services/retention.py). Mốc 90 ngày là ngưỡng khi tác vụ dọn dữ liệu chạy. Thời gian hiệu lực của mã hoặc phiên không cho biết khi nào bản ghi bị xóa.

Các trường nội dung/PII được lưu bằng AES-GCM với nonce ngẫu nhiên, AAD theo bảng/cột và key ID trong envelope. Server lấy key ring từ environment; Windows Service và Tray dùng key riêng được DPAPI bảo vệ. Email, SID và IP cần tra cứu chỉ có HMAC blind index ngoài ciphertext; chỉ mục vẫn tiết lộ rằng hai bản ghi có cùng giá trị. ID quan hệ, trạng thái, thời gian, số đo và hash một chiều giữ dạng rõ/hash để xác thực, lọc và báo cáo. Backup pre-encryption còn plaintext và phải được bảo vệ riêng.

| Dữ liệu | Mục đích | Nơi lưu | Thời hạn hoặc điều kiện xóa | Người xem hoặc thành phần sử dụng |
|---|---|---|---|---|
| ID tài khoản, email, vai trò, liên kết trẻ, ngày tạo, mật khẩu đã băm | Đăng nhập, phân quyền | Máy chủ; email AES-GCM, HMAC index | Theo vòng đời tài khoản, chưa có lịch dọn riêng | Chủ tài khoản xem thông tin của mình, chỉ dịch vụ xác thực dùng bản băm |
| ID phiên, ID người dùng, mã CSRF đã băm, mốc tạo, hết hạn và thu hồi | Xác thực phiên và chống giả mạo thao tác | Máy chủ, cookie trình duyệt | Phiên tối đa 12 giờ hoặc đến đăng xuất, chưa xác nhận lịch xóa bản ghi | Trình duyệt và dịch vụ xác thực |
| Email đăng nhập, IP đăng nhập hoặc ghép máy, số lần sai, cửa sổ đếm, thời điểm khóa và cập nhật | Giới hạn lần thử | Máy chủ; email/IP AES-GCM và HMAC index | Theo cửa sổ kiểm soát, chưa có lịch xóa riêng | Dịch vụ xác thực và ghép máy |
| ID trẻ và chủ hồ sơ, tên hiển thị, nhóm tuổi, múi giờ | Chọn hồ sơ, lịch và ngày tính hạn mức | Máy chủ; tên AES-GCM | Theo hồ sơ, thao tác xóa lịch sử hiện vẫn giữ hồ sơ | Phụ huynh, trẻ liên quan, Agent dùng cấu hình |
| ID, tên máy, SID Windows, ID trẻ, lần kết nối cuối, phiên bản đã áp dụng, mốc thu hồi | Gắn đúng phiên Windows và theo dõi đồng bộ | Máy chủ; tên/SID AES-GCM, SID có HMAC index | Theo thiết bị, thao tác xóa lịch sử vẫn giữ liên kết | Phụ huynh xem trạng thái, dịch vụ và Agent dùng SID |
| Tiền tố và bản băm mã ghép, ID phụ huynh và trẻ, số lần thử, hạn và mốc sử dụng | Ghép đúng thiết bị một lần | Máy chủ | Mã dùng một lần trong 10 phút, chưa có lịch dọn riêng | Phụ huynh nhận mã mới, dịch vụ kiểm tra mã |
| Bản băm token, ID thiết bị và thông tin xác thực, mốc cấp, dùng, hết hạn, thu hồi | Xác thực máy và chống dùng lại token | Máy chủ, bí mật trên Windows bảo vệ bằng DPAPI và ACL | Truy cập 15 phút, làm mới 30 ngày, có thể thu hồi sớm. Chưa xác nhận lịch dọn bản ghi | Dịch vụ xác thực và Agent tương ứng |
| ID, phiên bản, nội dung quy tắc, người tạo, ngày tạo, chữ ký bản phân phối | Áp dụng đúng luật và kiểm tra toàn vẹn | Máy chủ và bộ đệm Agent | Giữ phiên bản trên máy chủ đến khi xóa, bộ đệm thay khi cập nhật hợp lệ | Phụ huynh cấu hình, Agent xác minh, trẻ xem giải thích |
| ID ứng dụng và chủ sở hữu, tên hiển thị, tên tệp chuẩn hóa, nhóm, đường dẫn nếu cấu hình, SHA-256 trong luật | Nhận diện ứng dụng, tổng hợp thời lượng | Danh mục máy chủ và luật Agent; tên/đường dẫn AES-GCM, SQLite Agent mã hóa app ID | Dọn tên quan sát khi hết tham chiếu từ thời lượng và luật hiện hành | Phụ huynh và trẻ xem báo cáo, Agent dùng luật |
| ID máy, ứng dụng, đầu và cuối khoảng UTC, số giây hoạt động | Tính hạn mức và báo cáo | Máy chủ, bộ đếm Agent | Máy chủ tính 90 ngày từ đầu khoảng, chưa xác minh thời hạn riêng cho bộ đếm cục bộ | Phụ huynh và trẻ liên quan |
| Loại sự kiện, thời điểm, mã lý do, dữ liệu sự kiện gồm miền hoặc nhóm khi có | Giải thích chặn và tổng hợp báo cáo | Máy chủ và hàng đợi Agent; payload AES-GCM | 90 ngày từ lúc quan sát trên máy chủ, hàng đợi chờ xác nhận | Phụ huynh và trẻ xem báo cáo, Agent gửi sự kiện |
| UUID sự kiện, mã lần khởi động, số thứ tự | Chống đếm hai lần khi gửi lại | Máy chủ và Agent | Theo khoảng sử dụng hoặc sự kiện tương ứng | Dịch vụ đồng bộ |
| Loại, nội dung, lý do yêu cầu, trạng thái, người duyệt và thời điểm tạo, quyết định | Xin thêm giờ hoặc báo chặn nhầm | Máy chủ và hàng đợi cục bộ; nội dung/lý do AES-GCM | Máy chủ tính 90 ngày từ lúc tạo, hàng đợi chờ xác nhận | Trẻ gửi và phụ huynh xử lý |
| ID yêu cầu và máy, phạm vi, số giây cấp, ngày và khoảng hiệu lực | Áp dụng số phút đã duyệt đúng một lần | Máy chủ và Agent | Máy chủ dọn sau 90 ngày tính từ lúc hết hiệu lực hoặc sớm hơn khi xóa dữ liệu liên quan | Phụ huynh, trẻ và Agent liên quan |
| Loại lệnh, nội dung, khóa chống trùng, mốc phát, hết hạn, nhận, xử lý, trạng thái và kết quả | Theo dõi thực thi và xác nhận | Máy chủ và Agent | Máy chủ tính 90 ngày từ lúc phát, lệnh có hạn thực thi riêng | Phụ huynh xem trạng thái, Agent nhận lệnh |
| Người thao tác, thời điểm, hành động, thiết bị, loại và ID đối tượng, giá trị trước và sau đã lọc | Kiểm tra ai đổi luật | Máy chủ | 90 ngày từ khi ghi | Phụ huynh và trẻ theo phạm vi, quản trị viên |
| ID trẻ, phiên bản lời giải thích và lúc xác nhận | Ghi nhận trẻ đã xem giải thích | Máy chủ | Đến khi xóa dữ liệu trẻ | Dịch vụ minh bạch và hồ sơ liên quan |
| DNS gốc của bộ điều hợp | Khôi phục cấu hình mạng | ProgramData trên máy trẻ | Đến khi khôi phục hoặc gỡ thành công | SYSTEM và quản trị viên máy |

## Xóa dữ liệu và giới hạn hiện tại

1. Phụ huynh chọn **Xóa toàn bộ dữ liệu của con tôi**. [API xử lý xóa](../server/app/api/reports.py) kiểm tra quyền và CSRF, xóa khoảng sử dụng, sự kiện, yêu cầu, lần cấp giờ, chính sách, lệnh khác và xác nhận minh bạch. Tên ứng dụng hết tham chiếu được dọn theo chủ sở hữu.
2. Máy chủ giữ hồ sơ trẻ, thiết bị, nhật ký cũ và lệnh xóa. Nhật ký mới che ID trong nội dung sau thay đổi nhưng vẫn dùng ID trẻ làm `resource_id`. Trạng thái `server_data_deleted` chỉ xác nhận bước trên máy chủ.
3. Mỗi máy cần nhận lệnh `DELETE_ALL_DATA` và xác nhận thành công. Nếu máy ngoại tuyến, hãy coi việc xóa cục bộ là chưa xác nhận. Lệnh có hạn 24 giờ. API có thể trả lại ID lệnh cũ khi yêu cầu lặp lại, nên cần kiểm tra trạng thái từng máy nếu lệnh hết hạn.
4. [Thử nghiệm Windows ngày 07/12](evidence/TV2-handoff-2026-12-07.md) ghi nhận xác nhận sau 0,768 giây, bảng cục bộ trống và thông tin xác thực bị xóa trong một lượt thử. Chưa có bằng chứng xóa đồng thời trên mọi máy ngoại tuyến.

[Máy chủ](../server/app/services/retention_scheduler.py) chạy tác vụ dọn dữ liệu mỗi giờ; mỗi lượt xóa các bản ghi đã vượt mốc 90 ngày, ghi số lượng theo bảng vào log và thử lại ở lượt kế tiếp nếu có lỗi. Bản ghi có thể tồn tại tối đa thêm một khoảng chạy (gần 1 giờ) sau khi vượt mốc. Tác vụ chạy trong tiến trình FastAPI; cấu hình triển khai SQLite của dự án dùng một worker. [Kiểm thử](../server/tests/test_reports.py) xác nhận quy tắc xóa; [kiểm thử scheduler](../server/tests/test_retention_scheduler.py) xác nhận vòng chạy, retry khi lỗi và dừng cùng ứng dụng. Vẫn cần xác nhận job hoạt động trong môi trường triển khai thật. IP đăng nhập và ghép máy phục vụ giới hạn tần suất. Chưa xác nhận việc ghi IP cho từng thay đổi chính sách.

## Dành cho em

Ứng dụng giúp em và bố mẹ biết em đã dùng máy bao lâu, dùng ứng dụng nào và tên miền nào bị chặn. Em có thể mở **Hôm nay em đã dùng gì** và xem ai đã đổi luật. Bố mẹ xem được báo cáo của em. Người quản trị hệ thống có thể xem nhật ký thay đổi.

Ứng dụng không đọc điều em gõ, tin nhắn hay bài tập, không chụp màn hình và không lưu địa chỉ đầy đủ của trang. Khi gửi yêu cầu, em chỉ cần viết lý do ngắn gọn. Đừng viết mật khẩu hoặc chuyện riêng tư vào đó.

Theo kế hoạch, máy chủ dọn lịch sử sau 90 ngày. Nhóm vẫn đang kiểm tra việc tự dọn. Em có thể nhờ bố mẹ xóa sớm. Nếu máy đang mất mạng, hãy kết nối lại để máy nhận lệnh xóa.

Nếu em cần thêm giờ hoặc một trang học tập bị chặn nhầm, hãy gửi yêu cầu từ biểu tượng ứng dụng ở góc màn hình để bố mẹ xem xét.
