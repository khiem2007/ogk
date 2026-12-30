# Hướng dẫn đọc Backend OpenGuard Kids

Tài liệu này mô tả backend theo mã hiện có trong repository: server FastAPI, database/migration, API và hợp đồng dữ liệu, các phần phục vụ DNS/HTTPS, cùng deployment và kiểm thử. Đây là bản đồ mã nguồn, không phải xác nhận toàn hệ thống đã nghiệm thu. Khi trạng thái kiểm thử khác nhau giữa các ngày, xem ngày và bằng chứng trong [PROGRESS.md](../management/PROGRESS.md) và [evidence](../evidence/README.md).

## 1. Backend gồm những gì?

| Phần | Vai trò | Điểm bắt đầu trong mã |
|---|---|---|
| HTTP API | Xác thực parent/agent, policy, telemetry, request/command, report/audit | [server/app/main.py](../../server/app/main.py) — tạo `app`, đăng ký router và `health()` |
| Logic và quyền truy cập | Session, CSRF, bearer token, ownership, validation và chuyển trạng thái | [server/app/auth/](../../server/app/auth), [server/app/api/](../../server/app/api) |
| Dữ liệu | SQLAlchemy models, SQLite connection policy và Alembic migrations | [server/app/models/entities.py](../../server/app/models/entities.py), [server/app/db/session.py](../../server/app/db/session.py), [server/migrations/versions/](../../server/migrations/versions) |
| Contract dùng chung | JSON Schema, fixtures, canonical signing và catalog domain | [contracts/](../../contracts) |
| DNS resolver | Đánh giá rule tên miền, SafeSearch mapping và proxy DNS loopback | [agent/dns/](../../agent/dns) |
| HTTPS phía agent | TLS có xác minh CA/hostname và SPKI pin trước khi gửi HTTP | [agent/net/https.py](../../agent/net/https.py); được dùng trong [agent/sync/worker.py](../../agent/sync/worker.py) |
| Chạy và vận hành | Image server + Dashboard, SQLite volume, Nginx TLS, backup/restore | [deploy/](../../deploy), [server/app/db/backup.py](../../server/app/db/backup.py) |

Dashboard và Windows Service/Agent không phải phần server backend, nhưng chúng là client và thành phần liền kề tiêu thụ API, hợp đồng và DNS. Server phục vụ Dashboard build sẵn từ thư mục tĩnh nếu có; mã mount nằm trong [server/app/dashboard.py](../../server/app/dashboard.py), hàm `mount_dashboard()`.

## 2. Công việc TV1 theo phân công và mã đã có

[PHAN_CONG.md](../management/PHAN_CONG.md) giao TV1 Backend/dữ liệu/API, resolver DNS, deploy và contracts. Đối chiếu các task A01–A12 với source hiện có cho thấy:

| Task | Phạm vi TV1 | Mã/tài liệu tương ứng |
|---|---|---|
| A01 | SRS, ERD, API và contracts | `docs/design/SRS.md`, `docs/design/ERD.md`, `docs/design/API.md`, `contracts/` |
| A02 | FastAPI/SQLAlchemy/Alembic, SQLite foundation | `server/app/db/`, `server/app/config.py`, initial migration và DB tests |
| A03–A04 | Auth/session/CSRF/ownership; enrollment và device token lifecycle | `server/app/auth/`, `server/app/api/auth.py`, `server/app/api/devices.py`, auth/device migrations |
| A05 | Versioned policy, optimistic concurrency, integrity | `server/app/services/policy.py`, `server/app/api/policies.py`, `contracts/policy_signing.py`, Agent verifier |
| A06 | Heartbeat, event ingestion, dedup và ACK | `server/app/api/sync.py`, `server/app/services/ingest.py` |
| A07–A08 | Request/grant, command queue/ACK/audit/WebSocket notification | `server/app/api/requests.py`, `server/app/api/commands.py` |
| A09 | Daily/weekly reports, audit, retention, delete-all | `server/app/api/reports.py`, `server/app/services/retention.py` |
| A10 | Domain catalog, DNS evaluator/proxy, SafeSearch | `agent/dns/`, `contracts/data/domain_catalog.json` |
| A11 | TLS deployment, Agent certificate pinning, SQLite backup/restore | `deploy/`, `agent/net/https.py`, `server/app/db/backup.py` |
| A12 | Integration/security review và evidence | `docs/evidence/A12-backend-review.md`, regression tests và cập nhật tài liệu |

Đây là đối chiếu giữa phân công/lịch sử thay đổi và mã trong repository, không khẳng định mọi tiêu chí lab của task đã pass. Tình trạng còn mở và bằng chứng cần kiểm tra riêng được nêu ở cuối tài liệu.

## 3. Khởi tạo ứng dụng và một request

1. [server/app/main.py](../../server/app/main.py) tạo FastAPI app, gọi `validate_runtime_config()` lúc startup, đăng ký các router auth, devices, children, policies, requests, sync, commands và reports dưới `/api/v1`. Auth cũng có alias `/auth`. `health()` trả trạng thái cùng kết quả kiểm tra SQLite pragma; `mount_dashboard()` được gọi sau các API để các route API không bị static mount che khuất.
2. Router lấy session database bằng dependency `get_db_session()` trong [server/app/db/session.py](../../server/app/db/session.py). Dependency commit sau khi route hoàn tất, rollback khi có exception và luôn đóng session; nhiều route commit sớm hơn khi cần phát cookie/ACK hoặc hoàn tất thao tác nguyên tử.
3. Với parent, dependencies trong [server/app/auth/dependencies.py](../../server/app/auth/dependencies.py) xác thực session cookie, role và CSRF. Với thiết bị, `get_current_device()` ở [server/app/auth/agent.py](../../server/app/auth/agent.py) xác thực bearer token và suy ra device từ credential đã lưu; không dùng `device_id` do agent tự khai làm authority.
4. Router thực hiện kiểm tra nghiệp vụ/ownership, lưu thay đổi và chỉ trả trạng thái phù hợp với kết quả đã commit. Event ACK là ví dụ quan trọng: route batch commit trước khi trả `acknowledged_event_ids`.

## 4. Cấu hình, database và schema

### Cấu hình runtime

[server/app/config.py](../../server/app/config.py):

- `get_database_url()` đọc `OGK_DATABASE_URL`, mặc định `sqlite:///./runtime/ogk.db`.
- `ensure_sqlite_parent()` tạo thư mục DB SQLite dạng file.
- `validate_runtime_config()` chấp nhận `development`, `test`, `production`/`prod`. Ở production, bắt buộc có database URL file-backed SQLite, `OGK_ENROLLMENT_PEPPER` tối thiểu 32 bytes, `OGK_POLICY_SIGNING_KEY_ID` hợp lệ và private key Ed25519 giải mã được.
- Không có production secret mặc định. Enrollment pepper và policy signing key phải được giữ ổn định, ngoài repository.

### Kết nối và migration

- `create_app_engine()` trong [server/app/db/session.py](../../server/app/db/session.py) cài listener cho mỗi kết nối SQLite: `foreign_keys=ON`, `busy_timeout=5000`, `journal_mode=WAL`. `verify_database_pragmas()` được health endpoint dùng để đọc cấu hình hiện thời.
- [server/app/db/base.py](../../server/app/db/base.py) định nghĩa declarative `Base`; [server/app/models/entities.py](../../server/app/models/entities.py) khai báo ORM models. Alembic là nguồn tạo schema, không dùng `create_all()` khi chạy ứng dụng.
- [server/migrations/env.py](../../server/migrations/env.py) nạp metadata và hỗ trợ migration online/offline. Revision đầu gọi `Base.metadata.create_all()` với metadata model đang có; các revision sau có migration riêng cho auth/credential/command/index và một số bước được guard để bỏ qua bảng/cột đã tồn tại. Vì vậy, revision history phản ánh các mốc schema nhưng không phải mọi thay đổi đều được áp dụng như một phép ALTER riêng trên DB mới. Revision mới phải được thêm bằng Alembic thay vì sửa schema production ngoài migration.
- Production chạy một Uvicorn worker vì dữ liệu SQLite là file cục bộ; WAL giúp reader/writer phối hợp nhưng không thay thế thiết kế multi-worker/database server.

### Các nhóm dữ liệu

Các bảng được khai báo trong [server/app/models/entities.py](../../server/app/models/entities.py); quan hệ và mục đích chi tiết hơn nằm trong [ERD.md](../design/ERD.md).

| Nhóm | Bảng | Dùng để |
|---|---|---|
| Danh tính và phiên | `users`, `auth_sessions`, `login_attempts` | Tài khoản/role, session server-side, hash CSRF, hạn phiên và khóa đăng nhập |
| Hồ sơ và ghép máy | `children`, `devices`, `enrollment_codes`, `enrollment_attempts` | Ownership parent → child → device; mã ghép có hạn/dùng một lần và giới hạn thử sai |
| Credential thiết bị | `device_auth_credentials`, `device_refresh_tokens` | Hạn access/refresh, rotation, tiêu thụ token và revoke |
| Policy và ứng dụng | `policies`, `app_catalog` | Snapshot policy bất biến theo version; tên/category app trong phạm vi gia đình |
| Usage và telemetry | `usage_intervals`, `device_events` | Khoảng sử dụng và event block/gap; unique `(device_id,event_id)` hỗ trợ dedup |
| Request và quyền tạm | `requests`, `grants` | Yêu cầu của trẻ, quyết định parent, scope và thời hạn grant |
| Lệnh và audit | `commands`, `audit_logs` | Queue/lifecycle lệnh, kết quả, dedup key và lịch sử thay đổi |
| Minh bạch | `transparency_records` | Ghi nhận phiên bản giải thích mà child xác nhận đã xem |

Các khóa unique/check/index quan trọng được đặt trong model/migration: policy version theo device, event theo device/event ID, command theo device/dedup key, grant gắn request duy nhất, trạng thái request/command hợp lệ và thời gian interval hợp lệ.

## 5. Xác thực và phân quyền

### Parent / child-view

- [server/app/auth/security.py](../../server/app/auth/security.py): `hash_password()`/`verify_password()` dùng Argon2id; session ID và CSRF token sinh ngẫu nhiên; DB chỉ lưu hash CSRF; enrollment code dùng HMAC-SHA256 với pepper; device token lưu dạng hash.
- [server/app/api/auth.py](../../server/app/api/auth.py): `login()` kiểm tra độ dài mật khẩu, tra login attempt theo email/IP, khóa sau 5 lần sai trong 15 phút, tạo session 12 giờ và phát cookie. Cookie session là HttpOnly, SameSite=Lax, Secure trong production. `logout()` yêu cầu CSRF rồi revoke session; `me()` trả hồ sơ hiện tại; `list_children()` giới hạn danh sách theo role.
- `get_current_user()` trong [server/app/auth/dependencies.py](../../server/app/auth/dependencies.py) từ chối session thiếu, hết hạn, revoked hoặc không còn user. `require_csrf()` ràng token gửi qua `X-CSRF-Token` với hash trong session. Các mutation của parent được bảo vệ bằng CSRF.
- Role `parent` quản lý dữ liệu thuộc mình; `child-view` chỉ đọc dữ liệu gắn với child của tài khoản; `admin` có một số truy vấn quản trị theo route. Ownership phải được kiểm tra phía server, không dựa vào việc ẩn nút trên Dashboard.
- [server/app/api/children.py](../../server/app/api/children.py): `create_child()` tạo hồ sơ; `update_child()` kiểm tra timezone IANA, ghi nhận acknowledgment minh bạch và khi timezone đổi thì phát hành phiên bản policy mới cho device liên quan. `child_summary()` tạo response hồ sơ.

### Enrollment và token Agent

[server/app/api/devices.py](../../server/app/api/devices.py):

- `create_enrollment_code()` chỉ cho parent tạo mã cho child thuộc quyền sở hữu; mã 8 ký tự, hạn 10 phút, một lần dùng, lưu HMAC verifier.
- `enroll_device()` xác minh mã, ownership, giới hạn thử sai và consume mã trong transaction SQLite `BEGIN IMMEDIATE`; sau đó cấp access token 15 phút và refresh token 30 ngày. Token plaintext chỉ trả trong response, DB lưu hash.
- Enrollment tạo policy trung tính version 1 có chữ ký nếu thiết bị chưa có policy; nếu signing key không sẵn sàng, giao dịch enrollment không được hoàn tất.
- `refresh_device_token()` rotate access/refresh; phát hiện refresh token đã dùng sẽ revoke credential. `get_current_device()` kiểm tra hash, expiry và revoke; `revoke_device()` thu hồi device/credential trong phạm vi parent.

## 6. Policy và contract dùng chung

- `GET /devices/{device_id}/policy` cho parent/child-view đọc trong scope; `PUT` chỉ parent, yêu cầu CSRF và `If-Match` hoặc `expected_version`. Route nằm trong [server/app/api/policies.py](../../server/app/api/policies.py).
- [server/app/services/policy.py](../../server/app/services/policy.py) thực hiện ownership query, lấy version hiện hành và `create_policy_snapshot()`: kiểm tra optimistic concurrency, validate schema, tạo version tăng dần, ký, ghi snapshot/audit trong transaction. Version cũ không bị ghi đè; version sai trả `409 VERSION_CONFLICT`.
- `GET /agent/policy` chỉ trả policy của bearer device; query version khớp trả `304`.
- [contracts/policy_signing.py](../../contracts/policy_signing.py) định nghĩa canonical JSON UTF-8 đã sort key/compact separator, schema validation Draft 2020-12, encode/decode key, ký và xác minh Ed25519. [agent/core/policy_integrity.py](../../agent/core/policy_integrity.py) là lớp gọi phía Agent: từ chối schema/chữ ký/key/device/version không tin cậy trước khi caller áp dụng policy.
- [contracts/schemas/](../../contracts/schemas) chứa schema v1 cho policy, event, command/ACK, request, grant, IPC và common definitions; [contracts/fixtures/](../../contracts/fixtures) chứa ví dụ hợp lệ/không hợp lệ. Schema xác định hình dạng dữ liệu; quyền, ownership, expiry và chuyển trạng thái vẫn được kiểm tra ở router/service.

## 7. Heartbeat, event ingestion và app catalog

[server/app/api/sync.py](../../server/app/api/sync.py):

- `POST /agent/heartbeat` lấy device từ bearer, cập nhật `last_seen_at` và `applied_policy_version`, trả `server_time` cùng `desired_policy_version`. `connection_state()` trong [server/app/services/ingest.py](../../server/app/services/ingest.py) dùng ngưỡng 180 giây để phân biệt online/lost; không kết luận máy đã tắt.
- `POST /agent/events/batch` nhận từ 1 đến 100 event. Pydantic chặn field ngoài contract; `_validate_payload()` giới hạn event type/payload. Với `usage.interval`, timestamp, số giây, telemetry quality, category, app ID và executable basename được kiểm tra; tên executable không được chứa path. Event block/gap chỉ nhận allowlist dữ liệu.
- Ingest diễn ra trong transaction; `UsageInterval` và `DeviceEvent` dedup theo device + event ID. Event lặp trong batch hoặc gửi lại sau lost ACK được ACK như replay mà không tạo dòng mới. ACK chỉ được trả sau `db.commit()`.
- `_resolve_usage_app()` trong sync router phân giải app trong catalog thuộc owner hoặc rule trong policy hiện hành. Khi cần, server tạo app identity theo owner và executable basename; không nhận đường dẫn đầy đủ/tên cửa sổ. Cleanup tên app không còn usage/rule nằm trong `prune_unused_apps()` ở [server/app/services/app_catalog.py](../../server/app/services/app_catalog.py).
- Agent gọi các endpoint này trong vòng đồng bộ ở [agent/sync/cycle.py](../../agent/sync/cycle.py) và worker nền [agent/sync/worker.py](../../agent/sync/worker.py). Worker tách xử lý command để upload event không chặn lệnh khẩn; retry và outbox bền vững thuộc phía Agent.

## 8. Request, grant, command và notification

### Request/grant

[server/app/api/requests.py](../../server/app/api/requests.py):

- `POST /agent/requests` gắn request với device bearer; hỗ trợ replay theo request ID ổn định. Loại hiện có gồm time extension, app exception và false-positive report, payload được chuẩn hóa theo loại.
- `GET /requests` trả các request trong ownership/role scope. `POST /requests/{request_id}/decision` chỉ chuyển `pending` một lần; approve time/app request có thể tạo grant cùng transaction và audit.
- `_quota_remaining()` tính quota còn lại từ policy, usage interval trong ngày local và grant cùng local date. App exception không được approve khi manual lock đang bật.
- `GET /agent/grants` chỉ trả grant chưa hết hạn của device đang xác thực.

### Command queue

[server/app/api/commands.py](../../server/app/api/commands.py):

- Parent tạo command cho device thuộc mình; allowlist gồm `LOCK_SESSION`, `CLEAR_MANUAL_LOCK`, `TEMPORARY_TIME_EXEMPTION`, `EXEMPT_UNTIL_LOCAL_DAY_END`, `DELETE_ALL_DATA`. Payload được kiểm tra theo từng loại, expiry phải ở tương lai và tối đa 24 giờ, dedup key ổn định theo device.
- Agent `GET /agent/commands` poll queue. Lệnh chuyển từ `queued` sang `delivered` khi được trả cho agent; lệnh quá hạn được đánh dấu expired.
- Agent `POST /agent/commands/{command_id}/ack` trả `executed|failed|expired`; ACK phải khớp command và device, kết quả đã chốt không bị ghi đè bởi replay khác. `delivered` chỉ xác nhận đã giao, không chứng minh OS effect.
- `WS /agent/commands/notify` xác thực bearer qua Authorization header, từ chối token ở query string và gửi thông báo `command.created`. `_PENDING_NOTIFICATIONS` trong process chỉ là tín hiệu tạm; DB queue và polling vẫn là nguồn bền vững, nên reconnect không thay thế polling.
- Audit ghi các transition tạo/giao/kết quả/hết hạn; API parent xem history command.

## 9. Report, audit, delete-all và retention

[server/app/api/reports.py](../../server/app/api/reports.py):

- `daily_report()` và `weekly_report()` xác thực parent/child-view/admin, tính ngày theo timezone IANA của child và truy vấn các interval giao với khoảng UTC tương ứng. Weekly bắt đầu thứ Hai.
- `_merge_seconds()` hợp nhất khoảng chồng lấn trước khi tính tổng, tránh cộng đôi; report có tổng sử dụng, top app/domain rule, breakdown category, block/request summary và cờ telemetry gap. Thiếu telemetry được đánh dấu, không được ngầm coi là usage đo chính xác bằng 0.
- `audit_report()` lọc theo ownership, phân trang cursor `(created_at, id)` và redact các field nhạy cảm trong before/after JSON.
- `delete_all_child_data()` yêu cầu parent + CSRF; tạo `DELETE_ALL_DATA` theo dedup key cho từng device, xóa dữ liệu usage/event/grant/request/policy/command và transparency trong phạm vi hiện thực, rồi ghi tombstone audit tối thiểu. Response báo `agent_cache_status=pending` khi còn lệnh xóa cache.
- **Giới hạn cần biết khi đọc implementation:** hàm delete-all hiện không xóa bản ghi `Child`/`Device`, credential/refresh token, enrollment code hoặc các dòng audit ngoài tombstone; không nên diễn giải `server_data_deleted` thành xóa toàn bộ danh tính/credential của thiết bị.
- `run_retention()` trong [server/app/services/retention.py](../../server/app/services/retention.py) xóa theo batch dữ liệu cũ hơn 90 ngày và gọi `prune_unused_apps()`. Trong mã hiện tại, đây là service function được test gọi; chưa thấy scheduler/route production gọi tự động, nên không nên giả định cleanup tự chạy định kỳ nếu chưa có orchestration ngoài repository.

## 10. DNS filtering, catalog và SafeSearch

DNS core nằm dưới `agent/dns/`, được dùng bởi Windows adapter/service nhưng không tự đổi DNS hệ thống.

- `normalize_domain()` và `domain_matches()` trong [agent/dns/domain.py](../../agent/dns/domain.py) chuẩn hóa IDNA/lowercase và chỉ match ranh giới label (`example.test` không khớp `badexample.test`).
- [contracts/data/domain_catalog.json](../../contracts/data/domain_catalog.json) là catalog dùng chung; `load_catalog()` trong [agent/dns/catalog.py](../../agent/dns/catalog.py) xác nhận schema version, domain chuẩn hóa, provenance, đủ sáu category và ít nhất 200 domain duy nhất. Entry `protected` luôn được allow.
- `DomainPolicy.from_mapping()` và `DomainRuleEvaluator.evaluate()` trong [agent/dns/rules.py](../../agent/dns/rules.py) dựng/evaluate policy theo thứ tự: protected allowlist, hard block, explicit allow, category rule phù hợp cụ thể nhất, catalog default rồi mode mặc định. Rule `restrict` phụ thuộc schedule và timezone.
- [agent/dns/proxy.py](../../agent/dns/proxy.py) xử lý DNS wire message; `DNSProxy.handle_wire()` chặn bằng NXDOMAIN, áp SafeSearch mapping cho `www.google.com` khi bật hoặc forward lên upstream. Upstream là numeric IP unicast không loopback; proxy chỉ bind loopback, hỗ trợ UDP/TCP, retry TCP khi UDP bị truncate, timeout và cache bounded theo TTL.
- Proxy không bật service, không áp cấu hình Windows adapter, không giải mã HTTPS, không ghi full query log và không đảm bảo chặn DoH/VPN/cache/connection đã mở. Backup/apply/rollback/restore DNS adapter thuộc `agent/windows/`.

## 11. HTTPS, deployment và phục hồi database

- `PinnedHTTPSClient` trong [agent/net/https.py](../../agent/net/https.py) chỉ nhận HTTPS origin, yêu cầu TLS 1.2+, xác minh CA/hostname mặc định rồi kiểm tra SPKI SHA-256 pin. Pin mismatch fail closed; không có HTTP fallback. `load_pinned_client_from_env()` đọc `OGK_AGENT_SERVER_URL`, `OGK_AGENT_SPKI_PINS` và CA bundle tùy chọn. Worker đồng bộ Agent hiện khởi tạo transport này.
- [deploy/docker-compose.yml](../../deploy/docker-compose.yml) chạy app một worker trên volume SQLite/backups và Nginx; chỉ public cổng 443. [deploy/nginx.conf](../../deploy/nginx.conf) chỉ bật TLS 1.2/1.3, chuyển tiếp WebSocket và ghi access log privacy-safe. [deploy/Dockerfile](../../deploy/Dockerfile) build Dashboard, cài server dependencies, chạy migration trước Uvicorn và chạy app bằng user không phải root.
- [server/app/db/backup.py](../../server/app/db/backup.py) dùng SQLite online backup API để lấy snapshot nhất quán khi WAL hoạt động. `verify_database()` kiểm integrity, foreign key và đúng một Alembic revision. Restore stage bản sao, xác minh lại, giữ pre-restore backup và từ chối thay database còn WAL/SHM sidecars.
- Deployment guide [deploy/README.md](../../deploy/README.md) yêu cầu đặt `.env`, private key và certificate ngoài Git; live Compose/Nginx/TLS cần được nghiệm thu riêng, không suy ra từ unit test/config check.

## 12. Kiểm thử và ranh giới đã biết

Lệnh kiểm thử server được mô tả trong [server/README.md](../../server/README.md); từ repository root có thể chạy:

```powershell
python -m pytest server/tests -q
python -m pytest agent/tests -q
python scripts/check_structure.py
```

Server tests bao phủ auth/CSRF/ownership, enrollment/replay, policy signing/version conflict, heartbeat/event dedup, request/grant, command/ACK, report/delete-all, migration, SQLite concurrency và backup/restore. DNS và pinning có test riêng phía Agent. Những test tự động này không thay cho chứng minh live Docker/Nginx/certificate, Windows VM, packet capture M1–M2, SafeSearch browser hoặc độ chính xác usage dài hạn.

Các tài liệu nền để đối chiếu yêu cầu và giới hạn: [API v1](../design/API.md), [ERD](../design/ERD.md), [ARCHITECTURE](../design/ARCHITECTURE.md), [POLICY_RULES](../design/POLICY_RULES.md), [PRIVACY](../PRIVACY.md), [THREATMODEL](../THREATMODEL.md), [PHAN_CONG](../management/PHAN_CONG.md). Kế hoạch ghi nhận việc cần làm, không tự nó chứng minh tính năng đã triển khai; implementation và test hiện tại là nguồn xác định hành vi.
