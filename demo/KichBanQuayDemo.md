# OpenGuard Kids | Kịch bản quay demo 6 phút 30 giây

**Tệp nộp** — `demo/video.mp4`, dài 5–7 phút, có thuyết minh hoặc phụ đề tiếng Việt. Theo [đề bài](../docs/DoAn_UD_QL_SD_PC_TreEm.pdf) trang 6–8 và 11, ưu tiên quay rõ **cảnh báo 10, 5, 1 phút, ân hạn 60 giây** và **ứng dụng bị kết thúc kèm cửa sổ giải thích**. Các mốc dưới đây là thời lượng bản dựng. Dành thêm thời gian quay thật cho bộ đếm.

**Cách kể** — Phụ huynh đặt luật → Agent nhận luật → trẻ thấy tác động, có thể gửi yêu cầu → cả hai xem lại báo cáo. Người quay chỉ đọc lời gợi ý khi hình ảnh thực sự xác nhận kết quả.

## Phiếu nhắc cạnh màn hình

| Bản dựng | Cảnh | Hình ảnh cần giữ |
|---|---|---|
| 00:00–00:20 | Mở đầu | Biểu tượng Tray và mục giải thích cho trẻ |
| 00:20–00:55 | Thiết bị và lịch | Thiết bị online, ô lịch 30 phút, phiên bản trước và sau |
| 00:55–02:15 | F1 · Hết giờ | 10 → 5 → 1 phút → 60 giây lưu bài → khóa phiên |
| 02:15–03:05 | F2 · Chặn ứng dụng | Chạy được trước khi chặn, bản đổi tên bị đóng, lý do trên Tray |
| 03:05–04:00 | F2 · DNS | Miền mẫu trước/sau, NXDOMAIN, trang bảo vệ và SafeSearch |
| 04:00–04:45 | Yêu cầu của trẻ | Gửi → phụ huynh duyệt → thời gian trên Tray thay đổi |
| 04:45–05:20 | Lệnh khẩn | Gửi lệnh → xác nhận → hiệu lực trên máy trẻ → hủy khóa |
| 05:20–06:00 | Báo cáo và quyền xem | Cùng hồ sơ, cùng ngày, hai vai trò, nhật ký |
| 06:00–06:30 | Phục hồi và kết luận | Luật cục bộ khi API dừng, kết nối lại hoặc kết quả đã xác minh |

## Trước khi bấm quay

- [ ] Dùng [hướng dẫn triển khai](../agent/windows/DEPLOYMENT.md) và [hướng dẫn thực nghiệm](../docs/guides/HuongDanThucNghiemM1-M6.md). Chạy Backend HTTPS, Dashboard chế độ API thật, Agent đã ghép đúng hồ sơ Child Lab. `run_demo.bat` chỉ dành cho tập thao tác với dữ liệu mô phỏng.
- [ ] Dùng máy lab hoặc máy ảo có tài khoản Child tiêu chuẩn. Giữ phiên trẻ hoạt động. Nếu chỉ có một màn hình, quay riêng từng góc, ghép bằng cùng thiết bị, phiên bản và thời điểm. Việc chuyển tài khoản có thể ngắt bộ đếm.
- [ ] Mở sẵn Dashboard phụ huynh, cửa sổ riêng cho `child-view`, khay hệ thống của Child, trang thử và đồng hồ bấm giây. Bật thông báo Windows trên máy thử. Quay thử 10 giây để chắc chắn video ghi cả cửa sổ bật lên. Trình ghi một cửa sổ có thể bỏ sót Tray và màn hình khóa.
- [ ] Chỉ dùng tài khoản, tệp và miền thử nghiệm. Đóng tài liệu cá nhân, tắt thông báo ứng dụng khác, ẩn mật khẩu, mã ghép, token, IP riêng và tên thật. Cắt đoạn đăng nhập lại Windows.
- [ ] Chuẩn bị dữ liệu đã phát sinh từ Agent cho báo cáo ngày/tuần. Ghi lại giá trị hạn mức, lịch và luật gốc để khôi phục. Không cấp thêm giờ, miễn hôm nay hoặc khóa thủ công trước cảnh F1.
- [ ] Phân vai nếu có ba người. TV1 theo dõi API, DNS và bằng chứng. TV2 điều khiển Child và Tray. TV3 thao tác Dashboard, bấm giờ và đọc lời bình.

**Kiểm tra nhanh trên máy Agent** bằng PowerShell quản trị, ngoài khung hình.

```powershell
Get-Service OpenGuardKidsB05
Get-Content "$env:ProgramData\OpenGuardKidsB05\status.json" -Raw |
    ConvertFrom-Json |
    Select-Object connectivity,applied_policy_version,dns_active,measured_active_seconds,service_pid,helper_pid
```

Chỉ bắt đầu cảnh thật khi dịch vụ Running, kết nối online, có phiên bản đã áp dụng, có tiến trình hỗ trợ và bộ đếm tăng khi Child thao tác. Cảnh DNS cần `dns_active = True`. Nếu thiếu dịch vụ, hoàn tất cài đặt và ghép máy trước. Nếu phải quay bổ sung từ một lần thử cũ, ghi ngày và bản thử trên hình.

## Thứ tự quay thực tế

1. **Quay F1 trước.** Dùng một trạng thái lab riêng còn hơn 10 phút cho cảnh báo. Quay ca hạn mức 3 phút trên hồ sơ thử có bộ đếm ngày bằng 0. Không xóa dữ liệu đang dùng để tạo điều kiện này.
2. **Khôi phục thời gian sử dụng** và lịch cho phép. Chờ Agent áp dụng rồi quay ứng dụng, DNS, yêu cầu và báo cáo. Quay cảnh đối chứng trước khi bật mỗi luật.
3. **Quay khóa thủ công và dừng API cuối cùng.** Giữ quyền truy cập Dashboard phụ huynh độc lập để khôi phục. Nếu chỉ có một máy, chuẩn bị sẵn cách chuyển về quản trị viên.
4. **Dựng lại theo bảng thời gian.** Đặt nhãn “Máy phụ huynh”, “Máy trẻ”, “Đã rút ngắn thời gian chờ” và “Lượt thử riêng” ở đúng cảnh. Không ghép hai lượt thành một phép đo liên tục.

## Lời dẫn và thao tác theo cảnh

### 00:00–00:20 · Trẻ biết ứng dụng đang chạy

**Quay** — Trên máy trẻ, mở biểu tượng Tray → **Phần mềm này làm gì?**. Giữ khung hình đủ lâu để đọc phần dữ liệu được ghi nhận và thời gian còn lại.

**Lời dẫn** — “OpenGuard Kids giúp gia đình thống nhất thời gian sử dụng máy tính. Trẻ có thể xem thời gian còn lại, biết vì sao một hoạt động bị giới hạn và gửi yêu cầu cho phụ huynh.”

### 00:20–00:55 · Chính sách đi từ Dashboard đến Agent

1. Mở **Trẻ & Thiết bị**, chỉ đúng hồ sơ và máy online. Nếu có clip ghép máy, chèn 3–5 giây đã che kín mã. Máy đã ghép không cần ghép lại.
2. Mở lịch 7 × 48, đổi một ô 30 phút ở khung giờ khác để tránh khóa phiên đang quay. Chỉ ra hạn mức ngày thường và cuối tuần.
3. Bấm **Lưu chính sách**. Quay phiên bản trên máy chủ tăng, sau đó phiên bản đã áp dụng bắt kịp. Làm mới dữ liệu nếu cần. Nếu hai phiên bản vẫn lệch, chú thích “đang chờ đồng bộ”.

**Lời dẫn** — “Mỗi ô tương ứng 30 phút. Khi tôi lưu, máy chủ tạo phiên bản mới. Tôi kiểm tra số phiên bản trên máy trẻ để biết luật đã có hiệu lực.”

### 00:55–02:15 · Cảnh báo, lưu bài và khóa phiên

**Lượt A, khoảng 40 giây trong video.** Chọn đúng hạn mức của ngày hiện tại. Đặt tổng hạn mức cao hơn số phút đã dùng khoảng 12 phút, lịch đang cho phép và không có cấp giờ bổ sung. Duy trì thao tác bình thường. Quay thông báo thật ở cả ba mốc **10 phút**, **5 phút**, **1 phút**. Giữ mỗi thông báo khoảng 3–5 giây. Gắn nhãn khi cắt đoạn chờ.

**Lượt B, khoảng 40 giây trong video.** Chèn tiêu đề “Thử riêng hạn mức 3 phút”. Dùng hồ sơ thử mới bắt đầu ngày, đặt hạn mức 3 phút và chờ áp dụng. Mở tệp nháp không chứa dữ liệu thật, gõ vài chữ. Ghi lại lúc hết hạn, thông báo **60 giây lưu bài**, thao tác lưu, thời điểm khóa và đồng hồ. Đối chiếu riêng thời gian sử dụng và ân hạn. Nếu không có hồ sơ sạch, tiếp tục lượt A tới khi khóa và ghi đúng hạn mức đã dùng.

**Lời dẫn** — “Trẻ được nhắc ở ba mốc trước khi hết giờ. Khi hết hạn mức, em có thêm 60 giây để lưu bài. Đây là lúc phiên Windows bị khóa.”

**Điểm dễ sai** — Hạn mức 3 phút không thể tạo cảnh báo 10 và 5 phút. Không dùng nút khóa thủ công để minh họa khóa do hết giờ. Nếu chỉ quay được màn hình đen khi Windows khóa, dùng góc quay ngoài hoặc quay cửa sổ máy ảo từ máy chủ, tránh ghi thông tin đăng nhập.

### 02:15–03:05 · Chặn ứng dụng dù đổi tên

1. Trên máy thử, chuẩn bị trước một ứng dụng vô hại và bản sao đổi tên. Dùng tệp thử riêng, không sửa tệp hệ thống. Nếu dùng [ứng dụng mẫu của nhóm](../scripts/windows_demo_app.py) đã đóng gói, mở Task Manager vì ứng dụng chỉ chạy chờ.
2. Chạy bản đổi tên trước khi thêm luật để cho thấy nó hoạt động. Cho thấy hai bản có cùng SHA-256. Ví dụ với hai tệp đã chuẩn bị trong thư mục hiện tại:

```powershell
Get-FileHash -LiteralPath .\OGKDemo.exe, .\game.exe -Algorithm SHA256 |
    Format-Table Hash,Path -AutoSize
```

3. Trong **Quy tắc ứng dụng (Tên + SHA-256)**, nhập tên gốc và mã băm đầy đủ, bấm **Thêm quy tắc ứng dụng**, chọn **Chặn**, lưu và chờ Agent áp dụng. Không tạo luật riêng cho tên mới.
4. Trên Child, mở lại `game.exe`. Quay tiến trình xuất hiện rồi bị kết thúc và giữ rõ **cửa sổ giải thích lý do chặn**. Nếu ứng dụng mẫu tự hết thời gian chạy, quay lại bằng lượt mới để phân biệt với tác động của luật.

**Lời dẫn** — “Hai tệp này có tên khác nhau nhưng cùng mã băm. Luật dùng mã băm để nhận diện bản đổi tên. Trẻ nhận được thông báo giải thích vì sao ứng dụng bị đóng.”

Nếu dùng ứng dụng mẫu, ghi đúng tên mẫu. Đề bài minh họa bằng Notepad đổi tên. Không nhận là đã thử Notepad nếu dùng tệp khác.

### 03:05–04:00 · Lọc web và SafeSearch

- **20 giây** — Cho thấy `example.com` truy cập được trước khi thêm luật. Vào **Lọc web → Chặn cứng → Thêm miền → Lưu cấu hình lọc web**. Chờ phiên bản khớp. Mở lại bằng hồ sơ thử dùng DNS hệ thống và chưa lưu kết quả. Quay lỗi trình duyệt cùng phản hồi DNS.
- **10 giây** — Thử thêm `tongdai111.vn` vào danh sách chặn cứng. Quay thông báo bảo vệ và giữ nguyên cấu hình. Không cần truy cập dịch vụ cứu trợ.
- **25 giây** — Bật SafeSearch, lưu và chờ đồng bộ. Quay truy vấn Google cùng trạng thái SafeSearch trên trình duyệt. Dùng truy vấn lành mạnh. Chỉ kết luận phần thực sự quan sát được.

```powershell
nslookup example.com 127.0.0.1
nslookup www.google.com 127.0.0.1
```

**Lời dẫn** — “Máy trẻ hỏi DNS cục bộ. Với miền bị chặn, proxy trả về NXDOMAIN. Hệ thống bảo vệ miền hỗ trợ trẻ em và áp dụng SafeSearch cho miền Google đã cấu hình.”

Có thể chèn ảnh Wireshark của đúng lượt thử thay cho thời gian chờ. Một miền mẫu không chứng minh tỷ lệ chặn trên cả bộ kiểm thử.

### 04:00–04:45 · Trẻ xin thêm giờ

1. Chọn phiên được phép sử dụng, không có khóa thủ công. Quay thời gian còn lại trước khi gửi.
2. Tại Tray chọn **Xin thêm giờ / Báo chặn nhầm → Xin thêm giờ**. Chọn 15 phút nếu có và nhập “Em cần hoàn thành bài tập”.
3. Phụ huynh mở **Yêu cầu**, chỉ đúng nội dung, duyệt một lần. Quay kết quả trên Dashboard rồi quay thời gian mới trên Tray. Đối chiếu số phút được cấp, có tính đến thời gian vừa sử dụng.

**Lời dẫn** — “Yêu cầu đi từ khay hệ thống của trẻ đến tài khoản phụ huynh. Sau khi duyệt, chúng ta kiểm tra thời gian còn lại ngay trên máy trẻ.”

### 04:45–05:20 · Lệnh khóa thủ công

1. Trên Dashboard chọn đúng máy thử → **Khóa máy ngay**. Ghi thời điểm gửi, trạng thái lệnh và thông báo lưu bài nếu xuất hiện.
2. Giữ hình xác nhận từ thiết bị và kết quả thực tế ở phiên Child. Phân biệt thời điểm nhận lệnh, xác nhận thực thi và màn hình khóa. Muốn công bố số giây phải có đồng hồ và hai mốc đo rõ ràng. Không dùng đoạn đã cắt để kết luận độ trễ dưới 5 giây.
3. Chọn **Hủy khóa thủ công → Gửi lệnh hủy khóa**, chờ xác nhận rồi đăng nhập lại Windows ngoài khung hình. Gỡ luật khóa không tự đăng nhập Windows.

**Lời dẫn** — “Tôi theo dõi trạng thái của lệnh đến khi thiết bị phản hồi, rồi kiểm tra tác động trực tiếp trên máy trẻ.”

### 05:20–06:00 · Minh bạch hai chiều

**Quay** — Chọn đúng hồ sơ và cùng khoảng ngày trên hai cửa sổ. Ở vai trò phụ huynh, mở báo cáo ngày/tuần, thời lượng ứng dụng và lượt chặn. Chuyển sang tài khoản `child-view`, mở báo cáo và nhật ký thay đổi vừa tạo. Chỉ ra phần trẻ có thể xem và vị trí không có quyền chỉnh sửa. Nếu dữ liệu chưa cập nhật, đợi đồng bộ trước khi ghi hình.

**Lời dẫn** — “Cả hai bên cùng xem số liệu của hồ sơ này. Trẻ có thể kiểm tra ai đã đổi luật và khi nào, nhưng không tự sửa chính sách.”

### 06:00–06:30 · Phục hồi và kết luận

**Quay nếu đã chạy thử ổn định** — Dừng riêng API trong lab, giữ Agent chạy và cho thấy luật đã lưu vẫn có hiệu lực. Khởi động lại API, quay trạng thái online. Chú thích đoạn rút ngắn. Không gọi đây là mất mạng nếu Backend dùng localhost. Chỉ nói sự kiện được đồng bộ đủ nếu đã đối chiếu UUID.

**Phương án dự phòng** — Dùng 30 giây cuối để hiển thị bảng kết quả thực tế của bản quay, ghi ngày, môi trường và một giới hạn. Không cần gây sự cố trực tiếp trong lúc thu hình.

**Lời kết** — “Nhóm đã trình diễn việc đặt luật, phản hồi trên máy trẻ và quyền xem lại lịch sử. Lọc DNS có giới hạn khi ứng dụng dùng đường phân giải khác. Các phép đo chi tiết và phạm vi kiểm thử được ghi trong phụ lục kỹ thuật mạng.”

## Cảnh tùy chọn và xử lý khi quay lỗi

| Tình huống | Cách xử lý |
|---|---|
| Muốn quay xóa dữ liệu | Chỉ dùng hồ sơ dùng một lần, quay cuối cùng sau khi lưu bằng chứng. Phân biệt xác nhận máy chủ với xác nhận Agent. Không xóa hồ sơ chính để làm video. |
| Agent chưa nhận luật | Kiểm tra đúng thiết bị, hai phiên bản, kết nối và phiên Child. Không coi nút Lưu là bằng chứng đã thực thi. |
| Không thấy cảnh báo | Kiểm tra thời gian còn lại, trạng thái phiên, quyền thông báo và vùng ghi. Quay lại cảnh thật, không dựng thông báo giả. |
| DNS vẫn vào được | Kiểm tra DNS của máy lab, bộ đệm và hồ sơ trình duyệt. Nếu chỉ xác minh được bằng truy vấn trực tiếp, ghi rõ giới hạn. |
| Video vượt 7 phút | Cắt đăng nhập, nhập liệu, chờ đồng bộ và cảnh phụ. Giữ cảnh báo, lưu bài, khóa thật và lý do chặn. |
| Muốn đưa số liệu M4–M6 | Chèn bảng ngắn có ngày và bản build. Không cần quay 30 lần thử hay một giờ sử dụng. |

## Kiểm tra trước khi xuất

- [ ] Mỗi cảnh chính có thao tác và kết quả quan sát được. Đã phân biệt minh họa, thử nghiệm thật và kết quả từ lượt trước.
- [ ] Thấy rõ ba cảnh báo, ân hạn, thao tác lưu, khóa phiên và cửa sổ giải thích khi chặn ứng dụng.
- [ ] Không lộ bí mật, thông tin cá nhân hoặc nội dung trên máy thật. Đã xem lại cả các khung hình lúc chuyển cửa sổ.
- [ ] Có thuyết minh hoặc phụ đề tiếng Việt, chữ đủ lớn, video dài 5–7 phút. Mở lại tệp `demo/video.mp4` để kiểm tra hình và tiếng.
- [ ] Khôi phục hạn mức, lịch, luật thử, trạng thái khóa, API và DNS của môi trường lab.

