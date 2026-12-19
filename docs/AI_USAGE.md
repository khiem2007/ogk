# Khai báo sử dụng công cụ AI

Đây là bản khai chung của cả nhóm, cần bổ sung các lần sử dụng trước khi nộp. Giữ đúng người thực hiện và phạm vi kiểm chứng của từng dòng. 

| Ngày | Công cụ | Phần việc có AI hỗ trợ | Người kiểm chứng | Cách kiểm chứng/kết quả |
|---|---|---|---|---|
| 2026-12-13 | OpenAI Codex | Rà soát Markdown toàn dự án; cân bằng mô tả Backend/DNS, Agent và Dashboard/Tray; thêm hướng dẫn khởi động nhóm; cập nhật mô tả và dẫn nguồn README tham khảo | Chưa có xác nhận review thủ công của nhóm | Đối chiếu mã/tài liệu/evidence, kiểm tra liên kết và diff; không chạy lại test sản phẩm hoặc lab trong lượt biên tập |
| 2026-11-02 | OpenAI Codex | Logic nhận diện tài khoản, phiên bằng SID/session, kiểm tra quyền truy cập  | TV2 | pytest 15 pass; compile/import/structure pass; Windows host chỉ smoke-test read-only; VM acceptance còn mở |
| 2026-11-05 | OpenAI Codex | Đọc PDF đề bài, lập bảng truy vấn yêu cầu, tạo kế hoạch phân công nhiệm vụ & deadline cụ thể | TV2 | Đối chiếu text + render đủ 12 trang; review diff và liên kết Markdown |
| 2026-11-26 | Google Antigravity | TV3 C01–C10: UI/UX plan, React dashboard (8 trang), demo adapter, domainCatalog 200+ entries, PySide6 tray module, Playwright E2E 17 test cases, unit tests (14 tray + 9 JS = 23 tests) | TV3 | npm test: 9 pass; pytest tray: 14 pass; tsc --noEmit: clean; vite build: 282kB; check_structure.py: pass |
| 2026-12-03 | Google Antigravity | TV3 hoàn thiện toàn bộ hạng mục còn lại: đồng bộ `HttpOgkClient` & `App.tsx` với FastAPI thật A03–A09 (CSRF, `/auth/children`, `policy.schema.json` Ed25519, `week_start` Thứ 2, `/audit` phân trang, `/delete-all`, `child-view`), nâng cấp `agent/tray/` (Windows Named Pipe, SQLite offline queue, `degraded` ADR-0001, NT4 reason+owner, `QThread` IPC, fail-stop), viết lại Playwright E2E (22 Demo + `08-live-api.spec.ts` chạy FastAPI thật), tạo `docs/BaoCao.docx`, `demo/README.md` và cập nhật evidence/docs | TV3 | `pytest server/tests agent/tests`: **168 passed** (18 tray); `npm test`: **14 passed**; `tsc --noEmit` & `vite build`: PASS; Playwright Demo E2E: **22 passed, 0 failed, 0 skipped**; Playwright Live FastAPI E2E: **1 passed (8 chặng)**; `check_structure.py` & `compileall`: PASS. Giới hạn chưa chạy: Windows VM B05–B10, Docker/Nginx live, M1–M6 lab captures, quay `demo/video.mp4`. |

## Thành viên 2 — Windows Agent và đồng bộ mạng

**Giai đoạn 22/11–17/12/2026 · Công cụ sử dụng: OpenAI Codex**

Tôi làm việc đều đặn hai ngày mỗi tuần. Tôi dựa vào các mục B01–B10 trong [bảng phân công](PHAN_CONG.md) để xác định kiến thức cần tìm hiểu, tự viết logic chính rồi nhờ Codex hoàn thiện các phần còn lại, bổ sung kiểm thử và rà soát kết quả. Tôi cũng tham gia triển khai DNS proxy ở mục A10 để tích hợp với cấu hình mạng Windows ở B09.



| Khoảng thời gian | Phần tôi tìm hiểu và tự viết logic chính | Phần nhờ Coding agent (Codex) hỗ trợ | Cách đối chiếu và giới hạn |
|---|---|---|---|
| 22–28/11 · B01–B04 | Chạy thử nghiệm SID, phiên windows trên máy ảo, lấy kết quả thử nghiệm nhằm xác định khi nào được tính thời gian sử dụng. Viết logic xét lịch tuần, hạn mức và điều kiện dừng đếm khi khóa máy hoặc không thao tác trong `agent/core/`. | Giải thích cách dùng đồng hồ đơn điệu để đo khoảng thời gian, rà thứ tự áp dụng luật trong `engine.py` và bổ sung ca thử bằng đồng hồ giả cho `counter.py`. | So sánh thời gian dự kiến với số giây bộ đếm ghi nhận khi chuyển từ hoạt động sang khóa hoặc nghỉ.|
| 29/11–05/12 · A10, B03–B04, B06 | Viết phần xét luật tên miền, xử lý tên miền con và danh sách luôn được phép. Tôi tiếp tục hoàn thiện bộ đếm và logic giữ sự kiện trên máy cho đến khi máy chủ xác nhận. | Hỗ trợ hoàn thiện xử lý UDP/TCP và SafeSearch trong `agent/dns/`, bổ sung tình huống mô phỏng trong `agent/core/simulator.py` và kiểm tra trường hợp mất xác nhận khi gửi lại sự kiện trong `agent/sync/`. | Đối chiếu kết quả tra miền với luật đã đặt, kiểm tra trường hợp tên miền gần giống và thử gửi lại sự kiện. Việc xác nhận SafeSearch trên trình duyệt được thực hiện ở đợt thử Windows sau đó. |
| 06–12/12 · B05–B10 | Tôi tích hợp Service, helper và Tray theo phiên trẻ, xử lý lệnh từ máy chủ, kiểm tra ứng dụng theo tên và SHA-256, đồng thời thực hiện sao lưu và khôi phục DNS trên Windows. | Hỗ trợ hoàn thiện mã giao tiếp qua Named Pipe, kết nối lại khi gián đoạn, script đóng gói và kiểm thử. Tôi nhờ Codex phân tích nhật ký khi helper đổi tiến trình và Service thiếu dữ liệu trạng thái. | [Kết quả Windows](evidence/TV2-handoff-2026-12-07.md) ghi nhận các ca cài đặt, ghép máy, chặn ứng dụng đổi tên và thử DNS. [Phân tích ngày 08/12](evidence/TV2-clock-and-profile-findings-2026-12-08.md) ghi nhận lỗi khi ngắt mạng. Chưa đủ dữ liệu để kết luận sai số bộ đếm trong một giờ hoặc nghiệm thu M5. |
| 13–17/12 · Rà soát B06–B10 và báo cáo | Tôi đối chiếu phần Agent với kết quả thử trên Windows 11, tập trung vào việc lọc DNS khi chuyển tài khoản, cách nhận diện ứng dụng chưa khai báo và kết nối WebSocket lúc không có lệnh. | Nhờ Codex rà mã, bổ sung xử lý và kiểm thử hồi quy ở `agent/windows/`, `agent/net/notify.py` và phần tích hợp với Backend, Dashboard. Codex cũng hỗ trợ lập dàn ý báo cáo và tổng hợp bản khai này. | Đối chiếu [bản sửa ngày 15/12](evidence/E2E-fixes-2026-12-15.md) với [kết quả rà soát ngày 17/12](evidence/E2E-review-2026-12-17.md). Bộ kiểm thử Python toàn dự án đạt 311 ca. Lượt rà soát cuối chưa thử lại chuyển phiên với DNS thật hoặc theo dõi WebSocket dài hạn. |

## Quy tắc khai báo

- Nêu rõ file/chức năng nào được gợi ý hoặc sinh bởi AI; không ghi chung chung “hỗ trợ code”.
- Người phụ trách phải đọc, chạy test và chịu trách nhiệm cho nội dung cuối.
- Ghi cả giới hạn/chưa kiểm chứng; không dùng kết quả AI làm bằng chứng Windows/network thực tế.
- Không gửi secret, token, dữ liệu trẻ em hoặc dữ liệu cá nhân thật vào công cụ AI.
