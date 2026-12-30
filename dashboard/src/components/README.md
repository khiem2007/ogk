# dashboard/src/components

Các thành phần giao diện dùng lại, do TV3 phụ trách. `StatusBadges.tsx` hiển thị trạng thái kết nối, yêu cầu và lệnh từ dữ liệu Backend/Agent.

Nhãn cần thể hiện đúng ý nghĩa: `offline` là mất liên lạc, `degraded` là thiếu tín hiệu; `delivered` chưa có nghĩa lệnh đã thực thi. Layout và bộ chọn trẻ/thiết bị hiện nằm trong `App.tsx`.

Xem [kế hoạch UI/UX](../../../docs/guides/UI_UX_TEST_PLAN.md) và [API](../../../docs/design/API.md).
