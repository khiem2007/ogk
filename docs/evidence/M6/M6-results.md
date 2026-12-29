### 6.3. Độ chính xác bộ đếm trong một giờ (M6-A, F1)

Ngày 29/12/2026, người đo ghi nhận khoảng 15:33–16:33 (UTC+7) với độ chính xác đến phút. Để tính lại từ CSV, nhóm quy ước hai mốc cùng bắt đầu ở giây 00 và lấy mẫu gần nhất mỗi 10 phút. Observer dùng đồng hồ đơn điệu. Hai mẫu đầu và cuối cách nhau đúng 3.600,000 giây theo `elapsed_s`. Mốc đồng hồ bấm tay chính xác đến giây chưa được cung cấp.

| Phút | Giờ Việt Nam | Observer (s) | Bộ đếm (s) | Tăng (s) | Lệch so với mốc danh định (s) | Trạng thái | PID Helper |
|---:|---|---:|---:|---:|---:|---|---:|
| 0 | 15:33:00.037 | 577.750 | 5959 | 0 | +0 | online | 3244 |
| 10 | 15:43:00.038 | 1177.750 | 6560 | 601 | +1 | online | 3244 |
| 20 | 15:53:00.037 | 1777.750 | 7160 | 1201 | +1 | online | 3244 |
| 30 | 16:03:00.038 | 2377.750 | 7760 | 1801 | +1 | online | 3244 |
| 40 | 16:13:00.038 | 2977.750 | 8360 | 2401 | +1 | online | 3244 |
| 50 | 16:23:00.038 | 3577.751 | 8959 | 3000 | +0 | online | 3244 |
| 60 | 16:33:00.038 | 4177.750 | 9530 | 3571 | -29 | degraded | 0 |

Agent ghi nhận **9.530 − 5.959 = 3.571 giây** (59 phút 31 giây). So với khoảng quy ước 3.600 giây, độ lệch có dấu là −29 giây, sai số tuyệt đối là **29 giây** và sai số tương đối là **0,8056%**. Trong 50 phút đầu, độ lệch tại mỗi mốc kiểm tra không vượt quá 1 giây.

**Đánh giá F1.** Kết quả ước tính nằm trong ngưỡng 30 giây/giờ, còn dư 1 giây. Chưa đủ căn cứ nghiệm thu chính thức. Nếu cùng bắt đầu và kết thúc ở giây 02 của hai phút đã cho thì sai số thành 31 giây. Cần đối chiếu mốc bấm giờ hoặc đo lại khi phiên Child duy trì hoạt động suốt giờ đo.

**Diễn biến cuối lượt.** Bộ đếm đạt 9.530 giây lúc 16:32:30.287 rồi đứng yên đến hết tệp. Lúc 16:32:41.288, Helper chuyển từ PID 3244 sang 0 và trạng thái chuyển sang `degraded`. Dịch vụ giữ PID 6020, phiên bản chính sách 57 và DNS bật. CSV không cho biết nguyên nhân Helper dừng. Không thể quy toàn bộ 29 giây chênh lệch cho sai số đồng hồ.

**Phạm vi kiểm tra.** Nhật ký có 15.315 mẫu từ 15:29:25.538 đến 16:33:14.038. Khoảng chính có 14.401 mẫu, gồm 14.325 online và 76 degraded. Đối chiếu riêng 60 phút đầu tệp cho kết quả 3.566 giây, có đổi Helper. Khoảng online liên tục từ 15:31:10.538 đến 16:31:10.538 cho 3.600 giây. Hai khoảng này chỉ dùng kiểm tra chéo, không thay thế mốc người đo cung cấp.

![Diễn biến bộ đếm M6-A](usage-deviation.png)

[Bảng 7 mốc](usage-accuracy.csv) · [Thay đổi trạng thái](status-transitions.csv)

### 6.4. Kiểm tra bổ sung M6-B

Chưa có mốc thao tác để xác nhận ba ca sau. Ghi riêng bộ đếm ngay trước và sau từng thao tác, thời lượng thực và trạng thái Helper trong phiên Child.

| Ca | Thời lượng | Kỳ vọng | Kết quả |
|---|---:|---|---|
| Khóa bằng Win+L | 120 s | Không cộng phần thời gian khóa | Chưa có số đo |
| Idle | 420 s | Cộng tối đa khoảng 300 s với ngưỡng mặc định | Chưa có số đo |
| Sleep S3 | 120–180 s | Không cộng thời gian ngủ | Kiểm tra hỗ trợ bằng `powercfg /a` trước khi thử |
