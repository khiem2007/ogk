# contracts

Phụ trách: **TV1 điều phối, TV2/TV3 review**.

Schema policy/event/command/request/grant/IPC và fixture dùng chung cho Backend, Agent và Dashboard/Tray. Khi thay dữ liệu trao đổi, cập nhật schema và thống nhất với các thành phần sử dụng trước khi tích hợp.

## Contract v1

Schema Draft 2020-12, schema version `1`; fixtures dùng ID/domain giả, không chứa thông tin gia đình thật.

- [API v1](../docs/design/API.md) — routes, auth, ownership, errors, state lifecycle và event flow.
- [SRS](../docs/design/SRS.md) — FR/AC và traceability 9 ảnh.
- [ERD](../docs/design/ERD.md) — logical data model và transaction invariants.
- Schemas: `common.schema.json`, `policy.schema.json`, `event.schema.json`, `command.schema.json`, `command_ack.schema.json`, `request.schema.json`, `grant.schema.json`, `ipc_message.schema.json`.
- Fixtures hợp lệ: policy, usage event, command, command ACK, request, grant và IPC telemetry trong `fixtures/`.
- `data/domain_catalog.json` là catalog domain dùng chung giữa dashboard và agent DNS; có sáu category, provenance cho mỗi domain và protected entries theo NT6. Agent luôn lấy protected entries từ catalog cục bộ đã đóng gói, không tin danh sách bảo vệ do policy tự gửi lên.

Schema đã được dùng trong mã kiểm tra policy và các luồng API/Agent. Việc kiểm tra cấu trúc không thay cho kiểm tra quyền sở hữu, phiên Windows, thời hạn và chuyển trạng thái. Xác nhận review contract của TV2/TV3 vẫn chưa được ghi nhận đầy đủ; xem [SRS](../docs/design/SRS.md) và [tiến độ](../docs/management/PROGRESS.md).
