# Khai báo sử dụng công cụ AI

Đây là bản khai chung của cả nhóm, cần bổ sung các lần sử dụng trước khi nộp. Giữ đúng người thực hiện và phạm vi kiểm chứng của từng dòng. Các ghi nhận hiện có chưa đầy đủ cho phần Backend/DNS của TV1; thành viên phụ trách cần bổ sung theo công cụ thực tế đã dùng.

| Ngày | Công cụ | Phần việc có AI hỗ trợ | Người kiểm chứng | Cách kiểm chứng/kết quả |
|---|---|---|---|---|
| 2026-12-13 | OpenAI Codex | Rà soát Markdown toàn dự án; cân bằng mô tả Backend/DNS, Agent và Dashboard/Tray; thêm hướng dẫn khởi động nhóm; cập nhật mô tả và dẫn nguồn README tham khảo | Chưa có xác nhận review thủ công của nhóm | Đối chiếu mã/tài liệu/evidence, kiểm tra liên kết và diff; không chạy lại test sản phẩm hoặc lab trong lượt biên tập |
| 2026-11-02 | OpenAI Codex | B01 spike Windows, B02 clock/models/tests và tài liệu TV2 | TV2 | pytest 15 pass; compile/import/structure pass; Windows host chỉ smoke-test read-only; VM acceptance còn mở |
| 2026-11-05 | OpenAI Codex | Đọc PDF đề bài, lập traceability, đồng bộ brief/phân công và tài liệu privacy/threat | TV2 | Đối chiếu text + render đủ 12 trang; review diff và liên kết Markdown |
| 2026-11-26 | Google Antigravity | TV3 C01–C10: UI/UX plan, React dashboard (8 trang), demo adapter, domainCatalog 200+ entries, PySide6 tray module, Playwright E2E 17 test cases, unit tests (14 tray + 9 JS = 23 tests) | TV3 | npm test: 9 pass; pytest tray: 14 pass; tsc --noEmit: clean; vite build: 282kB; check_structure.py: pass |
| 2026-12-03 | Google Antigravity | TV3 hoàn thiện toàn bộ hạng mục còn lại: đồng bộ `HttpOgkClient` & `App.tsx` với FastAPI thật A03–A09 (CSRF, `/auth/children`, `policy.schema.json` Ed25519, `week_start` Thứ 2, `/audit` phân trang, `/delete-all`, `child-view`), nâng cấp `agent/tray/` (Windows Named Pipe, SQLite offline queue, `degraded` ADR-0001, NT4 reason+owner, `QThread` IPC, fail-stop), viết lại Playwright E2E (22 Demo + `08-live-api.spec.ts` chạy FastAPI thật), tạo `docs/BaoCao.docx`, `demo/README.md` và cập nhật evidence/docs | TV3 | `pytest server/tests agent/tests`: **168 passed** (18 tray); `npm test`: **14 passed**; `tsc --noEmit` & `vite build`: PASS; Playwright Demo E2E: **22 passed, 0 failed, 0 skipped**; Playwright Live FastAPI E2E: **1 passed (8 chặng)**; `check_structure.py` & `compileall`: PASS. Giới hạn chưa chạy: Windows VM B05–B10, Docker/Nginx live, M1–M6 lab captures, quay `demo/video.mp4`. |

Quy tắc khai báo:

- Nêu rõ file/chức năng nào được gợi ý hoặc sinh bởi AI; không ghi chung chung “hỗ trợ code”.
- Người phụ trách phải đọc, chạy test và chịu trách nhiệm cho nội dung cuối.
- Ghi cả giới hạn/chưa kiểm chứng; không dùng kết quả AI làm bằng chứng Windows/network thực tế.
- Không gửi secret, token, dữ liệu trẻ em hoặc dữ liệu cá nhân thật vào công cụ AI.
