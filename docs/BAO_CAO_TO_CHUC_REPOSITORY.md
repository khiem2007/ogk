# Báo cáo tổ chức repository OpenGuard Kids

Ngày thực hiện: 26/12/2026

## 1. Cấu trúc sau khi tổ chức

- [agent/](../agent/) giữ nguyên các module, `requirements.txt`, README và hướng dẫn triển khai.
- [server/](../server/) giữ nguyên FastAPI application, migrations, requirements, Alembic và tests; [server/seed/](../server/seed/) đang trống.
- [dashboard/](../dashboard/) giữ nguyên React/TypeScript, cấu hình và các tests gốc.
- [tests/](../tests/) có các bản sao test Python ở [tests/agent/](../tests/agent/) và [tests/server/](../tests/server/). Các thư mục [tests/dashboard/unit/](../tests/dashboard/unit/), [tests/dashboard/e2e/](../tests/dashboard/e2e/) và [tests/screenshots/](../tests/screenshots/) đang trống.
- [docs/](./) giữ nguyên tài liệu hiện có; [demo/](../demo/) giữ kịch bản, chưa có video.
- README vẫn nằm ở [root](../README.md). Các thư mục hỗ trợ [contracts/](../contracts/), [scripts/](../scripts/) và [deploy/](../deploy/) được giữ nguyên.

Các thư mục `tests/unit/`, `tests/integration/` và cache có trước vẫn được giữ nguyên, không di chuyển hay xóa.

## 2. Thay đổi đã thực hiện

| Đường dẫn ban đầu | Đường dẫn mới | Thao tác | Lý do |
|---|---|---|---|
| [agent/tests/](../agent/tests/) | [tests/agent/](../tests/agent/) | Sao chép nguyên trạng 43 file test | Tập hợp test nộp, giữ bản gốc để chạy theo cấu hình hiện tại |
| [server/tests/](../server/tests/) | [tests/server/](../tests/server/) | Sao chép nguyên trạng 17 file test và `conftest.py` | Tập hợp test nộp, giữ bản gốc và fixture |
| — | [tests/agent/](../tests/agent/), [tests/server/](../tests/server/), [tests/dashboard/](../tests/dashboard/), [tests/dashboard/unit/](../tests/dashboard/unit/), [tests/dashboard/e2e/](../tests/dashboard/e2e/), [tests/screenshots/](../tests/screenshots/), [server/seed/](../server/seed/) | Tạo 7 thư mục | Đáp ứng cấu trúc định hướng, không tạo placeholder |

Không di chuyển hay đổi tên file hiện có. Không sao chép test Dashboard: Vitest dùng import tương đối từ `dashboard/src`, còn Playwright discovery trỏ đến `dashboard/e2e`; bản sao ở cấu trúc tập trung sẽ không hoạt động đúng nếu không sửa nội dung/cấu hình. Ảnh có sẵn là ảnh giao diện SafeSearch, không phải ảnh kết quả chạy kiểm thử tự động nên không đưa vào `tests/screenshots/`.

## 3. Đối chiếu 11 sản phẩm mục 8 của đề bài

| # | Sản phẩm | Đường dẫn | Trạng thái cấu trúc | Phần còn thiếu |
|---|---|---|---|---|
| 1 | Agent | [`/agent`](../agent/) | Đã có và đúng vị trí | Chưa xác minh cài đặt/chạy trên Windows sạch |
| 2 | Server | [`/server`](../server/) | Đã có và đúng vị trí | `server/seed/` trống, chưa có seed độc lập. Tài khoản lab được tạo cục bộ; README không có credential demo cố định |
| 3 | Dashboard | [`/dashboard`](../dashboard/) | Đã có và đúng vị trí | Chưa chạy lại kiểm tra trên trình duyệt điện thoại |
| 4 | Tests | [`/tests`](../tests/) | Đã tổ chức lại | Chưa chạy lại; thiếu ảnh kết quả kiểm thử |
| 5 | Báo cáo chính | [`/docs/BaoCao.docx`](BaoCao.docx) | Có sản phẩm nhưng chưa xác minh nội dung | Có đề cập đóng góp và phần trăm; metadata DOCX ghi 1 trang, cần xác minh bản hiển thị có đạt 20–30 trang |
| 6 | Báo cáo mạng | `/docs/BaoCaoKyThuatMang.pdf` | Chưa có sản phẩm | Có [bản Markdown](BaoCaoKyThuatMang.md), chưa có PDF M1–M6 |
| 7 | Privacy | [`/docs/PRIVACY.md`](PRIVACY.md) | Đã có và đúng vị trí | Đã thấy bảng dữ liệu/mục đích/thời hạn/người xem và phiên bản dành cho trẻ |
| 8 | Threat Model | [`/docs/THREATMODEL.md`](THREATMODEL.md) | Có sản phẩm nhưng chưa xác minh nội dung | Có 12 mối đe dọa STRIDE và checklist ASVS; một số mục checklist còn chưa hoàn tất |
| 9 | AI Usage | [`/docs/AI_USAGE.md`](AI_USAGE.md) | Có sản phẩm nhưng chưa xác minh nội dung | Có công cụ và cách kiểm chứng; tài liệu tự ghi còn cần bổ sung các lần dùng/xác nhận trước khi nộp |
| 10 | Video demo | `/demo/video.mp4` | Chưa có sản phẩm | Có [kịch bản demo](../demo/README.md), chưa có video 5–7 phút |
| 11 | README | [`/README.md`](../README.md) | Cần chỉnh sửa nội dung trong một nhiệm vụ khác | Có hướng dẫn chạy module và demo; chưa xác minh cài máy sạch trong 15 phút, chưa nêu rõ cách lấy tài khoản demo |

## 4. Kiểm kê kiểm thử

Các số dưới đây là khai báo tĩnh trong source, không tính số lần mở rộng của `pytest.parametrize` và không phải kết quả chạy mới:

- **Agent:** 43 file, 192 khai báo hàm test tại [agent/tests/](../agent/tests/); bản tập hợp ở [tests/agent/](../tests/agent/).
- **Server:** 75 khai báo hàm test trong 17 module; thêm `conftest.py`. Có 54 khai báo trong các file dùng FastAPI `TestClient`, thuộc nhóm integration-style. Bản tập hợp ở [tests/server/](../tests/server/).
- **Dashboard unit:** 19 khai báo Vitest trong 2 file tại [dashboard/src/utils/](../dashboard/src/utils/); chưa sao chép vì import tương đối sẽ sai.
- **E2E:** 25 khai báo trong 8 file tại [dashboard/e2e/](../dashboard/e2e/) — 24 Demo và 1 luồng Live API. Chưa sao chép do cấu hình Playwright gắn với vị trí gốc.
- Do đó có ít nhất 15 khai báo unit/component và hơn 5 khai báo integration-style theo phân tích tĩnh; chưa khẳng định các khai báo này đều đã chạy thành công trên source hiện tại.
- Bằng chứng cũ ghi Python 311 ca đã pass và Playwright 22 Demo + 1 Live. Source hiện tại có 19 khai báo Vitest và 25 khai báo Playwright; số liệu cũ không được chạy lại để xác nhận.
- [test-results/](../test-results/) chỉ có `.last-run.json`. Ảnh trong [docs/evidence/](evidence/) là ảnh giao diện, không phải ảnh kết quả kiểm thử tự động. [tests/screenshots/](../tests/screenshots/) vì vậy để trống.

## 5. Tính toàn vẹn và trạng thái Git

- Số file di chuyển: **0**; đổi tên: **0**; sao chép: **61**; thư mục tạo: **7**.
- File hiện có bị sửa nội dung: **0**; file bị mất: **0**; file bị ghi đè: **0**.
- SHA-256 và kích thước của 61 bản sao khớp bản gốc; các file nguồn vẫn nguyên trạng.
- Không di chuyển file hiện có nên không phát sinh đường dẫn/import bị gãy. `pytest.ini` vẫn giới hạn discovery mặc định ở `server/tests agent/tests`; các bản sao trong `tests/` không tự được thu thập bởi lệnh pytest mặc định.
- Trạng thái ban đầu không có diff hay untracked không bị ignore. Sau thao tác, 61 bản sao là untracked; staged diff và tracked diff vẫn trống. `git diff --check` không báo lỗi; không có file nào được stage hoặc commit.
- Sau khi người dùng yêu cầu xuất báo cáo này, file Markdown báo cáo cũng là một file untracked; nó không nằm trong 61 bản sao test.
- `python scripts/check_structure.py` phát hiện một liên kết hỏng có trước trong `docs/KHOI_DONG_NHOM.md` trỏ đến `TV2_TUAN_1_COT_LOI.md`. Không sửa vì không liên quan đến việc tổ chức repository.
- Các cache, `runtime/`, `test-results/` và prompt tại `docs/plans/` được giữ nguyên.
- Các thư mục trống không được Git theo dõi và sẽ không tự xuất hiện sau khi clone: `tests/dashboard/unit`, `tests/dashboard/e2e`, `tests/screenshots`, `server/seed`.

Không chạy test/build trong lượt này vì phạm vi yêu cầu chỉ cho phép kiểm tra không tác động môi trường. Các bản sao test cũng chưa được xác nhận chạy độc lập.

## 6. Công việc còn thiếu

1. Xuất `docs/BaoCaoKyThuatMang.pdf` và tạo video demo thật.
2. Bổ sung ảnh chụp kết quả chạy kiểm thử tự động.
3. Xác minh báo cáo chính thực sự đạt 20–30 trang.
4. Hoàn tất xác nhận/nội dung AI usage và các mục ASVS còn mở.
5. Làm rõ README về cài đặt máy sạch trong 15 phút và cách lấy tài khoản demo, không commit credential.
6. Xác định có cần bổ sung dữ liệu seed độc lập hay tiếp tục dùng quy trình tạo lab hiện có.

