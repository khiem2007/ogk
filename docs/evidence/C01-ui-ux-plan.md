# Evidence C01 — UI/UX Test Plan

- **Task:** C01 — UI/UX Analysis & Test Plan
- **Status:** ✅ DONE (reviewed 2026-12-03)
- **File:** [`docs/guides/UI_UX_TEST_PLAN.md`](../guides/UI_UX_TEST_PLAN.md)

## Nội dung đã nghiệm thu

- Phân tích đủ 9 ảnh tham chiếu từ [`docs/reference/`](../reference/README.md) và đối chiếu ưu tiên với PDF chính thức ngày 05/11/2026.
- Hiện thực hóa đầy đủ 6 nguyên tắc bắt buộc **NT1–NT6**:
  - **NT1:** Tray luôn hiện công khai (fail-stop nếu không hiện được icon), trang *"Phần mềm này làm gì?"* ngôn ngữ cấp 1.
  - **NT2:** Tối thiểu dữ liệu (cấm URL đầy đủ, `window_title`, screenshot, keylog, `device_token`).
  - **NT3:** Trẻ có quyền gửi yêu cầu (*Xin thêm giờ*, *Xin mở ứng dụng*, *Báo chặn nhầm*) kèm hàng đợi offline *"Chưa gửi"*.
  - **NT4:** Mọi thông báo khóa/chặn nêu rõ lý do (`ReasonCode`) và người đặt luật.
  - **NT5:** Minh bạch hai chiều (`child-view` xem cùng báo cáo và audit log, chỉ đọc).
  - **NT6:** Khóa cố định Protected Allowlist (cổng trường học, Tổng đài 111, cứu hộ).
- User flows đầy đủ cho Phụ huynh (`dashboard/`) và Trẻ (`agent/tray/`, `child-view`).
- Ma trận truy vết T01–T23 và các ca biên: lịch qua nửa đêm, xung đột phiên bản `409 VERSION_CONFLICT`, hàng đợi offline, grace 60 giây, phân biệt `delivered ≠ executed`.
