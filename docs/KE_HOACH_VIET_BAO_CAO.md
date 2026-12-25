# OpenGuard Kids • Kế hoạch viết báo cáo và dàn ý theo thành viên

**Mục tiêu đề xuất** là hoàn thiện báo cáo chính khoảng 26 trang và một phụ lục kỹ thuật mạng riêng. [Đề bài](DoAn_UD_QL_SD_PC_TreEm.pdf) quy định báo cáo chính 20–30 trang, có phân công và tự đánh giá theo phần trăm. Đọc mục 4.3 ở trang 4–5 khi viết về giao thức, trang 10 khi viết M1–M6 và trang 11 khi kiểm tra hồ sơ nộp.

**Cách kể xuyên suốt** là theo một gia đình thử nghiệm. Phụ huynh ghép máy, đặt lịch và giới hạn thời gian. Agent nhận quy tắc, cảnh báo khi sắp hết giờ. Trẻ xin thêm giờ, phụ huynh duyệt và cả hai xem lại kết quả. Dùng cùng một hồ sơ giả lập, thiết bị và phiên bản chính sách trong sơ đồ, ảnh và bảng kiểm thử để người đọc theo dõi được toàn bộ luồng.

## 1. Ai viết gì?

| Người viết | Phần phải bàn giao trong báo cáo chính | Phụ lục và minh chứng | Người đọc chéo |
|---|---|---|---|
| **TV1** • Backend, dữ liệu, giao thức và triển khai (A01–A12) | 1.2, 2.1–2.2, chương 3, 6.1–6.2, 7.2 và phần cài server ở 7.1 | M1–M2, sơ đồ kiến trúc, ERD, luồng ghép máy, ảnh kiểm thử API, bằng chứng DNS và triển khai | TV2 kiểm tra giao thức và DNS. TV3 kiểm tra API mà giao diện sử dụng. |
| **TV2** • Agent Core, Windows và đồng bộ (B01–B10) | 2.3–2.4, chương 4, phần Windows ở 6.2 và 7.1, 7.3, giới hạn kỹ thuật ở 8.1 | M3–M6, sơ đồ Service–helper–Tray, bảng quyết định, kết quả đo và nhật ký phục hồi | TV1 kiểm tra ACK, đồng hồ và số liệu. TV3 kiểm tra trạng thái Tray. |
| **TV3** • Dashboard, Tray, kiểm thử đầu cuối và biên tập (C01–C10) | Bìa, tóm tắt, mục lục, 1.1 và 1.3, chương 5, 6.3, tổng hợp 7.1, viết 7.4, biên tập chương 8–9 và tài liệu tham khảo | Ảnh Dashboard/Tray, kiểm thử giao diện, trạng thái khi mất kết nối ở M5, ghép Word và PDF, video | TV1 kiểm tra dữ liệu và quyền. TV2 xác nhận ảnh khớp với hành vi Agent. |
| **Mỗi người** | Viết dòng đóng góp của mình ở chương 9, đưa nguồn tham khảo và kết quả kiểm thử cho phần mình làm | Gửi bằng chứng kèm ngày, phiên bản, môi trường và phạm vi kết luận | Cả ba duyệt số liệu và tỷ lệ trước khi nộp. |

**Điểm cần thống nhất về DNS.** [Phân công](PHAN_CONG.md) giao A10 cho TV1, còn [nhật ký ngày 29/11](PROGRESS.md) ghi TV2 triển khai proxy, danh mục miền và SafeSearch. Đề xuất TV1 viết nguyên lý phân giải, M1–M2 và tổ chức bắt gói. TV2 mô tả phần đã triển khai, tích hợp Windows và xác nhận kết quả. TV3 trình bày cách đặt luật. Khi tính đóng góp, đối chiếu mã nguồn và nhật ký, ghi rõ phần của từng người và chỉ tính mỗi đầu việc một lần.

## 2. Lịch làm việc đề xuất trong 5 ngày

Các ngày tính từ lúc nhóm bắt đầu viết. Nếu gần hạn, ưu tiên lấy bằng chứng cần máy Windows ngay buổi đầu, đồng thời viết các phần đã đủ dữ liệu.

| Mốc | TV1 | TV2 | TV3 | Kết quả cần có cuối ngày |
|---|---|---|---|---|
| Ngày 1 • Chốt phạm vi | Rà F1–F5, API, sơ đồ dữ liệu, chuẩn bị M1 | Chốt bản Agent, môi trường và khởi động các phép đo dài | Sao lưu bản Word, tạo mục lục, lập danh sách hình và ca thử | Cùng dùng một phiên bản mã nguồn. Mỗi yêu cầu có người viết và đường dẫn bằng chứng hoặc ghi rõ còn thiếu. |
| Ngày 2 • Viết độc lập | Viết 2.1–2.2, chương 3 và M1–M2 | Viết 2.3–2.4, chương 4. Tổng hợp M3–M6 | Viết chương 1 và 5, lấy ảnh cùng hồ sơ thử | Ba bản thảo, hình có chú thích và danh sách vấn đề cần xác nhận. |
| Ngày 3 • Ghép hệ thống | Kiểm tra API, phiên bản, ACK, kết quả triển khai | Đối chiếu thời điểm áp luật, phục hồi, DNS, thời gian sử dụng | Chạy luồng giao diện với API và Agent, thu ảnh và tổng hợp kết quả | Hoàn thành chương 6–7, có bản nháp đủ M1–M6. Ghi riêng ca lỗi và ca chưa chạy. |
| Ngày 4 • Đọc chéo | Kiểm tra số liệu và luồng Agent | Kiểm tra mô tả mạng, giao diện và giới hạn | Ghép Word, thống nhất thuật ngữ, dàn trang, ghi chương 8–9 | Có bản đọc thử, mỗi người đã sửa phản hồi và gửi tự đánh giá. |
| Ngày 5 • Chốt nộp | Kiểm tra hướng dẫn cài server và hồ sơ bảo mật | Kiểm tra hướng dẫn Agent, hình và đơn vị đo trong phụ lục | Xuất PDF phụ lục, kiểm tra mục lục, video và tệp nộp | Cả nhóm duyệt hai báo cáo, kiểm tra mở tệp và tập vấn đáp theo luồng chung. |

## 3. Dàn ý chi tiết báo cáo chính

Số trang dưới đây là ngân sách biên tập, đã tính bìa, mục lục và tài liệu tham khảo. Phần nội dung chương 1–9 dài 23 trang. Mỗi mục kỹ thuật nên trả lời bốn câu hỏi. Yêu cầu là gì? Nhóm chọn cách nào và vì sao? Hệ thống thực hiện ra sao? Kết quả nào chứng minh điều đó và còn giới hạn gì?

### Trang 1–2 • Bìa, tóm tắt và mục lục · TV3

- Trang 1 ghi tên trường, học phần, đề tài theo đề bài, giảng viên, nhóm, họ tên và MSSV.
- Trang 2 dành khoảng 100–150 từ tóm tắt bài toán, kiến trúc, một kết quả đã kiểm chứng và một giới hạn. Tạo mục lục tự động ở cấp chương. Viết tóm tắt sau khi chốt chương 7.

### Chương 1. Bài toán và yêu cầu • Trang 3–4

- **1.1 Bối cảnh và người dùng · TV3.** Mô tả nhu cầu của phụ huynh và trẻ bằng tình huống đang làm bài thì sắp hết giờ. Xác định phạm vi Windows 10/11 x64, tài khoản trẻ tiêu chuẩn và môi trường thử có sự đồng ý.
- **1.2 Phạm vi chức năng · TV1.** Lập bảng F1 quản lý thời gian, F2 ứng dụng và website, F3 báo cáo, F4 cấu hình từ xa, F5 bảo mật. Mỗi dòng có một mục tiêu đo được và số mục kiểm chứng ở chương 7. Tách tính năng bắt buộc và mở rộng.
- **1.3 Sáu nguyên tắc minh bạch · TV3.** Ghép NT1–NT6 với một hành vi quan sát được cho từng nguyên tắc. Bao gồm biểu tượng Tray, dữ liệu tối thiểu, quyền yêu cầu, giải thích lý do, báo cáo hai chiều và các dịch vụ luôn được bảo vệ.

**Minh họa** gồm bảng F1–F5 và bảng NT1–NT6 rút gọn từ [ma trận truy vết](REQUIREMENTS_TRACEABILITY.md).

### Chương 2. Kiến trúc và giao thức client–server • Trang 5–7

- **2.1 Kiến trúc tổng thể · TV1.** Vẽ máy phụ huynh, máy chủ, máy Windows của trẻ. Đánh dấu nơi chạy Dashboard, API, SQLite, Service, helper, Tray, DNS proxy và nơi lưu dữ liệu cục bộ. Ghi giao thức, chiều kết nối, quyền chạy. Phân biệt đường truy vấn DNS với đường đồng bộ HTTPS/WSS.
- **2.2 Ghép thiết bị và cập nhật cấu hình · TV1.** Mô tả mã 8 ký tự dùng một lần trong 10 phút, định danh thiết bị, cấp và làm mới token. Theo dấu một lần đổi lịch từ Dashboard đến máy trẻ qua heartbeat 60 giây, so phiên bản, tải và kiểm tra chữ ký. Phân biệt thời điểm lưu và thời điểm áp dụng.
- **2.3 Lệnh khẩn và xác nhận · TV2.** Vẽ luồng thông báo WebSocket, lấy lệnh, kiểm tra hạn, thực thi, trả xác nhận (ACK) và cập nhật giao diện. Phân biệt đã nhận, đã thực thi, thất bại và hết hạn. Giải thích khi nào Agent chuyển sang hỏi định kỳ.
- **2.4 Mất mạng và chính sách hết hạn · TV2.** Mô tả bản chính sách hợp lệ gần nhất, hàng đợi bền vững, gửi lại theo lô và chống trùng bằng UUID. Lấy ví dụ máy chủ lưu thành công nhưng Agent mất ACK. Đối chiếu [quyết định D09](DECISIONS.md) về số ngày ngoại tuyến và hành vi khi hết hạn. Nếu nhóm chưa chốt, nêu rõ khoảng trống, rủi ro và cách kiểm thử dự kiến.

**Minh họa** gồm một sơ đồ triển khai và hai sơ đồ tuần tự ngắn cho cập nhật chính sách và lệnh khẩn. Đối chiếu [kiến trúc tổng hợp](KIEN_TRUC_TONG_HOP.md) và [API](API.md).

### Chương 3. Máy chủ, dữ liệu và dịch vụ DNS • Trang 8–11 · TV1

- **3.1 Mô hình dữ liệu.** Vẽ ERD rút gọn quan hệ phụ huynh – trẻ – thiết bị – chính sách – sự kiện. Bổ sung yêu cầu, quyền được cấp, lệnh và nhật ký. Giải thích một ràng buộc chống trùng, một giao dịch cần tính nguyên tử và lý do chọn SQLite cho lab.
- **3.2 Xác thực và API.** Phân biệt phiên đăng nhập web và token của thiết bị. Dùng bảng nhóm API, bên gọi, quyền, kết quả và trường hợp lỗi. Minh họa hai gia đình không xem được dữ liệu của nhau và mã ghép đã dùng bị từ chối.
- **3.3 Chính sách, yêu cầu và báo cáo.** Theo dấu phiên bản chính sách ký Ed25519. Giải thích xung đột khi hai lần sửa cùng phiên bản, duyệt yêu cầu một lần, thời hạn cấp thêm giờ, ghi sự kiện trước khi ACK, tổng hợp báo cáo theo múi giờ và nhật ký sửa luật.
- **3.4 DNS proxy trên máy trẻ.** Giải thích xử lý tên miền con, thứ tự luật, danh sách luôn được phép, sáu nhóm miền, bộ nhớ đệm, UDP/TCP và SafeSearch. Nêu vì sao số truy vấn DNS không thể hiện thời lượng xem web. Chuyển hình gói tin và so sánh phương án sang M1–M2. TV2 xác nhận phần hiện thực A10.
- **3.5 Triển khai máy chủ.** Tóm tắt FastAPI, migration, TLS, phục vụ Dashboard, sao lưu và phục hồi. Ghi rõ cấu hình đã thử trực tiếp và cấu hình mới kiểm tra tĩnh. Đưa lệnh cài đầy đủ vào README.

**Minh họa** gồm ERD, bảng API và một ví dụ dữ liệu rút gọn đã ẩn thông tin nhạy cảm. Dùng [ERD](ERD.md), [hợp đồng dữ liệu](../contracts/README.md) và [kiểm tra Backend](evidence/A12-backend-review.md).

### Chương 4. Agent và thực thi trên Windows • Trang 12–15 · TV2

- **4.1 Phân tách quyền.** Giải thích Service chạy ở Session 0, helper và Tray trong phiên người dùng. Mô tả SID, mã phiên, giao tiếp Named Pipe và quyền truy cập. Dùng tình huống chuyển giữa tài khoản trẻ và phụ huynh để giải thích điều kiện áp luật.
- **4.2 Bộ quyết định.** Lập bảng đầu vào, luật ưu tiên, kết quả, lý do và hành động. So sánh đang trong lịch, hết hạn mức, có quyền mở ứng dụng tạm thời và phụ huynh khóa thủ công. Dẫn [quy tắc chính sách](POLICY_RULES.md) để xử lý trường hợp nhiều luật cùng khớp.
- **4.3 Bộ đếm.** Giải thích lịch 7 × 48 ô, hạn mức ngày thường/cuối tuần, thời gian hoạt động, bỏ qua lúc khóa hoặc không thao tác quá 5 phút. Vẽ trục thời gian có cảnh báo 10/5/1 phút và ân hạn 60 giây. Phân biệt hết hạn mức với ra ngoài lịch. Trình bày checkpoint, qua ngày, khởi động lại và mẫu trạng thái bị thiếu.
- **4.4 Kiểm soát ứng dụng và DNS Windows.** Theo dấu ứng dụng thử đổi tên nhưng còn cùng SHA-256. Nêu điều kiện chỉ tác động đúng phiên. Mô tả sao lưu, áp dụng và phục hồi cấu hình DNS, thay đổi chế độ lọc theo phiên và phạm vi SafeSearch đã thử.
- **4.5 Cài đặt và phục hồi.** Tóm tắt đóng gói, cài dịch vụ, khởi động cùng Windows, mất helper, xóa bộ đệm và gỡ cài đặt. Dẫn sang M5–M6 cho số liệu. Phân biệt khóa phiên với ngắt kết nối phiên.

**Minh họa** gồm sơ đồ Service–helper–Tray, bảng quyết định và trục thời gian. Đối chiếu [bàn giao Windows](evidence/TV2-handoff-2026-12-07.md), [checklist](../agent/windows/CHECKLIST.md) và [các quyết định kiến trúc](adr/README.md).

### Chương 5. Dashboard và trải nghiệm của trẻ • Trang 16–18 · TV3

- **5.1 Luồng phụ huynh.** Chọn hồ sơ và thiết bị, ghép máy, sửa lịch, đặt hạn mức, chọn ứng dụng và nhóm miền. Minh họa dấu hiệu đã lưu trên máy chủ, đang chờ Agent và đã áp dụng. Thêm một ảnh bố cục trên điện thoại.
- **5.2 Luồng trẻ.** Dùng ảnh Tray để giải thích thời gian còn lại, người đặt luật, lý do chặn, xin thêm giờ, xin mở ứng dụng và báo chặn nhầm. Cho thấy trạng thái chưa gửi khi ngoại tuyến và phản hồi sau khi kết nối lại.
- **5.3 Một yêu cầu từ đầu đến cuối.** Theo dấu yêu cầu xin thêm 15 phút từ Tray đến màn hình duyệt, quyền tạm thời và đồng hồ mới. Nêu điều gì thay đổi khi bị từ chối hay hết hạn. TV1 và TV2 xác nhận từng mốc đã quan sát được.
- **5.4 Báo cáo hai chiều.** Đặt hai ảnh phụ huynh và trẻ cạnh nhau cho cùng ngày, múi giờ và thiết bị. So sánh số liệu, top 10, lần chặn, yêu cầu, lịch sử sửa luật và quyền chỉ đọc. Phân biệt thiếu dữ liệu với thời lượng bằng 0.

**Minh họa** gồm 3–4 cụm ảnh có chú thích hành động và kết quả. Ghi rõ ảnh nguyên mẫu, chế độ Demo, API thật hoặc Agent thật. Dùng [kế hoạch giao diện](UI_UX_TEST_PLAN.md) và [kết quả E2E](evidence/C09-e2e-results.md).

### Chương 6. Bảo mật, quyền riêng tư và chống lạm dụng • Trang 19–20

- **6.1 Dữ liệu và sự đồng ý · TV1.** Trích bảng trường dữ liệu, mục đích, người xem, thời hạn 90 ngày và xóa trên server lẫn Agent. Gắn quyết định thiết kế với yêu cầu bảo vệ trẻ trong đề, kiểm tra nguồn pháp lý chính thức trước khi trích. Nêu những dữ liệu bị loại như URL đầy đủ, tiêu đề cửa sổ, nội dung gõ và ảnh màn hình.
- **6.2 Mô hình đe dọa · TV1 và TV2.** Chọn các ví dụ tiêu biểu từ bảng STRIDE tối thiểu 8 mối đe dọa, gồm trẻ tìm cách vượt luật và nguy cơ theo dõi người lớn. TV1 trình bày CSRF, kiểm tra quyền sở hữu, TLS, ghim chứng chỉ và tình trạng mã hóa. TV2 trình bày quyền tệp, bảo vệ khóa và phiên Windows. Mỗi ví dụ kèm cách kiểm tra và rủi ro còn lại.
- **6.3 Minh bạch · TV3.** Trích hướng dẫn dành cho trẻ, cách xem nhật ký, cách báo chặn nhầm và hành vi cần kiểm chứng khi không thể hiện biểu tượng Tray. Dẫn [PRIVACY](PRIVACY.md) và [THREATMODEL](THREATMODEL.md) cho bảng đầy đủ và checklist ASVS.

### Chương 7. Kiểm thử và đánh giá • Trang 21–23

- **7.1 Phương pháp · TV3 tổng hợp.** TV1 cung cấp phiên bản server và cấu hình mạng. TV2 cung cấp máy Windows, tài khoản thử, bản đóng gói. TV3 ghi trình duyệt, chế độ chạy và cách tái hiện. Tách kiểm thử đơn vị, tích hợp, E2E giao diện và nghiệm thu máy thật/VM.
- **7.2 Dữ liệu và mạng · TV1.** Chọn ca ghép mã hết hạn, truy cập chéo gia đình, chính sách sửa sai chữ ký, mất ACK và duyệt trùng. Tổng hợp kết quả lọc DNS, ghi mẫu số, số chặn đúng và số chặn nhầm.
- **7.3 Hành vi Windows · TV2.** Kiểm tra hạn mức, khóa ngoài lịch, sai số bộ đếm, đổi giờ, đổi tên ứng dụng, khôi phục DNS, chế độ offline và kết nối lại. Nêu rõ phép đo nào chỉ thực hiện được một phần.
- **7.4 Tích hợp đầu cuối · TV3.** Đối chiếu luồng chương 5 với máy chủ và Agent. Tổng hợp bảng đạt, chưa đạt, chưa chạy, kèm liên kết bằng chứng. Phân tích một lỗi đã phát hiện, thay đổi trong mã và tình trạng thử lại.

| Ca cần thể hiện | Tiêu chí đối chiếu | Bằng chứng cần lấy |
|---|---|---|
| F1 • Thời gian | Hạn mức thử 3 phút, khóa ngoài lịch trong 5 giây, sai số tuyệt đối ≤ 30 giây mỗi giờ, lùi giờ 3 tiếng không tăng hạn mức | Đồng hồ đối chứng đủ 3.600 giây, nhật ký mốc cảnh báo, sự kiện đổi giờ. Dùng ca riêng đủ dài để quan sát cảnh báo 10 và 5 phút. |
| F2 • Lọc ứng dụng và miền | Nhận diện ứng dụng đổi tên, chặn đúng ≥ 95% trên 50 miền an toàn, chặn nhầm 0/20 miền giáo dục, danh mục ≥ 200 mục | Kết quả theo miền, tên ứng dụng thử, ảnh nslookup và trình duyệt cho SafeSearch |
| F3 • Báo cáo | Hai vai trò thấy cùng dữ liệu, có kiểm tra lưu 90 ngày và xóa trên cả hai phía | Ảnh cùng ngày, đối chiếu dữ liệu trước và sau, ACK từ Agent |
| F4 • Điều khiển từ xa | Chính sách có hiệu lực ≤ 60 giây, lệnh khẩn qua WebSocket < 5 giây | Thời điểm thao tác, thời điểm Agent áp dụng và ACK. Ghi riêng kết quả khi dùng polling. |
| F5 • Bảo mật | Từ chối sai quyền, sai chứng chỉ, cấu hình bị sửa và hành vi chạy ẩn | Kết quả kiểm thử API, Windows và Tray, ghi từng điều kiện đã thử |

### Chương 8. Hạn chế, hướng phát triển và kết luận • Trang 24

- **8.1 Giới hạn · TV2 chủ trì.** Mỗi người nêu một giới hạn có bằng chứng, tác động và phép thử tiếp theo. Ưu tiên giới hạn của DNS, độ ổn định khi mất mạng và sự khác biệt giữa trạng thái hiển thị với trạng thái thực tế.
- **8.2 Kết luận · TV3 biên tập.** Quay lại tình huống ở chương 1, kết luận dựa trên kết quả chương 7. Xếp ưu tiên hoàn thiện các yêu cầu bắt buộc còn thiếu trước tính năng mở rộng.

### Chương 9. Phân công và tự đánh giá • Trang 25 · Cả nhóm

| Họ tên, MSSV | Việc thực tế và mã nhiệm vụ | Sản phẩm, kiểm thử, phần đã viết | Tự đánh giá và phần còn thiếu | Đóng góp thống nhất |
|---|---|---|---|---|
| TV1 | A01–A12, tách rõ A10 | API, ERD, triển khai, M1–M2 | Điền theo minh chứng | …% |
| TV2 | B01–B10 và phần A10 có tham gia | Agent, lab Windows, M3–M6 | Điền theo minh chứng | …% |
| TV3 | C01–C10 | UI, Tray, E2E, biên tập, demo | Điền theo minh chứng | …% |

Mỗi người nêu một quyết định kỹ thuật mình chịu trách nhiệm và một việc còn thiếu. Cả nhóm xác nhận tỷ lệ tổng cộng **100%** dựa trên công việc thực tế. Mốc 136 giờ/người trong kế hoạch cũ chỉ là dự toán.

### Tài liệu tham khảo • Trang 26 · TV3 tổng hợp

Mỗi người gửi nguồn đã thực sự dùng, gồm tác giả hoặc tổ chức, tên tài liệu, phiên bản, đường dẫn và ngày truy cập. Gắn trích dẫn tại đoạn sử dụng. Phân biệt tài liệu kỹ thuật bên ngoài với bằng chứng do nhóm tự đo.

## 4. Phụ lục kỹ thuật hệ thống và mạng M1–M6

Tiếp tục từ [bản thảo kỹ thuật](BaoCaoKyThuatMang.md), xuất thành `docs/BaoCaoKyThuatMang.pdf` riêng. Chương 7 chỉ cần tóm tắt kết quả chính và dẫn đến đúng mục. Các ghi chú về tình trạng bên dưới dựa trên hồ sơ nhóm đến 15/12/2026.

| Mục | Người phụ trách | Dàn ý và đầu ra | Việc cần khép lại |
|---|---|---|---|
| **M1. Luồng gói tin** | TV1 viết, TV2 bắt gói trên Windows, TV3 ghi nhận thao tác | Vẽ trình duyệt → bộ phân giải của Windows → proxy DNS → tra luật → phản hồi khi chặn. Đối chiếu một truy vấn được phép. Chú thích ảnh Wireshark/tcpdump bằng mã truy vấn, địa chỉ, cổng, loại bản ghi và kết quả. | Ưu tiên bổ sung ảnh truy vấn và phản hồi thật của miền thử an toàn. Ghi cấu hình, bộ lọc và thời điểm để đối chiếu hai gói. |
| **M2. Lựa chọn cách lọc** | TV1, TV2 đọc chéo | So sánh hosts, DNS proxy, HTTP(S) proxy và WFP về độ chính xác, khả năng xử lý HTTPS, chi phí hiện thực, khả năng bị vượt và hiệu năng. Kết luận vì sao OGK chọn DNS. | Đã có bảng. Phân biệt nhận định thiết kế và hiệu năng có số đo. |
| **M3. Đường vòng** | TV2, TV1 và TV3 kiểm chứng | Tối thiểu 7 kỹ thuật khác nhau. Mỗi dòng ghi điều kiện, quan sát thực tế, tác động, biện pháp hoặc lý do chấp nhận rủi ro. | Đối chiếu [kết quả thử](evidence/TV2-bypass-2026-12-07.json) theo kỹ thuật. Ghi đúng các ca vượt được. VPN/proxy, Safe Mode, USB boot còn thiếu kết quả trong bản thảo. |
| **M4. Hiệu năng** | TV2 đo, TV1 chuẩn bị server và DNS, TV3 ghi mốc thao tác | Nêu cấu hình, tải, công cụ, cách lấy tối thiểu 30 mẫu cho mỗi phép đo. Bảng CPU/RAM khi rảnh và tải cao, DNS có/không Agent với p50/p95, thời gian từ Dashboard đến khi Agent áp chính sách. | [Số đo tài nguyên](evidence/TV2-performance-2026-12-07.json) và [độ trễ](evidence/TV2-latency-2026-12-07.json) thuộc bản lab cũ. Tách phép đo từ API với từ Dashboard, polling với WebSocket. Muốn so sánh chi phí DNS cần cùng truy vấn và điều kiện cache tương đương. |
| **M5. Chịu lỗi** | TV2 chủ trì, TV1 điều phối server, TV3 ghi trạng thái giao diện | Ba ca độc lập gồm mất mạng, dừng máy chủ và kết thúc Agent. Ghi hành vi dự kiến, thực tế, thời gian phục hồi, số sự kiện trước/sau và UUID có trùng hay không. | Hai pha mất mạng và dừng API 10 phút trong kế hoạch lab còn mở. Tách lỗi không thu được dữ liệu khỏi trường hợp hoạt động bằng 0. |
| **M6. Đồng bộ giờ** | TV2 viết, TV1 xác nhận giờ server | Giải thích đồng hồ đơn điệu để đo khoảng thời gian, UTC cho mốc thời gian, đối chiếu giờ server qua heartbeat và ngưỡng cảnh báo. Vẽ trục thời gian trước, trong và sau khi lùi giờ 3 tiếng. | Có bằng chứng thử lùi giờ. Đối chiếu [ghi chú sai lệch đồng hồ](evidence/TV2-clock-and-profile-findings-2026-12-08.md). Báo cáo riêng việc chưa nghiệm thu sai số F1 đủ một giờ. |

## 5. Cách cập nhật bản Word đang có

| Mục cũ trong [bản Word](BaoCao.docx) | Chuyển vào dàn ý mới | Việc cần làm |
|---|---|---|
| 1–2 • Tổng quan và kiến trúc | Chương 1–2 | Giữ bảng NT1–NT6, thêm F1–F5, sơ đồ và vòng đời giao thức bắt buộc ở mục 4.3 của đề. |
| 3.1–3.3 • Thành phần | Chương 3–5 | Mỗi người mở rộng mục của mình. Bổ sung B10 và tách rõ A10, B09, C08. |
| 4 • Bảo mật | Chương 6 | Chọn ví dụ có kiểm chứng, dẫn bảng dữ liệu và bảng STRIDE đầy đủ. |
| 5–6 • Kiểm thử và giới hạn | Chương 7–8 | Thay bảng trạng thái ngày 03/12 bằng bằng chứng có ngày và phiên bản. Giữ những kết quả VM đã quan sát, đánh dấu ca còn mở trên bản mới. |
| 7 • Đóng góp | Chương 9 | Điền tên, MSSV và tự đánh giá thực tế. |
| 8 • Cài đặt | Mục 3.5, 4.5, 7.1 và [README](../README.md) | Giữ sơ đồ triển khai, cấu hình thử và kết quả cài trong báo cáo. Để các lệnh chi tiết trong hướng dẫn chạy. |

**Mẫu gửi kết quả cho TV3**

| Mã yêu cầu | Ngày, phiên bản và môi trường | Thao tác và tiêu chí | Kết quả quan sát | Đánh giá | Tệp minh chứng và người xác nhận |
|---|---|---|---|---|---|
| F4 • Ví dụ đọc số liệu cũ | 07/12/2026, VM, polling dự phòng 1 giây | Từ API phụ huynh đến ACK lệnh, đối chiếu mốc 5 giây | 30 mẫu, p95 = 2,274 giây, lớn nhất = 3,251 giây | Đạt ngưỡng ở cấu hình polling đã thử. Cần kiểm tra riêng WebSocket. | [Dữ liệu đo](evidence/TV2-latency-2026-12-07.json), TV1 và TV2 đối chiếu |

## 6. Kiểm tra trước khi nộp

- [ ] **TV1** xác nhận tài khoản demo, migration, dữ liệu mẫu, hướng dẫn server, kiểm tra phân quyền, TLS và M1–M2.
- [ ] **TV2** xác nhận cài/gỡ Agent, hành vi trên Windows, nguồn và đơn vị của từng số đo M3–M6. Ghi rõ ca lỗi, ca chưa đủ thời lượng và ca chưa chạy.
- [ ] **TV3** cập nhật hình và số kiểm thử theo [ghi chú 15/12](evidence/E2E-fixes-2026-12-15.md). Kết quả Python trong ghi chú được ghi nhận trước hai thay đổi cuối. Chỉ gắn kết quả với phiên bản đã chạy.
- [ ] **Cả nhóm** nộp ảnh kết quả tối thiểu 15 kiểm thử đơn vị và 5 kịch bản tích hợp. Loại thông tin định danh thật, mã ghép, cookie và token khỏi hình và nhật ký.
- [ ] **Cả nhóm** đối chiếu mục 8 trang 11 của đề. Kiểm tra mã nguồn Agent, server, Dashboard, bộ test, [hướng dẫn cài trên máy sạch trong 15 phút](../README.md), [quyền riêng tư và bản cho trẻ](PRIVACY.md), [STRIDE và ASVS](THREATMODEL.md), [khai báo AI và cách kiểm chứng](AI_USAGE.md), [video 5–7 phút có thuyết minh hoặc phụ đề tiếng Việt](../demo/README.md).
- [ ] **TV3** mở lại Word và PDF sau khi xuất, kiểm tra 20–30 trang báo cáo chính, mục lục, tham chiếu hình/bảng và đủ sáu mục phụ lục. **Cả ba** thống nhất tỷ lệ đóng góp và tập giải thích một luồng liên quan đến cả ba phần.
