# Kịch bản video demo 5–7 phút — OpenGuard Kids

Video giới thiệu luồng đầy đủ từ Dashboard qua Backend tới Agent/Tray trên máy trẻ. TV3 phụ trách kịch bản và dựng video; TV1 chuẩn bị API/dữ liệu/DNS, TV2 chuẩn bị Windows Agent và môi trường lab; cả nhóm đối chiếu kết quả trước khi quay.

**Trạng thái:** Đã có kịch bản và bản đóng gói Windows từng chạy trong VM hai tài khoản. `demo/video.mp4` chưa được ghi hình; còn cần chốt bản tích hợp, kết quả nghiệm thu và dữ liệu demo của cả hệ thống. Các lỗi ổn định ngày 08/12 và việc còn mở xem trong [tiến độ](../docs/management/PROGRESS.md).

## Điều kiện trước khi bấm quay

1. Chuẩn bị tài khoản lab, Backend HTTPS, Dashboard ở chế độ API và Agent đã enroll theo [hướng dẫn triển khai toàn hệ thống](../agent/windows/DEPLOYMENT.md). Dùng dữ liệu thử nghiệm đi qua API/Agent thật cho phần nghiệm thu; kiểm tra Service, Tray và DNS cùng hoạt động trên bản sẽ quay.
2. Che toàn bộ secret/token/IP thật nếu ghi màn hình thật.
3. Có thuyết minh hoặc phụ đề tiếng Việt rõ ràng; độ dài chuẩn **5–7 phút**.

## Phân cảnh chi tiết (Shot List)

| Thời lượng | Phân cảnh | Người trình bày | Nội dung cần thể hiện |
|---|---|---|---|
| `0:00 – 0:45` | 1. Giới thiệu & Nguyên tắc NT1–NT6 | TV3 | Giới thiệu bài toán OpenGuard Kids ("đồng hành minh bạch, không theo dõi lén"). Cho thấy biểu tượng Tray công khai ở khay hệ thống và tab *"Phần mềm này làm gì?"* ngôn ngữ cấp 1. |
| `0:45 – 1:45` | 2. Đăng nhập, CSRF & Ghép thiết bị (T01–T02) | TV1 + TV3 | Đăng nhập tài khoản phụ huynh (`≥ 10 ký tự`, Argon2id + cookie HttpOnly + CSRF), tạo mã ghép 8 ký tự (hạn 10 phút, dùng 1 lần) và minh họa mã hết hạn/dùng lại bị từ chối. |
| `1:45 – 2:45` | 3. Lịch 7×48, Policy ký số Ed25519 & Xung đột 409 | TV3 + TV1 | Chỉnh khung giờ 30 phút (kiểm tra chặn lịch trùng/qua nửa đêm), lưu chính sách `v1 → v2` có chữ ký Ed25519 và giải thích `server_policy_version` vs `applied_policy_version`, `409 VERSION_CONFLICT`. |
| `2:45 – 3:45` | 4. Trải nghiệm của trẻ trên Tray, Yêu cầu & Lệnh khẩn (T09–T10) | TV2 + TV3 | Trẻ gửi yêu cầu *"Xin thêm giờ"* / *"Báo chặn nhầm"* (kể cả trạng thái offline *"Chưa gửi"*); phụ huynh duyệt 1 lần (atomic); gửi lệnh `LOCK_SESSION` và nhấn mạnh `queued → delivered → executed` (không báo thành công trước ACK). |
| `3:45 – 4:45` | 5. Lọc web 6 nhóm, NT6 Protected Allowlist & SafeSearch (T13–T15) | TV1 + TV2 | Trình bày bảng phân loại 215 tên miền, chứng minh `tongdai111.vn` bị khóa bảo vệ không thể chặn, và giới hạn trung thực của DNS proxy (DoH/VPN/Admin — M2, M3). |
| `4:45 – 5:45` | 6. Minh bạch hai chiều `child-view`, Audit & Xóa toàn bộ dữ liệu (NT5, T23) | TV3 | Đăng nhập `child-view`: trẻ xem cùng báo cáo ngày/tuần và nhật ký sửa luật nhưng không có nút sửa. Quay lại phụ huynh kích hoạt nút *"Xóa toàn bộ dữ liệu của con tôi"* 2 bước (server purge + lệnh `DELETE_ALL_DATA` cho agent). |
| `5:45 – 6:30` | 7. Tổng kết kết quả kiểm thử & Giới hạn | Cả nhóm | Trình bày kết quả Backend, Agent, Dashboard/Tray theo evidence của bản quay; ghi ngày và môi trường, nêu các ca chưa đạt/chưa chạy cùng hướng mở rộng (2FA, YouTube Restricted, WFP/HTTP proxy). |
