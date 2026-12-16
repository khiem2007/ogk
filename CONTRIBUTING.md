# Làm việc nhóm

Backend/DNS, Windows Agent và Dashboard/Tray là ba phần cùng tạo nên OGK. Mỗi người chịu trách nhiệm mã và kiểm thử phần mình, đồng thời review các thay đổi ảnh hưởng đến API/IPC mà mình sử dụng. Xem [phân công](docs/PHAN_CONG.md) và [chuẩn bị tuần đầu](docs/KHOI_DONG_NHOM.md).

1. Chọn một mã việc trong docs/PHAN_CONG.md. Ghi tên thật/GitHub handle khi nhóm chốt danh sách.
2. Tạo nhánh `feat/TV1-A03-auth` hoặc `fix/TV2-B05-ipc`; một PR giải quyết một đầu việc.
3. Chốt schema/fixture trước nếu thay contract. Người dùng contract phải review thay đổi.
4. Commit code cùng test có ý nghĩa và tài liệu. Không commit DB, secret, token hoặc log chứa dữ liệu thật.
5. PR nêu vấn đề, hành vi sau sửa, mã công việc, kiểm thử đã chạy và giới hạn. Một người khác review trước merge.
6. Cập nhật docs/PROGRESS.md, liên kết evidence đến commit và ca thử. Không đổi “chưa chạy” thành “pass”.

Review mặc định: TV1 → TV2 → TV3 → TV1; riêng IPC cả TV2 và TV3, contract cả ba cùng xem.
Branch protection và collaborator chưa được cấu hình; quy trình review hiện là thỏa thuận nhóm.
Không thử kill process, khóa phiên hay đổi DNS trên máy đang làm việc; dùng Windows VM của nhóm.
Các script cài/gỡ và spike mặc định dry-run, thay đổi thật phải có rollback.

## Viết tài liệu

README chung nên bắt đầu bằng mục đích, chức năng và cách chạy; phần kỹ thuật chi tiết dẫn sang tài liệu của module. Khi mô tả toàn dự án, bao quát Backend, Windows Agent và Dashboard/Tray. Dùng tên thành phần để giải thích chức năng, giữ TV1–TV3 trong phân công, review và bằng chứng khi cần xác định trách nhiệm.

Viết câu ngắn, cụ thể và tránh lặp lại khẩu hiệu hoặc các đoạn “đã tạo cấu trúc” khi mã đã có. Phân biệt kế hoạch, phần đã triển khai và kết quả đã kiểm chứng. Số test, trạng thái PASS hay nhận xét về bản đóng gói phải kèm ngày/môi trường hoặc liên kết evidence; không sửa lịch sử để làm đẹp tiến độ.

Bố cục tài liệu được tham khảo từ [AdGuard Home](https://github.com/AdguardTeam/AdGuardHome#readme) và [Full Stack FastAPI Template](https://github.com/fastapi/full-stack-fastapi-template#readme): giới thiệu rõ chức năng, có hướng dẫn bắt đầu và dẫn tới tài liệu từng thành phần. Nội dung và giới hạn của OGK cần phản ánh đúng mã nguồn của nhóm.
