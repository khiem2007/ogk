# M6 | 29/12/2026

## Máy 1

Giải nén gói bên ngoài repo. Chép thư mục docs/evidence/M6 vào đúng vị trí trong repo ogk. Chép M6-report.patch vào thư mục gốc ogk. Mở PowerShell ở gốc repo và chạy từng lệnh sau. Chỉ chạy lệnh thứ hai khi lệnh đầu thành công.

```powershell
git apply --check .\M6-report.patch
git apply .\M6-report.patch
```

Nếu báo cáo đã thay đổi và không áp dụng được bản vá, dùng nội dung M6-results.md để cập nhật mục 6.3 và 6.4. Hình là biểu đồ dựng từ CSV. Giữ riêng ảnh gốc U0/U1, ảnh Lock/Idle/Sleep và ảnh Báo cáo & Audit. Không dùng biểu đồ thay cho ảnh chụp màn hình. Nhật ký gốc giữ ở runtime/measurements trên máy đo.

## Máy 2

Chép M6-extra.py vào thư mục gốc ogk trên máy Child. Mở hai cửa sổ PowerShell quản trị trong phiên Child, cùng đứng tại gốc repo. Chỉ tiến hành khi Agent online, Helper PID khác 0 và thời gian còn lại đủ cho bài thử.

Cửa sổ thứ nhất

```powershell
New-Item -ItemType Directory -Force .\runtime\measurements
py -3.13 .\scripts\ogk_lab_observer.py watch .\runtime\measurements\M6-extra.csv
```

Nếu file CSV đã có, đặt tên mới để giữ lượt cũ. Cửa sổ thứ hai

```powershell
powercfg /a
py -3.13 .\M6-extra.py
```

Dùng đồng hồ ngoài để bấm giờ. Làm theo lời nhắc trong cửa sổ thứ hai. Khóa 120 giây, không tương tác 420 giây, Sleep 120–180 giây nếu có S3. Chọn s để bỏ qua nếu máy thiếu S3. Đảm bảo máy không tự khóa hoặc ngủ giữa pha Idle. Công cụ chỉ đọc trạng thái, không tự khóa máy hoặc tạo tương tác.

Sau mỗi ca, chờ Agent online ổn định trước khi sang ca sau. Mốc Enter có thể bao gồm thời gian thao tác và độ trễ ghi trạng thái. Kiểm tra lại chuỗi Observer, nhất là các dòng thay đổi PID. Sau ca cuối, nhấn Ctrl+C ở cửa sổ thứ nhất. Giữ M6-extra.csv và bảng M6-extra-summary-*.csv trong docs/evidence/M6 để đối chiếu. Chụp ảnh trạng thái từng pha và Báo cáo & Audit, che thông tin nhạy cảm. Khôi phục thiết lập nguồn và hạn mức cũ.
