# Bằng chứng kiểm thử OpenGuard Kids

Thư mục lưu kết quả kiểm thử Backend, Windows Agent, Dashboard/Tray và các lần tích hợp. Đọc [tiến độ chung](../management/PROGRESS.md) trước để biết bản ghi nào còn phản ánh tình trạng hiện tại.

| Phần việc | Tài liệu chính | Phạm vi |
|---|---|---|
| Backend — TV1 | [A12: review tích hợp và bảo mật](A12-backend-review.md) | API, ownership/CSRF, enrollment, sự kiện, yêu cầu/lệnh và cấu hình triển khai tại thời điểm review |
| Windows Agent — TV2 | [B01: Windows lab](B01-windows11-vm-2026-12-06.md), [B05: Service](B05-windows-service-2026-12-06.md), [bàn giao 07/12](TV2-handoff-2026-12-07.md) | Service/helper, IPC, DNS, đồng bộ, đóng gói và các ca đã chạy trên VM |
| Dashboard/Tray — TV3 | [C01: UI/UX](C01-ui-ux-plan.md), [C02: build](C02-dashboard-build.md), [C05: Tray](C05-tray-tests.md), [C09: E2E](C09-e2e-results.md) | Giao diện, unit tests, E2E Demo và E2E với FastAPI thật |
| Tích hợp và ổn định | [Điều tra 08/12](TV2-stability-audit-2026-12-08.md), [clock/profile](TV2-clock-and-profile-findings-2026-12-08.md), [báo cáo mạng M1–M6](../BaoCaoKyThuatMang.md) | Độ trễ, usage, mất mạng/API, kết quả thất bại và phần cần chạy lại |
| Hồi quy sau kiểm thử 14/12 | [Bản ghi sửa lỗi 15/12](E2E-fixes-2026-12-15.md) | Các lỗi từ máy thật đã sửa trong source, test tự động và những ca Windows/Docker còn phải thử |
| Rà soát & sửa lỗi 22/12 — TV3 | [Báo cáo tiến độ & sửa lỗi 22/12](TV3-progress-and-bugfix-report-2026-12-22.md) | Tổng hợp tiến độ TV1–TV3, đánh giá chức năng theo góc nhìn người dùng thật, 12 lỗi đã sửa trên nhánh `khoa` và đầu việc còn lại trước khi nộp |

Tên file có TV1/TV2/TV3 hoặc mã A/B/C giúp truy vết người và đầu việc tạo bằng chứng. Các bản ghi cũ được giữ để đối chiếu; số test, hash binary và kết luận chỉ có giá trị trong môi trường và phiên bản đã nêu.

Mỗi lần bổ sung cần ghi ngày, commit/hash, môi trường, người chạy, bước thử, kết quả mong đợi/thực tế và giới hạn. Loại secret và dữ liệu cá nhân khỏi log/ảnh. Ca chưa chạy hoặc thất bại phải giữ đúng trạng thái cho đến khi có kết quả mới.
