# Mô hình đe dọa của OpenGuard Kids

## Phạm vi và tài sản

Chỉ sử dụng trên máy thuộc quyền quản lý của gia đình, với sự đồng ý phù hợp và thông báo rõ ràng cho trẻ. Không cài ẩn hoặc dùng để theo dõi người lớn. Khi mất khả năng hiển thị biểu tượng, yêu cầu an toàn là dừng giám sát. Cần kiểm chứng riêng hành vi này trên Windows.

Các tài sản cần bảo vệ gồm danh tính gia đình, thông tin xác thực, lịch sử sử dụng, quy tắc, lệnh khẩn, nhật ký và cấu hình DNS gốc.

| Ranh giới tin cậy | Dữ liệu đi qua | Kiểm soát cần kiểm chứng |
|---|---|---|
| Trình duyệt → API | Phiên, chính sách, báo cáo | Cookie, CSRF, vai trò và chủ sở hữu |
| Agent → API qua HTTPS/WSS | Token, chính sách, sự kiện và lệnh | TLS, ghim khóa, chữ ký, hạn dùng và chống gửi lặp |
| Phiên Windows của trẻ → dịch vụ LocalSystem | Yêu cầu và trạng thái qua ống có tên | DACL, PID, SID và phiên thực của bên gọi |
| Dịch vụ → ổ đĩa và mạng | Bộ đệm, bí mật thiết bị, cấu hình DNS | ACL, DPAPI, xác minh chính sách và khôi phục DNS |

## Bảng STRIDE

Khả năng xảy ra được ước tính theo điều kiện tiếp cận trên máy trẻ. Mức cao dành cho hành vi đã tái hiện hoặc dễ thực hiện với quyền thường, mức vừa cần thêm điều kiện, mức thấp cần vượt kiểm soát hoặc có đặc quyền. Đây là ước tính ban đầu, không phải tần suất thống kê.

Mức ảnh hưởng là đánh giá định tính nếu sự cố xảy ra. Mức cao gồm lộ dữ liệu, mất quyền kiểm soát hoặc chặn nhầm dịch vụ thiết yếu. Mức vừa gồm gián đoạn có thể phục hồi, thiếu khả năng truy vết hoặc vượt bộ lọc trong một phiên. Các biện pháp dự kiến được tách khỏi kết quả đã quan sát.

| ID | STRIDE | Kịch bản | Tác nhân | Biện pháp dự kiến | Khả năng | Ảnh hưởng | Bằng chứng và rủi ro còn lại |
|---|---|---|---|---|---|---|---|
| TM01 | Spoofing | Giả Agent để gửi sự kiện hoặc nhận lệnh của máy khác | Người ngoài | Token truy cập 15 phút, token làm mới 30 ngày gắn với thiết bị, xoay vòng và thu hồi khi dùng lại | Vừa | Cao | Đã thử cấp mã, phát lại, hết hạn và thu hồi trên API. Cần kiểm tra lại sau khi gỡ máy. |
| TM02 | Spoofing/EoP | Giả tiến trình giao diện hoặc khai sai SID | Trẻ dùng tài khoản tiêu chuẩn | DACL cho ống có tên, dịch vụ kiểm tra SID, PID và phiên thực | Vừa | Cao | VM đã kiểm tra quyền ống và danh tính tiến trình. Cần thử riêng máy khách sai SID. |
| TM03 | Tampering | Sửa chính sách trong bộ đệm để nới luật | Trẻ hoặc tiến trình cục bộ | Kiểm tra phiên bản, chữ ký Ed25519 và ACL. Thay chính sách nguyên tử, giữ bản hợp lệ trước | Thấp | Cao | Đã thử từ chối chính sách sai chữ ký. Cần kiểm tra mất điện giữa lúc ghi. |
| TM04 | Tampering/Replay | Phát lại sự kiện hoặc lệnh để cộng giờ nhiều lần | Trẻ hoặc lỗi truyền tin | UUID, hạn dùng, lưu kết quả trước khi xác nhận và chống xử lý trùng | Vừa | Cao | Đã thử gửi lặp và mất xác nhận. Chưa đối chiếu đủ hàng đợi sau mất mạng dài. |
| TM05 | Repudiation | Phủ nhận việc thay đổi luật | Phụ huynh hoặc quản trị viên | Ghi người thao tác, thời điểm, IP nguồn (`AuditLog.ip_address`), giá trị trước và sau đã lọc | Vừa | Vừa | Đã kiểm thử ghi IP nguồn, diff chính sách trước/sau, phân trang, redaction và quyền đọc `child-view` trong `server/tests`. |
| TM06 | Information disclosure | Xem hồ sơ gia đình khác bằng cách thay ID | Phụ huynh khác | Lọc truy vấn theo vai trò và chủ sở hữu | Vừa | Cao | Có kiểm thử khác chủ sở hữu và quyền child-view. Phải kiểm tra lại khi thêm API. |
| TM07 | Information disclosure | Cài ứng dụng để theo dõi bí mật một người trưởng thành khác (stalkerware) | Người vận hành hoặc người cùng nhà | Không có chế độ ẩn, bắt buộc hiện biểu tượng, giới hạn dữ liệu và cho phép xem nhật ký | Vừa | Cao | Đã quan sát biểu tượng trong VM và đã có cơ chế fail-stop ở Service (`handle_helper_exit(78)` tự dừng giám sát & khôi phục DNS khi Tray không thể tạo/biến mất, đã kiểm thử unit test). Vẫn cần kiểm chứng trên Windows VM thực tế. |
| TM08 | Denial of service | Dừng tiến trình hoặc làm đầy hàng đợi | Trẻ hoặc lỗi máy | Tự khởi động lại, giới hạn hàng đợi và kích thước dữ liệu, tăng khoảng chờ khi lỗi | Cao | Vừa | Dịch vụ phục hồi sau 52,363 giây trong một lần thử. Mất kết nối dài vẫn có gián đoạn đo. |
| TM09 | EoP | Sửa dịch vụ, DNS hoặc cấu hình máy | Trẻ dùng tài khoản tiêu chuẩn | Giới hạn quyền ghi, kiểm tra bộ điều hợp và khôi phục DNS gốc khi lỗi | Thấp | Cao | Tài khoản trẻ bị từ chối ghi cấu hình và dừng dịch vụ. Quản trị viên vẫn có quyền thay đổi. |
| TM10 | Spoofing/Tampering | Can thiệp kết nối nhằm thay lệnh hoặc lấy token | Bên trung gian trên mạng | TLS 1.2 trở lên, ghim khóa, kiểm tra tên máy và xoay vòng token | Thấp | Cao | Đã thử sai tên máy và sai khóa ghim trong lab. Chưa nghiệm thu chuỗi triển khai Compose/Nginx. |
| TM11 | Tampering / EoP | Dùng DNS khác, VPN, IP trực tiếp, chế độ an toàn, USB hoặc tài khoản khác | Trẻ | Quản lý trình duyệt, hạn chế quyền trên máy và kiểm soát khởi động khi phù hợp | Cao | Vừa | DNS trực tiếp, DoH, DoT và IP đã đi ngoài bộ lọc. VPN, Safe Mode và USB chưa thử. |
| TM12 | Denial of service | Chặn nhầm trường học, tổng đài 111 hoặc cứu hộ | Người cấu hình hoặc nguồn dữ liệu sai | Ưu tiên danh sách bảo vệ, kiểm tra không chặn nhầm trên 20 miền giáo dục | Vừa | Cao | Cần biên bản kiểm tra đủ 20 miền giáo dục và các miền được bảo vệ. |

EoP là leo thang đặc quyền. TM11 gom các cách thay đổi đường phân giải hoặc vượt ranh giới tài khoản. TM12 mô tả hậu quả mất quyền truy cập do cấu hình sai.

## Checklist ASVS rút gọn

Dấu tích chỉ áp dụng cho phạm vi có bằng chứng bên dưới. Ô trống nghĩa là còn thiếu một phần kiểm soát hoặc bằng chứng. Đây là bảng tự đánh giá theo yêu cầu F5.

### Xác thực và phân quyền

- [x] Phiên người dùng dùng cookie phiên HttpOnly, Secure, SameSite=Lax, hạn 12 giờ và bị thu hồi khi đăng xuất. Các thao tác đã kiểm thử như đăng xuất và xóa dữ liệu yêu cầu CSRF.
- [ ] Rà soát CSRF trên toàn bộ thao tác ghi dùng phiên trình duyệt. Tách đăng nhập, ghép máy và API Agent dùng thông tin xác thực riêng.
- [x] Kiểm tra mật khẩu băm, độ dài tối thiểu 10 ký tự và khóa 15 phút sau 5 lần sai theo cặp email và IP.
- [x] Giới hạn theo riêng IP độc lập (mặc định 5 lần sai/15 phút xuyên nhiều tài khoản qua `OGK_LOGIN_IP_MAX_ATTEMPTS`, trả `429 LOGIN_IP_RATE_LIMITED` và tự phục hồi sau khi hết cửa sổ khóa; IP nguồn trích xuất qua `server/app/auth/network.py` chỉ tin `X-Forwarded-For` khi kết nối đến từ proxy tin cậy `OGK_TRUSTED_PROXIES`, kết hợp Nginx ghi đè `X-Forwarded-For` bằng `$remote_addr`) — đã kiểm thử trong `server/tests/test_auth.py`.
- [x] Kiểm tra quyền ở tầng truy vấn với hai gia đình và tài khoản trẻ. Giao diện không quyết định quyền truy cập API.
- [x] Kiểm tra mã ghép dùng một lần, token hết hạn, phát lại khi làm mới và thu hồi thiết bị qua API.
- [ ] Xác nhận quy trình gỡ cài đặt thực tế thu hồi quyền truy cập từ xa.

### Kênh truyền và dữ liệu

- [x] Agent yêu cầu HTTPS, TLS từ 1.2, xác minh CA, tên máy và SHA-256 của SPKI chứng chỉ máy chủ. Đã thử khóa chính, khóa dự phòng, sai tên và sai khóa. Không hạ xuống HTTP.
- [x] Kiểm tra chữ ký Ed25519 trước khi áp dụng chính sách. Kiểm thử gửi lại sự kiện, lệnh và xác nhận.
- [x] Kiểm tra giới hạn 100 sự kiện mỗi lô và 4096 byte cho thông điệp IPC trong các ca đã thử.
- [x] Máy chủ lưu giá trị kiểm chứng mã ghép và bản băm token. Đã quan sát Agent sử dụng DPAPI trong VM ngày 07/12.
- [x] Mã hóa at-rest bằng AES-256-GCM cho các trường nhạy cảm (`Child.display_name`, `Device.windows_sid` kèm blind index `windows_sid_hash`, `Request.reason`, `AuditLog.ip_address`) với khóa nạp từ biến môi trường (`OGK_FIELD_ENCRYPTION_KEY`) hoặc DPAPI (`OGK_FIELD_ENCRYPTION_KEY_FILE`), không hardcode khóa; đã kiểm thử raw SQLite ciphertext, giải mã minh bạch, từ chối khóa sai/sửa 1 byte ciphertext, migration plaintext cũ và backup/restore trong `server/tests/test_field_encryption.py`.
- [x] Nhật ký kiểm toán (`AuditLog`) lưu người thao tác, thời điểm, IP nguồn (`ip_address`) và giá trị trước/sau đã lọc (gồm diff trường chính sách khi cập nhật); `child-view` đọc được đúng phạm vi gia đình.
- [ ] Nghiệm thu Compose/Nginx thực tế, gồm TLS, quyền đọc khóa, IP chuyển tiếp và kiểm tra nhật ký không chứa bí mật.

### Windows và quyền riêng tư

- [x] Đã thử tài khoản trẻ Standard User, từ chối ghi cấu hình và dừng dịch vụ. Đã quan sát phục hồi tiến trình hỗ trợ.
- [ ] Xác nhận ACL trên toàn bộ thư mục cấu hình bản cài cuối chỉ cho SYSTEM và Administrators ghi.
- [ ] Kiểm tra trên Windows VM thực tế việc tự dừng giám sát nếu không thể hiện biểu tượng (đã hiện thực fail-stop ở `agent/windows/helper.py` + `agent/windows/runtime.py` khôi phục DNS & ghi trạng thái dừng và pass unit test; cần xác nhận thêm trên máy ảo Windows). Khởi động lại tiến trình sau khi bị kết thúc là một ca thử riêng.
- [x] Tác vụ tự động dọn dữ liệu quá hạn 90 ngày (`RetentionScheduler`) được gắn vào vòng đời FastAPI (`lifespan`), xóa dữ liệu nghiệp vụ và có bằng chứng một lượt xóa bộ đệm cùng thông tin xác thực trong VM; vẫn cần theo dõi lệnh xóa hết hạn khi máy ngoại tuyến lâu ngày. Xem [giới hạn xóa dữ liệu](PRIVACY.md).

## Bằng chứng theo phạm vi

- [Đánh giá API A12](evidence/A12-backend-review.md) và [kiểm thử Dashboard](evidence/C09-e2e-results.md) bao phủ quyền truy cập, phiên và các ca gửi lặp. WebSocket dùng Bearer trong tiêu đề. Cấu hình Nginx ghi đè X-Forwarded-For và loại chuỗi truy vấn khỏi nhật ký. Cần duy trì Nginx là điểm vào công khai duy nhất, giữ khóa riêng ngoài kho mã và gắn chứng chỉ chỉ đọc.
- [Bàn giao Windows 07/12](evidence/TV2-handoff-2026-12-07.md) ghi nhận B06, B08 và B10 trên máy ảo. [Đánh giá 08/12](evidence/TV2-stability-audit-2026-12-08.md) ghi nhận lỗi khi mất mạng kéo dài. Không suy rộng kết quả giữa các bản thực thi.
- [Đường vòng](evidence/TV2-bypass-2026-12-07.json) và [đối chiếu 17/12](evidence/E2E-review-2026-12-17.md) phân biệt hành vi đã quan sát với những ca vẫn cần chạy trên bản triển khai.
