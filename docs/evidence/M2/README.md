# M2. So sánh các phương án chặn website

[Bảng so sánh và lý do chọn DNS proxy](M2-comparison.md) trích từ mục M2 của `docs/BaoCaoKyThuatMang.md`. Bảng đánh giá tệp hosts, DNS proxy, proxy HTTP(S) và WFP theo độ chính xác, khả năng chặn HTTPS, chi phí hiện thực và bảo trì, khả năng bị vượt và ảnh hưởng đến hiệu năng.

## Minh chứng bổ trợ

Các liên kết dưới đây trỏ trực tiếp đến tệp gốc trong `docs/evidence/` để tránh trùng lặp dữ liệu.

| Tệp gốc | Nội dung cần đối chiếu |
|---|---|
| [M1/M1-04-dns-query-response.jpg](../M1/M1-04-dns-query-response.jpg) | Truy vấn và phản hồi DNS khi áp dụng luật chặn. |
| [F2-loopback-2026-12-28.json](../F2-loopback-2026-12-28.json) | Các ca kiểm tra DNS trên IPv4 và IPv6 qua UDP và TCP với máy chủ DNS mô phỏng trong lab. |
| [M3/proxy-loopback.json](../M3/proxy-loopback.json) | So sánh kết quả khi hỏi DNS của OGK và khi proxy HTTP tự phân giải tên miền. |
| [TV2-bypass-2026-12-07.json](../TV2-bypass-2026-12-07.json) | Thử nghiệm các đường vòng như DNS trực tiếp, DoH, DoT và truy cập bằng IP. |
| [TV2-performance-2026-12-07.json](../TV2-performance-2026-12-07.json) | Tài nguyên của agent và độ trễ DNS trên máy ảo. Proxy dùng bộ nhớ đệm SafeSearch nên số đo có cả ảnh hưởng của bộ nhớ đệm. |

Các phép thử trên minh họa cách OGK hoạt động và giới hạn của phương án đã chọn. Nhóm chưa đo hiệu năng của cả bốn phương án trong cùng điều kiện.
