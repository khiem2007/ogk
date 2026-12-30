# OGK — Kiến trúc tổng hợp và luồng hoạt động

Ngày đối chiếu: **14/12/2026**. Tài liệu tổng hợp từ tài liệu thiết kế, mã nguồn và bản ghi kiểm chứng có trong checkout hiện tại. Đây là mô tả kiến trúc, không phải kết quả chạy lại nghiệm thu hệ thống.

OGK giúp phụ huynh đặt quy tắc sử dụng máy tính Windows, để trẻ thấy thời gian còn lại, lý do hạn chế và có thể xin ngoại lệ. **Backend quản lý tập trung; Agent trên máy trẻ tính thời gian và thực thi; Dashboard và Tray là hai giao diện phục vụ người dùng.** DNS proxy là thành phần của Agent trên Windows.

## 1. Các nguồn và cách đối chiếu

| Nhóm nguồn | Tài liệu | Dùng để xác định |
|---|---|---|
| Tổng quan | [README](../../README.md), [kiến trúc hiện hành](ARCHITECTURE.md) | Các thành phần, ranh giới quyền và phạm vi chung |
| Yêu cầu | [SRS](SRS.md), [ma trận truy vết](../REQUIREMENTS_TRACEABILITY.md), [kế hoạch](../management/PROJECT_BRIEF.md) | Chức năng và tiêu chí mong đợi; không dùng kế hoạch làm bằng chứng đã hoàn thành |
| Nghiệp vụ và dữ liệu | [quy tắc policy](POLICY_RULES.md), [API](API.md), [ERD](ERD.md), [contracts](../../contracts/README.md) | Định dạng thông điệp, thứ tự luật, trạng thái và quan hệ dữ liệu |
| Backend và triển khai | [Backend](../../server/README.md), [deployment](../../deploy/README.md), [Compose](../../deploy/docker-compose.yml), [Nginx](../../deploy/nginx.conf) | Tiến trình server, lưu trữ, cổng mạng và TLS |
| Windows | [Agent](../../agent/README.md), [Windows](../../agent/windows/README.md), [sync](../../agent/sync/README.md), [DNS](../../agent/dns/README.md) | Đo usage, thực thi, IPC, offline và DNS |
| Giao diện | [Dashboard](../../dashboard/README.md), [Tray](../../agent/tray/README.md) | Chức năng phụ huynh/trẻ và đường đi của yêu cầu |
| Kiểm chứng | [tiến độ](../management/PROGRESS.md), [evidence](../evidence/README.md), [checklist](../../agent/windows/CHECKLIST.md) | Phân biệt đã có mã, đã thử một luồng và đã nghiệm thu |

Các sơ đồ dưới được vẽ lại từ những nguồn trên và các file thực thi được dẫn tại từng mục. Không lấy sơ đồ của dự án khác làm kiến trúc OGK.

## 2. Sơ đồ tổng thể

```mermaid
flowchart TB
    P["Phụ huynh"] --> WEB["Dashboard React / TypeScript<br/>Trình duyệt; trẻ có child-view"]
    subgraph SERVER["Máy chủ OGK"]
        API["FastAPI<br/>Auth · Policy · Requests · Commands · Reports"]
        DB[("SQLite server<br/>Tài khoản, thiết bị, policy, sự kiện, nhật ký")]
        API <--> DB
    end
    WEB <-->|"API: session cookie + CSRF"| API
    subgraph PC["Máy Windows của trẻ"]
        S["Windows Service / LocalSystem<br/>Điều phối Agent"]
        CORE["Core<br/>Đếm thời gian và xét quy tắc"]
        SYNC["Sync + HTTPS/WSS<br/>Đồng bộ nền"]
        LOCAL[("Các kho cục bộ<br/>Policy, usage, outbox, commands, grants")]
        H["Helper + Tray<br/>Chạy trong phiên trẻ"]
        OS["Windows<br/>Ứng dụng và phiên đăng nhập"]
        DNS["DNS proxy loopback<br/>127.0.0.1 / ::1, UDP/TCP 53"]
        B["Trình duyệt / Windows resolver"]
        S <--> CORE
        S <--> SYNC
        CORE <--> LOCAL
        SYNC <--> LOCAL
        H <-->|"Named Pipe: telemetry, trạng thái, yêu cầu"| S
        OS -->|"Foreground, idle, trạng thái phiên"| H
        S -->|"Kiểm tra và kết thúc app bị chặn"| OS
        H -->|"Thực hiện yêu cầu khóa phiên"| OS
        S -->|"Policy và vòng đời DNS"| DNS
        B -->|"Hỏi địa chỉ tên miền"| DNS
    end
    C["Trẻ"] <--> H
    SYNC <-->|"HTTPS: policy, usage, request, grant, lệnh, ACK"| API
    API -.->|"Thông báo qua WSS do Agent mở"| SYNC
    DNS <-->|"Tên miền được phép; khi cần hỏi upstream"| UP["DNS upstream bên ngoài"]
    B <-->|"HTTPS sau khi phân giải thành công"| SITE["Website đích"]
```

Mũi tên hai chiều biểu diễn trao đổi, không có nghĩa hai bên đều mở kết nối đến nhau. Agent chủ động kết nối ra server; Dashboard không gọi thẳng vào máy trẻ. Đường HTTPS vào website đi trực tiếp từ trình duyệt đến website, không đi qua Backend OGK hoặc qua một proxy giải mã nội dung.

Sơ đồ này biểu diễn thành phần logic. `Core`, `Sync` và DNS không phải ba máy chủ riêng. Trong runtime Windows, chúng được Service điều phối; helper tích hợp lớp Tray trong cùng tiến trình người dùng, thể hiện tại [helper.py](../../agent/windows/helper.py).

## 3. Mỗi phần làm gì?

| Thành phần / vị trí mã | Vai trò và chức năng | Đầu vào → đầu ra |
|---|---|---|
| `dashboard/src/` | Web React/TypeScript: đăng nhập, xem hồ sơ/thiết bị, mã ghép thiết bị, cấu hình lịch/quota/app/domain, duyệt yêu cầu, gửi lệnh, báo cáo/audit; có Demo và API thật | Thao tác người dùng → API; phản hồi API → trạng thái hiển thị |
| `server/app/api/`, `auth/` | FastAPI xác thực phụ huynh và thiết bị, kiểm tra quyền sở hữu, xử lý policy/request/grant/command/report | HTTP/JSON → kiểm tra quyền và nghiệp vụ → dữ liệu/phản hồi |
| `server/app/services/` | Tạo và ký policy, nhận sự kiện chống trùng, dọn dữ liệu theo retention. Một phần nghiệp vụ request/command/report nằm trực tiếp trong router | Dữ liệu hợp lệ → transaction và kết quả nghiệp vụ |
| `server/app/models/`, `db/`, `server/migrations/` | ORM SQLAlchemy, kết nối SQLite và migration Alembic; lưu bền vững dữ liệu tập trung | Giao dịch Backend → dữ liệu có ràng buộc khóa/quan hệ |
| `agent/windows/service.py`, `runtime.py` | Service do Windows quản lý; giữ trạng thái có quyền cao, chọn đúng phiên trẻ, khởi chạy/giám sát helper, điều phối core, sync, process và DNS | Cấu hình, telemetry, policy/lệnh → hoạt động Agent |
| `agent/windows/helper.py`, `wts.py`, `session_events.py` | Thu foreground/idle/lock/sleep trong đúng phiên Windows; tích hợp Tray và thực hiện yêu cầu khóa tại interactive desktop | Windows session → telemetry; lệnh Service → yêu cầu OS và trạng thái quan sát |
| `agent/windows/pipe.py`, `broker.py` | Kênh nội bộ Named Pipe; xác thực danh tính client, giới hạn loại/kích thước/thời điểm thông điệp và điều phối request/status | Thông điệp helper/Tray ↔ Service |
| `agent/core/` | Python thuần: mô hình policy, đồng hồ, bộ đếm, đánh giá lịch/quota/app/grant và điều khiển cảnh báo/grace | Policy + thời gian + usage → cho phép/từ chối, lý do, thời gian còn lại |
| `agent/windows/coordinator.py` | Ghép core với runtime: nhận policy/grant, lưu sự kiện, nhận yêu cầu trẻ, xử lý lệnh và chờ kết quả thực thi | Dữ liệu core/sync/helper → trạng thái và hành động |
| `agent/windows/process_rules.py`, `process_executor.py`, `session_control.py` | Chọn và thực thi tác động Windows: kiểm tra SID/session/PID/hash trước khi kết thúc app; xử lý điều khiển phiên | Quyết định/lệnh đã xác thực → tác động và kết quả quan sát |
| `agent/sync/` | Nhận policy, heartbeat, gửi usage/request, lấy grant, nhận và ACK lệnh; giữ hàng đợi bền vững để retry | SQLite cục bộ ↔ Backend |
| `agent/net/` | Kết nối HTTPS, kiểm tra CA/hostname/SPKI pin; WebSocket báo có lệnh mới | Transport mạng an toàn cho sync |
| `agent/dns/` | Chuẩn hóa và xét domain, danh mục, allow/block, SafeSearch, cache; chuyển tiếp DNS UDP/TCP | DNS query → địa chỉ hợp lệ hoặc câu trả lời chặn |
| `agent/windows/dns_adapter.py`, `dns_driver.py`, `dns_lifecycle.py` | Kiểm tra proxy, backup DNS card mạng, đổi về loopback, rollback/restore và phục hồi sau sự cố | Policy/cấu hình + adapter Windows → DNS được áp dụng hoặc khôi phục |
| `agent/tray/` | PySide6 ở khay hệ thống: thời gian còn lại, cảnh báo, lý do hạn chế, xin thêm giờ/mở app/báo chặn nhầm | Trạng thái Agent → UI; thao tác trẻ → request qua IPC |
| `contracts/` | JSON Schema, fixtures, bộ ký/xác minh policy và catalog domain dùng chung | Quy ước để Backend, Agent và UI hiểu cùng một thông điệp |
| `deploy/`, `scripts/`, `docs/`, các thư mục test | Triển khai, đóng gói, lab, kiểm thử, mô tả và lưu bằng chứng | Công cụ hỗ trợ phát triển/vận hành; không phải dịch vụ nghiệp vụ độc lập |

`Policy` là bộ quy tắc; `quota` là hạn mức; `grant` là ngoại lệ được phụ huynh cho phép với phạm vi và hạn dùng; `heartbeat` là bản tin báo Agent còn hoạt động; `ACK` là xác nhận đã tiếp nhận hoặc xử lý theo từng giao thức; `outbox` là hàng đợi gửi đi đã lưu trên đĩa. `SID` nhận diện tài khoản Windows, còn `session ID` nhận diện phiên đăng nhập.

## 4. Nội bộ Windows Agent

```mermaid
flowchart TB
    SCM["Windows Service Control Manager"] --> SERVICE["service.py → Runtime"]
    subgraph USER["Phiên trẻ: tài khoản standard user"]
        HELPER["Helper<br/>Đọc trạng thái phiên / foreground / idle"]
        TRAY["Tray PySide6<br/>Hiển thị và nhận yêu cầu"]
        HELPER ---|"Cùng tiến trình trong runtime tích hợp"| TRAY
    end
    SERVICE -->|"Khởi chạy và giám sát"| HELPER
    HELPER <-->|"Named Pipe có ACL"| BROKER["PipeServer + Broker"]
    BROKER <--> COORD["Coordinator / vòng điều phối"]
    SERVICE --> COORD
    COORD --> COUNTER["UsageCounter + Clock<br/>Tính khoảng sử dụng hợp lệ"]
    COUNTER --> ENGINE["Policy engine<br/>Đánh giá lịch, quota, app, grant"]
    ENGINE --> COORD
    COORD --> ACT["Process executor / yêu cầu khóa<br/>Thông báo và grace"]
    COORD <-->|"SyncBridge: lock, queue, wake event"| WORKER["SyncWorker + luồng command / notify"]
    WORKER <-->|"HTTPS / WSS"| BACKEND["Backend"]
    SERVICE --> LIFE["DNSLifecycle<br/>Proxy + adapter backup / restore"]
    COORD -->|"Policy đã xác minh"| LIFE
```

Service chạy ở Session 0 với LocalSystem nên cần helper trong phiên trẻ để lấy dữ liệu interactive desktop và gọi khóa phiên đúng chỗ. Core chỉ tính quyết định, không trực tiếp gọi Windows API. Vòng mạng chạy nền để một lần gửi dữ liệu chậm không chặn vòng thực thi; đường command/notify được tách để giảm việc lệnh khẩn phải chờ upload.

Counter chỉ đo khi telemetry mới, đúng phiên trẻ, active/unlocked/awake và chưa vượt ngưỡng idle. App usage gắn với ứng dụng foreground, không cộng tất cả tiến trình nền. Mất telemetry phải biểu diễn thành khoảng thiếu dữ liệu/degraded; không suy ra trẻ sử dụng bằng 0. Xem [counter.py](../../agent/core/counter.py), [engine.py](../../agent/core/engine.py), [runtime.py](../../agent/windows/runtime.py), [coordinator.py](../../agent/windows/coordinator.py), [worker.py](../../agent/sync/worker.py).

## 5. Luồng từ cài đặt đến báo cáo

```mermaid
sequenceDiagram
    actor P as Phụ huynh
    participant D as Dashboard
    participant B as Backend + DB
    participant A as Agent / Service
    participant H as Helper + Tray
    P->>D: Đăng nhập, chọn hồ sơ trẻ, tạo mã ghép
    D->>B: Tạo enrollment code
    B-->>D: Mã một lần, hạn 10 phút
    Note over D,A: Người cài nhập mã vào Agent trên máy trẻ
    A->>B: Enroll qua HTTPS
    B-->>A: Danh tính thiết bị + access/refresh token
    P->>D: Đặt lịch, quota, app và domain
    D->>B: Gửi policy và version kỳ vọng
    B->>B: Kiểm tra quyền, lưu snapshot mới, ký Ed25519
    A->>B: Lấy policy trong chu kỳ đồng bộ
    B-->>A: Snapshot có version và chữ ký
    A->>A: Xác minh, cache, áp dụng core và DNS nếu bật
    A->>B: Heartbeat báo applied policy version
    loop Trong phiên trẻ
        H->>A: Foreground, idle, trạng thái phiên
        A->>A: Đếm usage, xét policy, thực thi nếu cần
        A-->>H: Thời gian còn lại và lý do hạn chế
        A->>A: Lưu event vào outbox
    end
    A->>B: Gửi batch event với ID ổn định
    B->>B: Chống trùng và commit
    B-->>A: ACK các event đã tiếp nhận
    A->>A: Xóa khỏi outbox những ID được ACK
    D->>B: Lấy báo cáo / trạng thái / audit
    B-->>D: Dữ liệu để phụ huynh hoặc child-view xem
```

Hồ sơ trẻ và tài khoản cần có trước khi ghép; không suy ra mọi thao tác tạo hồ sơ đã có API CRUD chỉ từ giao diện. Các bước bootstrap cụ thể nằm trong [runbook triển khai](../../agent/windows/DEPLOYMENT.md). Các route hiện có được ghép tại [main.py](../../server/app/main.py) và triển khai trong [api](../../server/app/api).

Hai phiên bản policy có ý nghĩa khác nhau: **server version** là bản đã lưu; **applied version** là bản Agent báo đã áp dụng. Khi DNS được bật, runtime còn kiểm tra trạng thái DNS/cache trước khi báo version hoàn tất. Việc bấm Lưu trên Dashboard chưa chứng minh máy trẻ đã áp dụng.

## 6. Xin thêm giờ và lệnh điều khiển

```mermaid
sequenceDiagram
    actor C as Trẻ
    participant T as Tray
    participant A as Agent
    participant B as Backend
    participant D as Dashboard phụ huynh
    C->>T: Xin thêm 15 phút
    T->>A: request.submit qua IPC
    A->>A: Lưu request outbox
    A->>B: Gửi request khi kết nối được
    B-->>D: Yêu cầu chờ duyệt
    D->>B: Phụ huynh duyệt
    B->>B: Chuyển pending, tạo grant, ghi audit
    A->>B: Lấy grants trong đồng bộ
    B-->>A: Grant có ID, scope và thời hạn
    A->>A: Kiểm tra grant và cập nhật quyết định
    A-->>T: Hiển thị thời gian / trạng thái mới
```

Nếu chưa kết nối được Service, Tray có hàng đợi request riêng; khi Service nhận được, request được giữ tiếp trong outbox của Agent. Mất Internet không tự duyệt yêu cầu. Xin thêm thời gian tăng quota đúng thiết bị/ngày, không tự mở app bị chặn hoặc mở lịch ngoài giờ. Ngoại lệ app chỉ bỏ chặn đúng app trong hạn cho phép.

Lệnh khẩn đi theo đường **Dashboard → Backend lưu command → WSS báo có lệnh → Agent lấy command → lưu inbox → thực thi → lưu kết quả → ACK → Dashboard hiển thị**. Polling là đường dự phòng khi mất WSS. Trạng thái gồm `queued`, `delivered`, `executed`, `failed`, `expired`; nhận lệnh chưa có nghĩa tác động Windows đã thành công. Khóa workstation và ngắt kết nối session là hai kết quả khác nhau, cần báo đúng kết quả đã quan sát. Nguồn: [commands API](../../server/app/api/commands.py), [command inbox](../../agent/sync/commands.py), [command effects](../../agent/sync/effects.py), [ADR disconnect](../adr/ADR-0002-disconnect-is-not-lock.md).

## 7. Luồng lọc web bằng DNS

```mermaid
flowchart TD
    B["Trẻ mở một tên miền"] --> Q["Windows resolver hỏi DNS loopback"]
    Q --> N["Chuẩn hóa domain<br/>Đọc policy + catalog bảo vệ"]
    N --> R{"Quyết định domain"}
    R -->|"Block"| X["Trả NXDOMAIN<br/>Có thể phát thông báo chặn cho Tray"]
    R -->|"Allow"| SS{"Có SafeSearch mapping phù hợp?"}
    SS -->|"Có"| G["CNAME đến máy chủ SafeSearch"]
    SS -->|"Không"| CACHE{"Có đáp án cache còn hạn?"}
    CACHE -->|"Có"| ANSWER["Trả đáp án DNS"]
    CACHE -->|"Không"| UP["Hỏi DNS upstream<br/>UDP; dùng TCP khi đáp án bị cắt"]
    UP --> ANSWER
    G --> ANSWER
    ANSWER --> WEB["Trình duyệt kết nối website bằng HTTPS"]
```

DNS quyết định có phân giải **tên miền** hay không; không đo thời gian trên từng trang và không đọc nội dung HTTPS. Protected allowlist được xét trước; sau đó mới đến hard block và các luật cho phép/chặn/danh mục/lịch. SafeSearch hiện có mapping cho `www.google.com`; không mô tả thành bộ lọc nội dung cho mọi công cụ tìm kiếm. DoH, VPN, cache và kết nối đã mở là giới hạn được ghi nhận.

Phần resolver ở `agent/dns/` xử lý gói DNS. Phần adapter ở `agent/windows/` thay cấu hình Windows: kiểm tra điều kiện → backup → kiểm tra proxy → apply → xác minh; lỗi thì rollback, dừng/gỡ thì restore. Upstream không được trỏ lại loopback để tránh vòng lặp. Nguồn: [proxy.py](../../agent/dns/proxy.py), [rules.py](../../agent/dns/rules.py), [dns_lifecycle.py](../../agent/windows/dns_lifecycle.py), [dns_adapter.py](../../agent/windows/dns_adapter.py).

## 8. Dữ liệu và hoạt động offline

| Nơi lưu | Dữ liệu chính | Mục đích |
|---|---|---|
| SQLite server | Users → Children → Devices; policy versions, usage/events, requests/grants, commands, audit, credentials | Quản lý tập trung và báo cáo; không dùng làm bộ đếm trực tiếp của máy trẻ |
| `usage.sqlite` của Service | Usage và trạng thái bộ đếm | Tiếp tục theo dõi cục bộ, checkpoint |
| `policy.sqlite` | Policy đã ký | Khởi động/phục hồi và thực thi khi offline |
| `events.sqlite`, `requests.sqlite` của Service | Sự kiện và yêu cầu chưa được xác nhận | Gửi lại bằng ID cũ, chống mất dữ liệu do mất kết nối |
| `commands.sqlite`, `effects.sqlite` | Lệnh, kết quả, tác động, trạng thái và grants | Phục hồi sau restart, hạn chế thực thi trùng, retry ACK |
| `credentials.dpapi`, `dns-backups/*.json` | Credential được bảo vệ và cấu hình DNS ban đầu | Xác thực thiết bị và khôi phục mạng; không phải dữ liệu để Tray tùy ý sửa |
| Cache trong LocalAppData của trẻ | Request Tray chưa chuyển được cho Service | Không mất yêu cầu khi IPC tạm gián đoạn; không chứa token server |

Đây là tên kho thấy trong runtime, khác mức trừu tượng của các bảng trong ERD. Mũi tên “Local DB” trên sơ đồ là nhóm lưu trữ, không phải khẳng định chỉ có một file SQLite.

Khi offline, Agent tiếp tục dùng policy đã xác minh và ngoại lệ còn hiệu lực; usage/event/request được lưu cục bộ. Khi có mạng, gửi lại, server chống trùng và trả ACK sau commit. Policy sai chữ ký hoặc không hợp lệ không thay thế bản tốt trước đó. Thiết bị chưa enrollment/policy là trạng thái chưa quản lý, không tự đổi DNS hoặc chặn máy.

## 9. Triển khai thực tế và ranh giới bảo vệ

```mermaid
flowchart LR
    BR["Browser<br/>Dashboard API mode"] <-->|"Development: localhost:5173"| VITE["Vite dev server<br/>Proxy /api"]
    VITE <-->|"Backend target được cấu hình"| ENTRY["Backend HTTP dev<br/>hoặc HTTPS lab"]
    subgraph COMPOSE["Compose đã có cấu hình"]
        N["Nginx<br/>HTTPS/WSS :443"] <-->|"Mạng Docker nội bộ"| F["FastAPI / Uvicorn<br/>:8000; một worker"]
        F <--> VOL[("Volume SQLite /data/ogk.db")]
    end
    AG["Windows Agent"] <-->|"HTTPS/WSS khi dùng Compose"| N
```

Hai nhánh mô tả các cách chạy, không phải yêu cầu chạy đồng thời. Vite proxy có thể trỏ vào backend dev hoặc backend HTTPS đã cấu hình. **Compose hiện chưa build/phục vụ `dashboard/dist`**; Nginx chuyển mọi đường dẫn đến FastAPI. Muốn phân phối Dashboard production cần bổ sung phần phục vụ frontend và định tuyến API phù hợp. HTTPS lab trong runbook là một cách chạy riêng; không đánh đồng với việc Docker/Nginx đã được nghiệm thu.

Ba ranh giới cần giữ: trình duyệt–Backend dùng session/CSRF và quyền phụ huynh hoặc child-view; Agent–Backend dùng token thiết bị, TLS/pinning và policy Ed25519; helper–Service dùng Named Pipe có ACL và kiểm tra SID/session/dữ liệu. Private key ký policy ở server, Agent giữ khóa công khai xác minh. Tray không giữ token thiết bị hoặc ghi trực tiếp vào kho đặc quyền của Service.

Thiết kế yêu cầu hiển thị Tray công khai; không thu nội dung gõ, ảnh màn hình, tiêu đề cửa sổ, full URL hoặc tin nhắn riêng tư. Quyền admin vẫn là giới hạn của cách kiểm soát user-mode. Các yêu cầu này và trạng thái thực thi cần đối chiếu [privacy](../PRIVACY.md), [threat model](../THREATMODEL.md) và evidence.

## 10. Cấu trúc thư mục và trách nhiệm nhóm

```text
ogk/
├── dashboard/              Giao diện web, API client, Demo, E2E
├── server/
│   ├── app/api/            Endpoint nghiệp vụ
│   ├── app/auth/           Session, token, kiểm tra quyền
│   ├── app/services/       Policy, ingest, retention
│   ├── app/models/, db/    ORM và lưu trữ
│   ├── migrations/        Phiên bản schema dữ liệu
│   └── tests/             Kiểm thử Backend
├── agent/
│   ├── core/              Luật, bộ đếm, đồng hồ
│   ├── windows/           Service, helper, IPC, thực thi, DNS adapter
│   ├── sync/, net/        Đồng bộ bền vững và transport HTTPS/WSS
│   ├── dns/               DNS resolver/filter
│   ├── tray/              UI ở phiên trẻ
│   ├── spikes/            Thử nghiệm cơ chế Windows
│   └── tests/             Kiểm thử Agent/Tray/DNS
├── contracts/             Schemas, fixtures, ký policy, catalog
├── deploy/                Docker, Nginx, cấu hình triển khai
├── scripts/               Đóng gói, lab và công cụ hỗ trợ
├── docs/                  Đặc tả, kiến trúc, phân công và evidence
└── demo/                  Kịch bản trình diễn
```

| Phụ trách | Phạm vi | Điểm giao nhau |
|---|---|---|
| TV1 | Backend, DB, contracts, DNS resolver, server deployment | API và ACK với Agent; dữ liệu/validation với Dashboard |
| TV2 — vai trò của bạn | Core, Service/helper, sync, DNS adapter, đóng gói Windows | Biến policy thành hành động Windows; nối Backend với Tray và DNS |
| TV3 | Dashboard, Tray, E2E, hướng dẫn/demo | Hiển thị đúng trạng thái và kiểm tra luồng phụ huynh–trẻ |

Xem [phân công](../management/PHAN_CONG.md). DNS resolver do TV1 phụ trách nhưng chạy trên máy trẻ; Tray do TV3 phụ trách nhưng được helper Windows tích hợp. Phân công thành viên không đồng nghĩa ranh giới triển khai.

## 11. Đã có và còn phải kiểm chứng

Theo bản tổng hợp tiến độ đến 11/12 và cập nhật tài liệu 13/12/2026, Backend/Dashboard/Agent/Tray/DNS đã có mã tích hợp; một số luồng API, UI, cài/enroll, app hash, DNS/SafeSearch và gỡ/cài lại có bằng chứng. Các kết quả gắn với phiên bản/ngày thử.

Còn mở: kiểm chứng Docker/Nginx thực tế; nghiệm thu UI cùng bản Agent cuối; usage một giờ/M5, telemetry/clock khi mất mạng, khóa dự phòng, sleep/resume/reboot; review contract và các phần báo cáo mạng/demo. Không xem sự tồn tại của module, số unit test hoặc tài liệu triển khai là chứng minh mọi luồng đã ổn định. Lần tổng hợp này chỉ đọc nguồn và kiểm tra tài liệu, không chạy Service, sửa DNS hoặc nghiệm thu Windows.
