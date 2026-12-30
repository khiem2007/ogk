# API v1 — OpenGuard Kids

API kết nối Backend với Dashboard và Windows Agent: xác thực, hồ sơ trẻ, ghép thiết bị, policy, telemetry, yêu cầu/lệnh và báo cáo. Contract nằm trong [contracts/schemas](../../contracts/schemas/README.md) và [fixtures](../../contracts/fixtures/README.md). Cập nhật 15/12/2026; xem [kết quả hồi quy](../evidence/E2E-fixes-2026-12-15.md) để phân biệt kiểm thử tự động với nghiệm thu Windows thực tế.

## 1. Quy ước chung

- Prefix: `/api/v1`; JSON UTF-8; timestamps RFC 3339 UTC (`Z`); IDs UUID.
- Parent: server-managed session cookie, HttpOnly/SameSite, Secure khi HTTPS; mutation cần CSRF. Session sống 12 giờ, logout revoke server-side. Parent ID luôn từ session, không nhận qua body.
- Auth: Argon2id, mật khẩu tối thiểu 10 ký tự, 5 lần sai khóa 15 phút theo `(email, IP)`; không trả phân biệt tài khoản/mật khẩu qua response ngoài thông báo auth chung.
- Agent: opaque bearer access token 15 phút và opaque refresh token 30 ngày; token verifier/hash lưu server. Refresh token rotate mỗi lần dùng; dùng lại token cũ revoke credential. Device identity suy ra từ bearer credential, không cho body chọn `device_id`.
- Enrollment code: 8 ký tự từ alphabet không có `I`, `O`, `0`, `1`; hạn 10 phút, một lần dùng, gắn với child cụ thể. Hash dùng HMAC-SHA256 với `OGK_ENROLLMENT_PEPPER` (tối thiểu 32 bytes); secret chỉ trả một lần. Sai 5 lần trong 15 phút từ một IP sẽ bị khóa 15 phút.
- Tất cả parent query/mutation kiểm tra ownership qua device → child → owner. Agent chỉ được thao tác trên device gắn với token.
- Policy update dùng `If-Match: "<version>"` hoặc `expected_version`; snapshot tăng version atomically. Stale version trả `409 VERSION_CONFLICT`.
- Snapshot policy có chữ ký Ed25519 trên canonical JSON (UTF-8, key sort, compact separators) của envelope `{algorithm,key_id,snapshot}`; trường chữ ký không nằm trong bytes được ký. Server giữ private key; agent chỉ giữ các public key tin cậy.
- Agent kiểm tra signature, `device_id` cục bộ và không nhận version thấp hơn version đã áp dụng; schema/chữ ký/device/version không hợp lệ thì không được thay cache policy.
- Schedule `day_of_week` dùng `0=Monday` đến `6=Sunday` (quy ước Python); giờ local theo IANA timezone trong device policy, interval `[start,end)`.
- Event batch dedup theo `(device_id,event_id)`; server commit rồi mới trả `acknowledged_event_ids`. Retry dùng lại IDs.
- Command `delivered` chỉ nghĩa agent đã nhận; `executed` chỉ sau kết quả thực tế theo loại command. Không bảo đảm exactly-once với OS effect.

## 2. Parent endpoints

| Method/path | Auth | Ý nghĩa / response |
|---|---|---|
| `POST /auth/login` | Public + rate limit | Xác thực; set session cookie. Body `{email,password}`. |
| `POST /auth/logout` | Parent + CSRF | Revoke session; `204`. |
| `GET /auth/me` | Parent | User/session summary, không trả secret. |
| `GET /auth/children` | Parent, child-view | Danh sách thuộc owner; child-view chỉ nhận hồ sơ của mình. |
| `POST /children` | Parent + CSRF | Tạo child `{display_name, age_band, timezone?}`; nhóm tuổi `6-8`, `9-11`, `12-14`; mặc định `Asia/Ho_Chi_Minh`. |
| `PATCH /children/{child_id}` | Parent + CSRF | Sửa tên, nhóm tuổi, múi giờ hoặc xác nhận minh bạch. Múi giờ mới tạo phiên bản policy mới cho các device đã có policy, trong cùng transaction. |
| `POST /enrollment-codes` | Parent + CSRF | Body `{child_id}`; tạo code 8 ký tự, hạn 10 phút, gắn child thuộc parent; trả code đúng một lần. |
| `GET /devices` | Parent, child-view | Device thuộc owner/child; có `windows_sid`, `server_policy_version`, `applied_policy_version`, `manual_lock` từ policy hiện hành. |
| `POST /devices/{device_id}/revoke` | Parent + CSRF | Revoke device và credential; audit; `204`. |
| `GET /devices/{device_id}/policy` | Parent, child-view | Snapshot hiện hành của device thuộc owner/child; child-view không được PUT. |
| `PUT /devices/{device_id}/policy` | Parent + CSRF + `If-Match` hoặc `expected_version` | Body `{policy, expected_version?}`; validate schema, create immutable signed next version, audit; trả ETag và snapshot mới. `If-Match` phải là version quoted; lần đầu dùng version `0`. |
| `GET /requests?status=pending` | Parent | Requests thuộc owner, phân trang. |
| `POST /requests/{request_id}/decision` | Parent + CSRF | `{decision: approved|rejected, grant?}`; một transition atomic, trả request và grant nếu tạo. |
| `POST /devices/{device_id}/commands` | Parent + CSRF | Tạo allowlisted command có expiry và dedup key; trả `queued`, chưa phải executed. |
| `GET /devices/{device_id}/commands` | Parent | Lịch sử command, lifecycle và `result_code` (`null` trước ACK) của đúng device. `SESSION_DISCONNECTED` khác `SESSION_LOCKED`; trường này chỉ ở phản hồi Parent, không thêm vào envelope poll của agent. |
| `GET /reports/daily` | Parent, child-view | Filter `device_id`, `date`; bỏ ngày thì dùng hôm nay theo `child.timezone`. Có `category_breakdown` và category của từng app. |
| `GET /reports/weekly` | Parent, child-view | Filter `device_id`, `week_start`; mặc định thứ Hai của tuần hiện tại theo `child.timezone`, có bảy `weekly_bars`. |
| `GET /audit` | Parent, child-view | Filter/paginate audit thuộc owner/child; secrets và payload nhạy cảm đã redacted. |
| `POST /children/{child_id}/delete-all` | Parent + CSRF | Idempotent delete dữ liệu server của child, enqueue `DELETE_ALL_DATA` cho từng device và ghi tombstone audit redacted. |

## 3. Agent endpoints

| Method/path | Auth | Ý nghĩa / response |
|---|---|---|
| `POST /agent/enroll` | Enrollment code + TLS | Body `{code,name,windows_sid?}`; consume atomically, gắn device với child đã bind; trả access/refresh token một lần. Không nhận owner/device identity làm authority từ client. |
| `POST /agent/refresh` | Refresh token + TLS | Body `{refresh_token}`; rotate refresh token và access token. Replay refresh token cũ revoke credential. |
| `GET /agent/me` | Device bearer | Kiểm tra bearer token chưa hết hạn/revoke; trả device identity suy ra từ token. |
| `GET /agent/policy?version={n}` | Device bearer | Trả current immutable signed policy nếu version khác, hoặc `304`; device được suy ra từ token. Agent phải validate schema/chữ ký trước khi atomic apply; lỗi giữ policy tốt trước. |
| `POST /agent/heartbeat` | Device bearer | Body `{applied_policy_version,agent_version,health}` (health tối đa 8 trường); server suy ra identity từ bearer, cập nhật `last_seen_at/applied_policy_version` và trả `server_time,desired_policy_version,connection_state`. Ngoài 180 giây không nhận heartbeat, trạng thái là mất liên lạc nhưng không suy ra thiết bị đã tắt. |
| `POST /agent/events/batch` | Device bearer | Nhận `{events}` tối đa 100 envelope; validate allowlist payload, dedup atomically theo `(device_id,event_id)`, commit rồi mới trả `acknowledged_event_ids,accepted_count,replayed_count,server_time`. Replay/lost ACK không nhân usage hoặc event. |
| `POST /agent/requests` | Device bearer | Tạo/nhận lại request theo stable request ID; server gắn device. |
| `GET /agent/commands` | Device bearer | Poll queued commands cho đúng device; lệnh hết hạn trả/đánh dấu expired, không deliver để chạy muộn. |
| `POST /agent/commands/{command_id}/ack` | Device bearer | Result `{status: executed|failed|expired, observed_at, result_code}`; idempotent, replay cùng kết quả không nhân audit, command phải thuộc token device. |
| `WS /agent/commands/notify` | `Authorization: Bearer <access_token>` | Không đặt token trong URL/query string. Notification chỉ phát `command.created` với `command_id`; polling và queue vẫn là authority, reconnect không mất intent. |

Heartbeat 60s và command polling ~5s là target ban đầu; jitter/backoff và server load phải được đo. Agent luôn kết nối outbound; server không mở kết nối vào máy trẻ.

Enrollment mới tạo policy v1 có chữ ký trong cùng transaction; nếu khóa ký thiếu/hỏng, trả 503 và không tiêu thụ mã. Policy ban đầu chưa hạn chế lịch, app hay nhóm miền, quota tổng 86400 giây/ngày, chưa bật SafeSearch. Parent chỉnh tiếp trên Dashboard. Khi re-enroll device đã có policy, policy đó được giữ nguyên.

Payload `usage.interval` có thể gửi `executable_name` (basename `.exe`, `.com`, `.scr`; không đường dẫn hay tiêu đề cửa sổ). Server gán danh tính app trong phạm vi gia đình; app chưa có rule nhận category `other`. Với `app_id` chưa có trong catalog, server chỉ nhận nếu ID nằm trong policy hiện hành của device, rồi lấy tên/category từ policy. Dữ liệu cũ thiếu thông tin app vẫn là `Unattributed`; không suy đoán hoặc sửa ngược lịch sử.

`category_rules[].domains` cần ít nhất một domain. Dashboard điền domain từ catalog khi chọn quy tắc nhóm; server từ chối mảng rỗng trước khi ký policy. Nhóm chưa có trong snapshot được hiển thị là chưa lưu luật, không tự chuyển thành rule đã có hiệu lực.

Enrollment code chỉ được tạo với `OGK_ENROLLMENT_PEPPER` đã cấu hình; production cần giữ giá trị này ổn định và bí mật để xác minh code đang còn hiệu lực. Thay pepper làm các enrollment code chưa dùng mất hiệu lực. Access token chỉ hợp lệ trong 15 phút; agent cần refresh trước khi hết hạn. Mọi endpoint agent phải dùng dependency xác thực device, không tự đọc `device_id` từ request body.

## 4. Policy-to-event flow

```mermaid
sequenceDiagram
    participant UI as Parent Dashboard
    participant API as OGK Server
    participant Agent as OGK Agent
    participant Helper as Child Helper
    participant DB as Local Outbox
    UI->>API: PUT /devices/{id}/policy + If-Match
    API->>API: owner check + validate + transaction
    API-->>UI: snapshot version N
    Agent->>API: GET /agent/policy?version=N-1
    API-->>Agent: policy snapshot N
    Agent->>Agent: validate then atomic apply
    Helper->>Agent: bounded telemetry via IPC
    Agent->>DB: persist event with stable event_id
    DB->>API: POST /agent/events/batch
    API->>API: bind device from token, dedup, commit
    API-->>DB: acknowledged_event_ids
    DB->>DB: delete acknowledged rows
    UI->>API: GET /reports/daily
    API-->>UI: deduplicated aggregates + telemetry status
```

## 5. Contracts và state models

- Schema files dùng JSON Schema Draft 2020-12, `schema_version: 1`; unknown properties bị reject trừ khi schema nói rõ.
- Policy: `policy.schema.json`; command: `command.schema.json`; request: `request.schema.json`; grant: `grant.schema.json`; event: `event.schema.json`; IPC: `ipc_message.schema.json`; ACK: `command_ack.schema.json`.
- Policy domain rules support `allow`, `block` and `restrict`; `domains.restricted_schedule` and `domains.safesearch_enabled` are optional for backwards compatibility. The protected allowlist is bundled with the agent catalog and cannot be changed by a parent policy.
- Signing key server: `OGK_POLICY_SIGNING_KEY_ID` và `OGK_POLICY_SIGNING_PRIVATE_KEY` (base64 của Ed25519 seed 32 byte). Agent tin cậy nhiều key trong `OGK_POLICY_VERIFY_PUBLIC_KEYS` (JSON map `key_id` → base64 raw public key 32 byte) để hỗ trợ xoay key; không dùng private key ở agent.
- Request: `pending → approved | rejected | expired`, chỉ một lần bằng conditional transaction.
- Command: `queued → delivered → executed | failed`; `queued/delivered → expired` khi quá hạn. Không dùng `delivered` như bằng chứng tác động.
- Grant dùng ID cố định theo source request/command; retry không thay `valid_until` hoặc tăng amount lần nữa.
- Exemption thời gian bỏ schedule/quota trong scope; không bỏ manual lock hoặc app/domain block. App exception chỉ bypass app block được duyệt, không total quota.

## 6. Error envelope

Mọi lỗi JSON có dạng:

```json
{
  "error": {
    "code": "VERSION_CONFLICT",
    "message": "Policy version is stale.",
    "request_id": "5f2d5a78-7fb7-43dd-9dd7-c3f12fa87b81",
    "details": [{"field": "expected_version", "reason": "does_not_match"}]
  }
}
```

Status tối thiểu: `400` validation, `401` missing/invalid auth, `403` forbidden/revoked/CSRF, `404` unknown or not-owned resource (không lộ ownership), `409` version/state conflict/dedup key mismatch, `422` schema/semantic validation, `428` missing policy version precondition, `429` rate limit, `503` retryable dependency unavailable. Error message không chứa token/secret.

## 7. A01 review checklist

TV1 phụ trách API, ownership, transaction và tổng hợp thay đổi contract. TV2 đối chiếu lịch/quota, sự kiện, lệnh/ngoại lệ và IPC với core/Windows. TV3 đối chiếu dữ liệu biểu mẫu, lỗi và cách hiển thị version/ACK. API đã có mã triển khai; việc xác nhận review contract cần được ghi riêng trong [tiến độ](../management/PROGRESS.md), không suy ra từ việc test chạy qua.
