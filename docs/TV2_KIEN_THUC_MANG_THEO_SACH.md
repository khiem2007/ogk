# Kiến thức mạng máy tính cho Thành viên 2 - OpenGuard Kids

Tổng hợp ngày 13/12/2026 từ đề bài OGK, tài liệu tổng quan/phân công trong repository và **James F. Kurose, Keith W. Ross, Computer Networking: A Top-Down Approach, Sixth Edition** do người dùng cung cấp. Đây là tài liệu học và đối chiếu thiết kế, không phải biên bản chạy lại kiểm thử.

## 1. Phạm vi của bạn và cách đọc tài liệu

OGK gồm Backend/DNS resolver do TV1 phụ trách, Windows Agent do TV2 phụ trách và Dashboard/Tray do TV3 phụ trách. Theo [PHAN_CONG.md](PHAN_CONG.md), TV2 sở hữu core policy/counter, Windows Service/helper, đồng bộ, DNS adapter và đóng gói. DNS resolver thuộc TV1; TV2 phải hiểu giao thức để tích hợp resolver và quản lý cấu hình mạng Windows đúng cách.

Những nhiệm vụ liên quan trực tiếp đến mạng của TV2 là:

| Phần việc | Câu hỏi kiến thức cần trả lời |
|---|---|
| B01, B05, B08: Service/helper/IPC | Tiến trình trao đổi thông điệp thế nào? Đâu là IPC cục bộ, đâu là kết nối mạng? Vì sao localhost không thay cho xác thực? |
| B06: enroll, heartbeat, policy, outbox | Agent xác thực server/thiết bị thế nào? Khi request hoặc phản hồi bị mất thì dữ liệu có mất/trùng không? |
| B07: lệnh khẩn, WebSocket, polling | Server gửi lệnh đến máy sau NAT thế nào? Nhận lệnh khác thực thi lệnh ở đâu? |
| B09, B10: DNS adapter, cài/gỡ | DNS của adapter đến từ đâu? IPv4/IPv6 khác nhau thế nào? Khôi phục đúng cấu hình gốc cần lưu gì? |
| B02, B04 và M6: clock/counter | Thời gian server nhận sự kiện khác thời gian sự kiện xảy ra thế nào? Độ trễ mạng ảnh hưởng đối chiếu đồng hồ ra sao? |
| M3, M4, M5 | Vì sao có đường vòng? Đo độ trễ thế nào? Phân biệt mất NIC, lỗi server và Agent chết ra sao? |

B03 về lịch/quota, nhiều phần của B04 và B05 về Windows là kiến thức hệ điều hành và thiết kế phần mềm. Sách mạng cung cấp nền tảng, nhưng không hướng dẫn đầy đủ những phần này.

**Quy ước nguồn:** các đoạn “Theo sách” là kiến thức sách trình bày; “Áp dụng OGK” là liên hệ thiết kế từ kiến thức đó với tài liệu dự án. Không coi thiết kế outbox, WebSocket, DPAPI hay thuật toán counter là nội dung nguyên văn của sách.

**Quy ước trang:** `tr.` là số trang in trong sách. Trong đúng bản PDF được cung cấp, **trang PDF = trang in + 27**; ví dụ tr. 130 là trang PDF 157. Trang đề bài OGK trùng số trang PDF.

### Bản đồ đọc sách

| Ưu tiên | Mục sách và trang in | Trang PDF | Dùng cho |
|---|---|---|---|
| Nền tảng | §1.4, tr. 35–46; §1.5, tr. 47–55 | 62–73; 74–82 | Độ trễ, mất gói, thông lượng, phân tầng, đóng gói |
| Rất cao | §2.1, tr. 84–97; §2.2, tr. 98–115 | 111–124; 125–142 | Client–server, socket, HTTP và hợp đồng đồng bộ |
| Rất cao | §2.5, tr. 130–143 | 157–170 | DNS, cache, TTL, bản ghi và thông điệp |
| Cao | §2.7, tr. 156–168; §3.2–3.3, tr. 191–204 | 183–195; 218–231 | Lập trình socket, port, UDP/TCP |
| Rất cao | §3.4.1, tr. 206–215; §3.5, tr. 230–258 | 233–242; 257–285 | ACK, timeout, retransmission, TCP và giới hạn của nó |
| Cao | §4.4.2, tr. 338–352; §4.4.3, tr. 353–355; §4.4.4, tr. 356–362 | 365–379; 380–382; 383–389 | Interface, IPv4, DHCP, NAT, ICMP, IPv6 |
| Bổ trợ | §5.4.1, tr. 462–468; §5.7, tr. 495–500 | 489–495; 522–527 | ARP và ghép toàn bộ luồng mở một trang web |
| Rất cao | §8.1, tr. 672–675; §8.3–8.4, tr. 688–705; §8.6, tr. 711–717 | 699–702; 715–732; 738–744 | Toàn vẹn, xác thực, chữ ký, chứng chỉ và kênh bảo mật |
| Cao cho M3 | §8.7.1, tr. 718–720; §8.9.1, tr. 731–739 | 745–747; 758–766 | VPN và giới hạn của bộ lọc |
| Bổ trợ | §9.2, tr. 760–763 | 787–790 | Mô hình quản lý tập trung và agent trên thiết bị |

Không cần ưu tiên học sâu FTP/email, DHT, thuật toán định tuyến OSPF/BGP hay multimedia để giải thích phần việc TV2. Chúng vẫn thuộc môn học nhưng ít gắn trực tiếp với đầu ra hiện tại của bạn.

## 2. Phân tầng và client–server: xác định đúng nơi công việc diễn ra

**Theo sách:** §1.5 mô tả mô hình Internet năm tầng: application, transport, network, link, physical. Dữ liệu ứng dụng được đóng gói qua các tầng. §2.1.2 giải thích tiến trình và socket; client là bên khởi tạo giao tiếp, server chờ tiếp nhận. §2.1.5 định nghĩa một giao thức ứng dụng bằng loại thông điệp, cú pháp, ý nghĩa trường và quy tắc trao đổi.

**Áp dụng OGK:** các API, policy, heartbeat, event và command là thông điệp/nghiệp vụ tầng ứng dụng. TCP/UDP vận chuyển dữ liệu giữa endpoint; IP xử lý địa chỉ và chuyển gói; Ethernet/Wi-Fi phục vụ đường truyền bên dưới. Đổi DNS adapter không biến OGK thành router hoặc firewall cho toàn bộ lưu lượng.

```mermaid
flowchart LR
    D[Dashboard] -->|HTTPS| S[Backend]
    A[Windows Agent] -->|Chủ động kết nối HTTPS/WSS| S
    S -.->|Thông báo trên kết nối đã thiết lập| A
    H[Helper / Tray] <-->|Named Pipe cục bộ| A
    B[Trình duyệt / Windows stub] -->|DNS| P[DNS proxy loopback]
    P -->|DNS khi cần forward| U[Upstream resolver]
```

Đây là sơ đồ ứng dụng, không phải ảnh bắt gói. Luồng HTTPS đi ra ngoài máy thường có thể mô tả là `HTTP → TLS → TCP → IP → lớp liên kết`. Luồng DNS điển hình là `DNS → UDP → IP`; OGK còn yêu cầu đường TCP. Named Pipe cục bộ không nên được vẽ như một kết nối TCP ra Internet. Gói loopback không cần đi qua card Ethernet vật lý hay router gia đình.

Trong cùng hệ thống, Agent là **client** khi kết nối Backend, còn DNS proxy là **server** đối với Windows stub và là **client** khi hỏi upstream. Vai trò client/server phụ thuộc từng cuộc giao tiếp, không phụ thuộc việc chương trình chạy dưới dạng Windows Service.

§9.2 cung cấp một phép đối chiếu hữu ích: Dashboard/Backend gần với managing entity; máy Windows là managed device; Agent thực hiện tác động cục bộ. Đây là tương đồng kiến trúc; OGK dùng giao thức ứng dụng trên HTTPS/WebSocket, không vì vậy mà được gọi là hệ thống SNMP.

**Cần giải thích được:** vì sao Dashboard chỉ gọi Backend, vì sao Agent chủ động kết nối ra, và vì sao HTTP thành công chưa chứng minh helper đã khóa phiên trẻ.

## 3. HTTP và đồng bộ: B06, B07

### 3.1. Những phần HTTP cần nắm

**Theo sách:** §2.2 trình bày request/response, method, header, body, status code và kết nối persistent/non-persistent. HTTP stateless không có nghĩa ứng dụng không được lưu trạng thái; sách còn mô tả cách bổ sung trạng thái qua cookie. Persistent connection cho phép nhiều lượt trao đổi dùng lại kết nối, giảm chi phí thiết lập so với mở mới mỗi lần.

**Áp dụng OGK:** Agent gửi request enroll/heartbeat/event, tải policy, nhận và ACK command. JSON chứa dữ liệu nghiệp vụ; HTTP là cơ chế chuyển request/response. Hợp đồng phải nói rõ trường version, event ID, command ID, expiry, thông tin lỗi và ý nghĩa ACK, chứ không chỉ liệt kê URL.

Luồng policy cần hiểu:

1. Phụ huynh lưu thay đổi trên Dashboard; Backend tạo policy version mới.
2. Agent biết version mới qua đồng bộ, tải snapshot.
3. Agent kiểm tra cấu trúc, thiết bị đích, toàn vẹn và version.
4. Agent lưu/áp dụng nguyên tử; bản không hợp lệ không thay bản đang hoạt động.
5. Agent báo **version thực sự đã áp dụng** để giao diện đối chiếu.

`HTTP 200`, “đã tải”, “đã lưu cache” và “đã áp dụng” là các mốc khác nhau. Chỉ bước cuối mới chứng minh quy tắc đang có hiệu lực ở Agent. Mã HTTP cũng phải đi kèm kiểm tra nội dung phản hồi theo contract.

### 3.2. Heartbeat và lệnh khẩn có mục tiêu khác nhau

Đề bài trang 4 yêu cầu heartbeat 60 giây và WebSocket cho lệnh khẩn dưới 5 giây. Heartbeat dùng đối chiếu trạng thái/version/thời gian server; WebSocket tạo đường thông báo nhanh. Kiến trúc OGK vẫn giữ hàng đợi lệnh bền vững và polling khi đường thông báo gián đoạn.

Nếu chỉ polling với chu kỳ `P`, thời gian chờ đến lượt hỏi tiếp theo có thể gần `P`. Với giả định thời điểm phát sinh lệnh phân bố đều trong chu kỳ, thời gian chờ trung bình xấp xỉ `P/2`. Vì thế polling 60 giây không đáp ứng được mục tiêu lệnh khẩn dưới 5 giây.

Tương tự, heartbeat đúng 60 giây chưa tự chứng minh policy có hiệu lực trong 60 giây: tổng thời gian còn gồm tải, xác minh, ghi và apply. Cần đo từ lúc lưu ở Dashboard/API đến lúc Agent áp dụng thật; cơ chế cập nhật cần có đủ phần thời gian dự phòng.

**Giới hạn nguồn:** suy luận về chu kỳ polling là áp dụng vào OGK. Sách cung cấp nền HTTP, TCP và độ trễ; bản 6 không trình bày WebSocket như một mục học riêng. Không dùng phần HTTP persistent để thay cho đặc tả WebSocket.

## 4. UDP, TCP, port và socket: B06, B09, hỗ trợ M1

**Theo sách:** §3.2 giải thích multiplexing/demultiplexing: transport chuyển dữ liệu tới đúng socket, dùng thông tin port và địa chỉ. §3.3 trình bày UDP; §3.5 trình bày TCP. §2.7 minh họa lập trình client/server với socket.

| Đặc tính | UDP | TCP | Liên hệ OGK |
|---|---|---|---|
| Thiết lập | Không có handshake kiểu TCP | Thiết lập kết nối bằng handshake ba bước | DNS truy vấn nhỏ thường dùng UDP; HTTPS dùng TCP |
| Dữ liệu | Datagram riêng biệt | Luồng byte có thứ tự | Không giả định một lần đọc TCP nhận đủ một thông điệp |
| Tin cậy | Không tự bảo đảm giao đủ, đúng thứ tự, loại trùng | Truyền lại và sắp thứ tự byte trong kết nối | TCP không thay cho lưu bền vững event/command |
| Điều tiết | Không có flow/congestion control như TCP | Có điều khiển luồng và tắc nghẽn | Không đẩy backlog không giới hạn sau reconnect |
| Bảo mật | Không tự mã hóa | Không tự mã hóa | Kênh Agent cần TLS và kiểm tra danh tính |

TCP handshake gồm SYN → SYN/ACK → ACK (§3.5.6). TCP ACK là xác nhận ở tầng vận chuyển; không khẳng định tiến trình nhận đã xử lý yêu cầu hay ghi database. Điều khiển luồng bảo vệ bộ đệm phía nhận; điều khiển tắc nghẽn giảm tải lên mạng. Cả hai cũng không quản lý giúp dung lượng SQLite outbox.

DNS cổng UDP 53 và TCP 53 là hai endpoint theo transport khác nhau. Kiểm tra UDP thành công chưa chứng minh TCP hoạt động. Port nguồn của client thường khác 53; phản hồi quay về đúng endpoint đã gửi yêu cầu.

**Điểm cần phân biệt với cách trình bày giản lược trong sách:** §2.5 chủ yếu minh họa DNS qua UDP 53. Theo [DNS README](../agent/dns/README.md), OGK hỗ trợ UDP/TCP và thử lại bằng TCP khi phản hồi upstream qua UDP bị cắt ngắn. Không rút ra kết luận “DNS chỉ dùng UDP” từ ví dụ trong sách.

**Kiểm chứng nên có:** nhận diện địa chỉ/port hai chiều trong capture, thử UDP và TCP riêng, quan sát timeout, đối chiếu query ID với response. Kiểm tra cổng trống và listener khỏe trước khi đổi DNS adapter.

## 5. Truyền tin tin cậy ở tầng ứng dụng: trọng tâm B06, B07 và M5

### 5.1. Vì sao dùng TCP vẫn cần outbox và chống trùng?

**Theo sách:** §3.4.1 xây dựng reliable data transfer từ ACK, số thứ tự, timer và retransmission. Khi không nhận ACK, bên gửi không biết chắc dữ liệu mất, ACK mất hay mạng chỉ chậm. Gửi lại có thể tạo bản trùng nên phía nhận cần nhận biết.

**Áp dụng OGK:** vấn đề tương tự xuất hiện ở cấp sự kiện nghiệp vụ, dù TCP đang hoạt động đúng. Ví dụ:

```text
Agent lưu event E vào SQLite
Agent gửi E → Server ghi E và COMMIT
Server gửi application ACK(E) → kết nối đứt trước khi Agent nhận
Agent vẫn giữ E → sau reconnect gửi lại chính E
Server nhận cùng ID → không cộng usage lần hai → ACK(E) lại
Agent nhận ACK khớp ID → xóa E khỏi outbox
```

TCP có thể đã giao toàn bộ request, nhưng Agent chưa biết transaction đã commit hay chưa. Retry là cần thiết; tạo ID mới khi retry sẽ phá cơ chế chống trùng. Phía server cần ràng buộc duy nhất theo `(device_id, event_id)` và ACK sau commit. Phía Agent chỉ xóa các ID đã được ACK, kể cả khi một batch chỉ được xác nhận một phần.

Đây là **gửi ít nhất một lần kết hợp chống trùng ở tầng ứng dụng**. Không tuyên bố toàn bộ tác động lên Windows có bảo đảm exactly-once. SQLite outbox, transaction và UUID là cách OGK vận dụng nguyên lý; sách không cung cấp sẵn thiết kế này.

### 5.2. Command cần thêm trạng thái và thời hạn

Chuỗi trạng thái `queued → delivered → executed/failed/expired` cho biết tiến độ nghiệp vụ. `delivered` chỉ nói Agent đã nhận. `executed` cần bằng chứng tác động thực tế, chẳng hạn helper xác nhận trạng thái khóa đúng phiên.

Theo [sync README](../agent/sync/README.md), Agent lưu lệnh trước khi thi hành và lưu kết quả trước khi ACK; có thể gửi lại ACK sau restart. Nếu crash xảy ra giữa tác động lên OS và lưu kết quả, cần đối chiếu trạng thái/idempotency khi phục hồi; một transaction SQLite không bao trùm tự động thao tác Windows.

Lệnh miễn 15 phút phải giữ ID và deadline đã xác lập. Nhận lại cùng command sau 5 phút không được khởi động lại 15 phút từ đầu. Expiry/version và trạng thái bền vững xử lý các lỗi mà TCP hoặc TLS không tự giải quyết ở cấp nghiệp vụ.

### 5.3. Timeout, backoff và jitter

§3.5.3 giải thích timeout quá ngắn gây gửi lại không cần thiết, quá dài làm phục hồi chậm. Sách nêu mô hình TCP:

```text
EstimatedRTT ← (1 − α) × EstimatedRTT + α × SampleRTT
TimeoutInterval = EstimatedRTT + 4 × DevRTT
```

Đây là cơ chế TCP do hệ thống mạng thực hiện, không phải công thức bắt buộc cho HTTP retry của OGK. Ở tầng ứng dụng, có thể dùng backoff tăng dần có giới hạn và jitter như yêu cầu B06, để nhiều Agent không cùng retry dồn vào server sau sự cố. Jitter trong retry là độ ngẫu nhiên của thời gian chờ; đừng nhầm với jitter mô tả biến thiên độ trễ mạng.

Không retry mọi lỗi theo một cách. Lỗi kết nối tạm thời khác lỗi xác thực, policy sai chữ ký hoặc schema không hợp lệ. Gặp lỗi xác minh phải giữ ranh giới tin cậy; việc reconnect không làm một policy sai trở thành hợp lệ.

**Bài kiểm chứng quan trọng:** server commit rồi làm mất ACK, restart Agent, gửi lại cùng ID, đối chiếu số dòng và tổng usage trên server. Với command, kiểm tra retry không kéo dài grant và không phát ACK executed chỉ vì socket đã nhận được byte.

## 6. DNS và bộ lọc tên miền: B09, B10, M1, M3

### 6.1. DNS giải quyết tên, không đo hành vi sử dụng web

**Theo sách:** §2.5 xem DNS vừa là cơ sở dữ liệu phân tán vừa là giao thức tầng ứng dụng. Client hỏi local resolver; hệ thống phân cấp gồm root, TLD và authoritative server. Sách phân biệt truy vấn đệ quy/tuần tự, cache và resource record `(Name, Value, Type, TTL)`.

Đối với OGK, Windows stub hỏi proxy loopback. Proxy quyết định theo rule/cache hoặc hỏi upstream. Upstream có thể đã có cache hoặc làm tiếp công việc phân giải; không phải mỗi query đều đi lần lượt qua root, TLD, authoritative.

```text
Trình duyệt cần địa chỉ của một hostname
  → Windows stub resolver
  → DNS proxy OGK tại loopback:53
      → miền bị chặn: tạo phản hồi theo policy
      → miền được phép và cache phù hợp: trả cache
      → cần phân giải: hỏi upstream không phải loopback
  ← phản hồi DNS
  → nếu có địa chỉ phù hợp, trình duyệt mới thiết lập kết nối web
```

Các điểm phải hiểu khi giải thích capture:

| Nội dung | Ý nghĩa |
|---|---|
| A | Ánh xạ hostname sang địa chỉ IPv4 |
| AAAA | Địa chỉ IPv6; cần xét khi tích hợp dual-stack của dự án |
| CNAME | Bí danh trỏ sang một tên chính tắc; nền tảng để hiểu mapping SafeSearch |
| NS | Chỉ máy chủ có thẩm quyền của miền |
| TTL của bản ghi | Giới hạn thời gian giữ bản ghi cache; khác IP TTL/hop limit |
| Query ID và question | Đối chiếu câu hỏi với phản hồi; ID không phải token xác thực |
| Answer/authority/additional | Các nhóm bản ghi trong thông điệp DNS, xem Hình 2.23 tr. 141 |

§2.5.3 tập trung A/NS/CNAME/MX; việc kiểm tra AAAA/IPv6 là liên hệ thêm với §4.4.4 và yêu cầu dự án.

**DNS query không chứng minh trẻ đang xem trang, cũng không cho biết xem trong bao lâu.** Cache có thể làm nhiều lần truy cập không phát sinh query; ứng dụng nền cũng có thể phát query; một trang có thể dùng nhiều hostname. Do đó không lấy số query hoặc khoảng giữa hai query làm thời lượng sử dụng website. Đây là suy luận từ chức năng DNS và cache, gắn với nguyên tắc telemetry tối thiểu của OGK.

### 6.2. Cache, rule và HTTPS

Cache giúp giảm độ trễ và lưu lượng. Nhưng thay policy không tự đóng một kết nối web đã mở hoặc xóa mọi cache trong ứng dụng. Kết quả “trang vẫn mở được” phải được phân tích theo cache/kết nối hiện có, không chỉ theo bản ghi mới ở proxy.

DNS chỉ nhận hostname trong query, không nhận đường dẫn `/bai-hoc` hoặc nội dung HTTPS. Nó có thể ngăn bước phân giải cho một hostname của website HTTPS, nhưng không phân biệt hai đường dẫn trên cùng hostname. “Lọc được miền của trang HTTPS” khác “đọc/giải mã HTTPS”.

Khớp miền con phải đúng ranh giới nhãn: rule `example.test` có thể bao phủ `a.example.test`, nhưng không được khớp `badexample.test`. Chuẩn hóa tên/IDNA là chi tiết resolver của dự án; TV2 cần kiểm tra qua hợp đồng và ca tích hợp, không nhận toàn bộ phần này là nhiệm vụ resolver của mình.

SafeSearch trong tài liệu OGK dùng CNAME/mapping tới đích cưỡng chế. Hiểu CNAME theo sách giúp giải thích cách làm, nhưng mapping cụ thể thuộc nhà cung cấp và cấu hình dự án. Theo DNS README, phạm vi đang mô tả là `www.google.com`; không suy rộng thành mọi miền Google hay YouTube. Thấy alias trong `nslookup` chưa đủ: đề bài yêu cầu cả kiểm tra trình duyệt.

### 6.3. DNS adapter phải được thay đổi và khôi phục có kiểm soát

§4.4.2 cho biết DHCP có thể cấp IP, subnet mask, gateway và DNS server. Vì vậy TV2 phải lưu cả **nguồn cấu hình DNS** và **giá trị cấu hình**, thay vì chỉ chụp danh sách IP rồi ghi ngược lại.

Quy trình B09 cần giải thích:

1. Nhận diện từng adapter; lưu định danh ổn định, cấu hình DNS IPv4/IPv6 và chế độ tự động/tĩnh.
2. Kiểm tra quyền, cổng UDP/TCP, resolver và upstream trước khi thay đổi.
3. Đưa truy vấn hệ thống qua proxy theo thiết kế đã kiểm chứng.
4. Thử phân giải, rule và đường đi thực tế; có lỗi thì rollback.
5. Khi gỡ cài đặt, restore về đúng chế độ và cấu hình đã lưu, có kiểm tra sau restore.

Nếu DNS ban đầu tự động qua DHCP, khôi phục thành danh sách tĩnh có cùng IP hôm nay vẫn chưa phải trở về cấu hình gốc: sang mạng khác, danh sách đó có thể sai. Chế độ nhận IP tự động và chế độ DNS tự động cũng cần được ghi nhận riêng; không suy một cái từ cái kia.

Không dùng chính loopback proxy làm upstream, vì sẽ tạo vòng lặp tự hỏi mình. Không xem một resolver ngoài không lọc là “DNS dự phòng an toàn” nếu đường đó làm query đi vòng qua policy. Các yêu cầu này đến từ kiến trúc OGK, được giải thích bằng vai trò client/resolver/upstream trong sách.

## 7. IP, DHCP, NAT và chẩn đoán: B06, B09, M5

**Theo sách:** địa chỉ IP gắn với interface (§4.4.2); một thiết bị có thể có nhiều interface. IPv4 dùng địa chỉ 32 bit, IPv6 128 bit (§4.4.4). DHCP tự động cấp cấu hình; NAT ánh xạ địa chỉ/port giữa mạng riêng và bên ngoài. ICMP phục vụ báo lỗi/chẩn đoán (§4.4.3). ARP liên hệ địa chỉ IPv4 với địa chỉ lớp liên kết trong LAN (§5.4.1).

**Áp dụng OGK:**

- Nhiều máy trong nhà có thể dùng chung IP công cộng qua NAT. IP không thay thế `device_id` và credential thiết bị; đổi mạng cũng không nên tạo thiết bị mới chỉ vì IP đổi.
- Agent chủ động mở kết nối tới Backend giúp trao đổi qua nhiều cấu hình NAT gia đình mà không cần Dashboard kết nối trực tiếp vào máy trẻ. Server gửi thông báo trên kết nối Agent đã mở; vẫn cần xét timeout và reconnect, không coi mọi firewall đều cho phép.
- Chỉ sửa đường IPv4 chưa đủ chứng minh mọi truy vấn đi qua proxy. Phải kiểm tra IPv6, adapter khác và resolver riêng của ứng dụng theo cấu hình lab.
- Đứt NIC không đồng nghĩa Agent/Backend cục bộ biến mất. Nếu API ở `127.0.0.1`, tắt NIC có thể làm mất upstream nhưng kết nối Agent–API vẫn tồn tại. Thử mất mạng và thử API down phải là hai ca riêng.
- Ping thành công chỉ cung cấp bằng chứng ICMP; chưa chứng minh TCP tới API, TLS, token và nghiệp vụ hoạt động. Ngược lại, ping không trả lời cũng chưa kết luận HTTPS hỏng.

Chuỗi chẩn đoán nên đi từ **interface/đường đi → DNS → TCP → TLS → HTTP/xác thực → nghiệp vụ**. Ví dụ: query tới proxy thất bại là vấn đề khác với query thành công nhưng pin TLS sai; token hết hạn cũng không phải “mất Internet”. Đặt tên lỗi rõ giúp Tray phản ánh đúng tình trạng.

## 8. TLS, toàn vẹn policy và chống replay: B05–B07

### 8.1. Ba thuộc tính bảo mật phải tách biệt

Theo §8.1 và §8.6, bảo mật kênh cần xét confidentiality, integrity và endpoint authentication.

| Thuộc tính | Câu hỏi | Áp dụng OGK |
|---|---|---|
| Bí mật | Người nghe lén đọc được gì? | TLS bảo vệ token, policy và event trên đường truyền |
| Toàn vẹn | Dữ liệu có bị đổi không? | Bảo vệ kênh; xác minh chữ ký policy cả khi đọc cache |
| Xác thực | Đang nói chuyện với đúng bên không? | Agent kiểm tra server; Backend kiểm tra credential thiết bị |

TCP checksum không phải cơ chế chống giả mạo. §8.3.1–8.3.2 giải thích checksum/hash không khóa khác MAC: nếu chỉ gửi nội dung và hash, kẻ sửa nội dung có thể tính lại hash. Hash của file executable giúp đối chiếu nội dung file với mẫu tin cậy; nó không tự chứng minh ai phát hành file.

### 8.2. Chứng chỉ và pinning

§8.3.3 giải thích CA gắn danh tính với public key; §8.6 giải thích handshake và trao đổi dữ liệu qua kênh bảo mật. Trong OGK, Agent phải kiểm tra chuỗi tin cậy, hostname, thời hạn chứng chỉ và pin theo cấu hình dự án. Pinning là kiểm tra bổ sung trong thiết kế này; không dùng nó làm lý do bỏ xác minh CA/hostname.

Đề bài yêu cầu TLS 1.2+ và pinning. Tài liệu triển khai Agent mô tả SPKI pin; SPKI pin ghim public key, không đồng nhất với băm toàn bộ certificate. Cần thống nhất kiểu pin, dữ liệu đã băm và cách thay khóa với TV1. Các chi tiết pinning này là yêu cầu/triển khai OGK, không phải phần hướng dẫn trực tiếp của §8.6.

**Cách dùng sách đúng:** mục sách mang tên “SSL” và trình bày các cơ chế/thuật toán của thời điểm xuất bản. Dùng để hiểu mục đích handshake, chứng chỉ và integrity; không sao chép lựa chọn giao thức/thuật toán cũ thành cấu hình OGK. TLS 1.2+, SHA-256 và Ed25519 được nhắc ở đây theo đề bài/tài liệu dự án.

### 8.3. Vì sao HTTPS rồi vẫn cần ký policy?

TLS bảo vệ cuộc trao đổi. Sau khi snapshot được lưu vào đĩa và đọc lại offline, lần đọc đó không nằm trong kênh TLS cũ. Chữ ký ứng dụng cho phép Agent kiểm tra nguồn gốc/toàn vẹn của snapshot đã lưu, với public key tin cậy.

Theo §8.3, MAC/HMAC dùng bí mật chung; chữ ký số dùng private key phía ký và public key phía xác minh. Trong thiết kế policy ký số, Agent chỉ cần public key để kiểm tra và không cần giữ khóa riêng của server. Theo sync README, OGK dùng Ed25519; sách cung cấp nguyên lý chữ ký, không hướng dẫn thuật toán Ed25519.

Quy trình xác minh phải bao gồm cấu trúc dữ liệu, chữ ký, thiết bị đích và version. Chữ ký hợp lệ cho thấy nội dung được ký; nó không tự nói bản đó là mới nhất. Snapshot cũ có chữ ký đúng vẫn cần bị xử lý theo quy tắc chống rollback/version.

### 8.4. Replay và ranh giới cục bộ

§8.4 mô tả playback/replay và vai trò thông tin tươi như nonce. Trong OGK, ID ổn định, expiry, version và trạng thái đã xử lý giúp ngăn lệnh cũ tạo thêm tác dụng. TLS bảo vệ phiên truyền không loại bỏ nhu cầu xử lý retry/replay nghiệp vụ qua các phiên kết nối hoặc lần restart.

Named Pipe ACL, SID/session, DPAPI và quyền ProgramData là phần Windows. Có thể liên hệ với nguyên lý xác thực và đặc quyền tối thiểu, nhưng không gán cơ chế cụ thể cho sách mạng. Nếu dùng localhost thì tiến trình khác trên cùng máy vẫn có thể tìm cách truy cập; bind loopback chỉ giới hạn phạm vi mạng, không chứng minh danh tính người gọi.

**Cần kiểm chứng:** chứng chỉ/pin sai bị từ chối; sửa một byte policy bị từ chối; sai device hoặc version cũ không được áp dụng trái quy tắc; retry command không kéo dài grant; IPC không tin SID/session chỉ vì payload tự khai.

## 9. Đường vòng: viết M3 dựa trên giới hạn quan sát

§8.9.1 giải thích một bộ lọc chỉ thực thi hiệu quả khi lưu lượng cần kiểm soát thực sự đi qua nó. Kết hợp với DNS ở §2.5, TLS ở §8.6 và VPN ở §8.7.1, có thể phân tích các đường vòng của OGK như sau.

| Tình huống | Giải thích kỹ thuật | Cần kết luận trong báo cáo |
|---|---|---|
| Tự chọn DNS ngoài | Query không đi qua loopback proxy | Đổi cấu hình DNS mặc định không bằng cưỡng chế mọi truy vấn; nêu quyền/egress policy nếu đề xuất đối phó |
| DoH | Ứng dụng có đường DNS riêng bên trong HTTPS | Proxy DNS thường không xử lý được query này; đây là kiến thức bổ sung từ tài liệu dự án, không phải mục DoH trong bản 6 |
| DoT | Truy vấn DNS đi qua một kênh TLS đến resolver khác | Tương tự, ngoài đường DNS thông thường; kết luận theo thử nghiệm thực tế |
| VPN/proxy | Lưu lượng hoặc phân giải tên có thể đi theo tunnel/đầu xa | §8.7 cho nền tảng VPN, nhưng hành vi DNS còn phụ thuộc loại VPN/proxy và cấu hình |
| IP trực tiếp/địa chỉ đã biết | Kết nối có thể không cần query qua proxy | IP trực tiếp không luôn mở được mọi website; còn phụ thuộc virtual hosting và danh tính TLS |
| Cache/kết nối đã mở | Không có query mới để proxy áp rule mới | Ghi rõ trạng thái cache và connection khi thử |
| Tài khoản Windows khác | Ranh giới áp dụng app/usage theo SID có thể khác phạm vi DNS toàn máy | Tách kiểm soát phiên khỏi cấu hình mạng toàn máy |
| Kết thúc Agent/helper | Thành phần thực thi hoặc nguồn telemetry không còn hoạt động | Xác minh quyền, recovery và khoảng degraded; “không thấy helper” không chứng minh usage bằng 0 |
| Safe Mode/USB boot | Có thể không khởi chạy môi trường/dịch vụ đang thực thi policy | Thuộc hệ điều hành/khởi động; không suy ra đã chặn từ kiến thức DNS/TLS |

Đề bài trang 10 yêu cầu ít nhất bảy kỹ thuật, mỗi kỹ thuật có mô tả, kết quả thử và biện pháp/giới hạn. Bảng trên là khung phân tích, không phải kết quả chạy mới.

[Báo cáo mạng hiện có](BaoCaoKyThuatMang.md) ghi nhận lab đã thử DNS thủ công, DoH, DoT và IP trực tiếp có đường vòng; VPN/proxy, Safe Mode và USB boot chưa chạy. Giữ nguyên phân biệt này khi viết báo cáo, không biến đề xuất WFP/browser policy thành chức năng đã triển khai.

## 10. Độ trễ và đo hiệu năng: M4

**Theo sách:** §1.4 chia độ trễ tại một nút thành xử lý, chờ hàng đợi, truyền và lan truyền:

```text
d_nodal = d_proc + d_queue + d_trans + d_prop
d_trans = L / R
d_prop = distance / propagation_speed
```

`L` là số bit của gói, `R` là tốc độ truyền bit/s. Thông lượng là tốc độ dữ liệu đạt được; độ trễ là thời gian chờ. Đường truyền băng thông cao vẫn có thể trễ lớn vì hàng đợi hoặc xử lý chậm.

**Áp dụng OGK:** tổng độ trễ policy còn gồm công việc ứng dụng:

```text
T_policy = chờ phát hiện version mới
         + thời gian trao đổi mạng
         + xử lý server
         + xác minh/ghi/apply ở Agent
```

Độ trễ lệnh khẩn phải tính tới tác động Windows, không chỉ lúc WebSocket nhận thông báo. Nếu đo tới ACK trên server, hãy gọi đó là độ trễ tới ACK; nếu đo tới trạng thái phiên đã khóa, ghi mốc kết thúc tương ứng. Hai đại lượng không được đánh tráo.

Kế hoạch đo đáp ứng đề bài:

| Phép đo | Điều kiện cần giữ/ghi | Đầu ra |
|---|---|---|
| DNS trực tiếp và qua proxy | Cùng bộ query/record type/upstream; tách allowed, blocked, cache hit, cache miss | Ít nhất 30 mẫu cho mỗi phép đo/điều kiện báo cáo; p50/p95, lỗi và timeout |
| Policy | Từ mốc lưu policy đến applied version khớp | Ít nhất 30 mẫu, chu kỳ đồng bộ, cấu hình lab |
| Lệnh khẩn | Từ lúc phát lệnh đến tác động đã xác nhận | Đo riêng đường WebSocket và polling fallback |
| CPU/RAM | Idle và tải DNS; baseline; số core; tiến trình được cộng | Ít nhất 30 mẫu, đơn vị và cách lấy mẫu |

Với quy ước nearest-rank cho p95, sắp mẫu tăng dần rồi lấy vị trí `ceil(0.95 × n)` theo chỉ số bắt đầu từ 1. Khi `n = 30`, p95 là mẫu thứ 29. p50 có thể dùng median; phải công bố quy ước. Quy tắc thống kê này thuộc phương pháp đo dự án, không phải công thức từ §1.4.

Không loại timeout khỏi báo cáo rồi kết luận hệ thống nhanh; ghi riêng số lượng và cách xử lý mẫu lỗi. Dùng clock đơn điệu cho duration. Nếu mốc đầu/cuối lấy từ hai máy chưa đồng bộ, hiệu hai timestamp có thể chứa clock offset; nên đo từ cùng bộ điều phối hoặc mô tả rõ cách xử lý sai lệch.

Số đo hiện có trong báo cáo dự án so DNS upstream trực tiếp với đường proxy trả đích SafeSearch cache; hai câu trả lời khác nhau. Chúng mô tả hai đường đi của lab, chưa cô lập chi phí forwarding thuần. Cũng không lấy chênh lệch mean CPU toàn máy giữa hai lượt để tự kết luận CPU riêng của Agent.

## 11. Chịu lỗi và thời gian: M5, M6

### 11.1. Ba miền lỗi cần thử riêng

Nguyên lý timeout và ACK trong §3.4–3.5 giải thích việc phát hiện/khôi phục giao tiếp, nhưng giữ dữ liệu bền vững và khôi phục Windows Service là việc của ứng dụng/hệ điều hành.

| Sự cố | Hành vi cần kiểm tra ở OGK | Bằng chứng cần ghi |
|---|---|---|
| Mất đường mạng | Policy hợp lệ cục bộ tiếp tục được áp; request/event xếp hàng; không tự cấp ngoại lệ | Interface/route/API topology, backlog, trạng thái telemetry, thời gian nối lại |
| Backend dừng | Tách lỗi API khỏi lỗi DNS/Internet; retry có giới hạn; đồng bộ lại khi server chạy | Event ID trước/sau, số lần ACK, số bản ghi server |
| Agent bị kết thúc | Recovery service, nạp cache/checkpoint/outbox, nối lại helper đúng phiên | PID, thời gian phục hồi, usage trước/sau, khoảng thiếu tín hiệu |

Timeout là dấu hiệu chưa nhận phản hồi kịp, không phải bằng chứng chắc chắn máy bên kia đã tắt. Mất kết nối mạng cũng không chứng minh trẻ đã ngừng sử dụng máy. Ngược lại, thiếu telemetry không cho phép mặc định toàn bộ khoảng đó là sử dụng thực.

Nếu policy hết hạn sau một thời gian dài offline, đề bài trang 5 yêu cầu nhóm lựa chọn fail-open hoặc fail-closed và bảo vệ lý do. Không có đáp án duy nhất do TCP/DNS quyết định; phải ghi thành chính sách sản phẩm cụ thể, tách khỏi lỗi chữ ký hoặc mất helper.

### 11.2. Đồng hồ và dấu thời gian

M6 yêu cầu monotonic clock, đối chiếu server-time mỗi heartbeat và ngưỡng cảnh báo. Đây không phải một thuật toán NTP được sách hướng dẫn cho OGK. Các mục §1.4 và §3.5.3 chỉ cung cấp nền để hiểu độ trễ/RTT và vì sao thời gian nhận phản hồi không trùng thời gian server tạo phản hồi.

| Loại thời gian | Mục đích trong OGK |
|---|---|
| Wall-clock có timezone/UTC | Timestamp sự kiện, lịch, ngày địa phương, expiry |
| Monotonic | Đo khoảng trôi qua trong cùng phiên chạy, timeout và latency |
| Server-time đã xác thực | Mốc đối chiếu để phát hiện sai lệch đồng hồ cục bộ |

Không lấy `wall_now − wall_previous` làm usage nếu người dùng có thể chỉnh giờ. Nhưng monotonic cũng không tự cho biết máy có active, locked hay sleep: phải kết hợp tín hiệu đúng phiên và độ mới của telemetry. Không so sánh tùy tiện mốc monotonic qua reboot.

Server-time trong heartbeat phải đi qua kênh đã xác thực. Ngay cả khi nguồn thời gian tin cậy, phản hồi vẫn có độ trễ và bất đối xứng đường đi; lấy timestamp server làm thời gian chính xác tuyệt đối lúc Agent nhận là sai. Ngưỡng phát hiện skew cần xét sai số và môi trường đo, không suy một giá trị bắt buộc từ công thức RTT của TCP.

Theo báo cáo mạng hiện có, `ServerTimeGuard` dùng ngưỡng lệch tuyệt đối trên 60 giây và ngoại suy bằng monotonic. Đây là cấu hình/thiết kế dự án, không phải ngưỡng chuẩn do sách quy định. Event xảy ra offline phải giữ thời điểm quan sát và ID gốc khi đồng bộ lại, không đổi thành thời điểm server nhận rồi làm sai báo cáo theo ngày.

### 11.3. Phần đã có và còn cần kiểm chứng

Theo báo cáo mạng và tiến độ đang lưu trong repository, Agent đã tích hợp Service/helper, sync, DNS và có bằng chứng VM cho một số luồng. Tuy nhiên phép đo usage một giờ và M5 chưa đạt; các chiến dịch mất NIC ngày 08/12 gặp telemetry cũ/mất telemetry. Sleep/resume và reboot còn giới hạn kiểm chứng. Không dùng test core hoặc kiến thức lý thuyết để thay cho bằng chứng này.

Tiêu chí cần giữ theo PDF/phân công: policy có hiệu lực trong 60 giây, lệnh khẩn dưới 5 giây, sai số usage không quá ±30 giây/giờ; M4 tối thiểu 30 mẫu mỗi phép đo. “Đã viết”, “unit test đạt”, “đã quan sát trong VM” và “đã nghiệm thu đủ tiêu chí” là các mức bằng chứng khác nhau.

## 12. Lộ trình ôn và câu hỏi vấn đáp

### Thứ tự học gắn với đầu ra

1. **§1.5 → §2.1 → §2.2:** tự vẽ luồng Dashboard–Backend–Agent–helper; chú thích tầng và ý nghĩa từng ACK. Gắn B06/B07.
2. **§3.2–3.5:** giải thích UDP/TCP, socket, timeout và lost ACK; vẽ ví dụ một event gửi lại nhưng chỉ được tính một lần. Gắn B06/M5.
3. **§2.5 → §4.4.2/4.4.4:** giải thích DNS, TTL, CNAME, DHCP/static và backup/restore; phân biệt resolver TV1 với adapter TV2. Gắn B09/B10.
4. **§8.1/8.3/8.4/8.6:** giải thích TLS, CA, pin, chữ ký policy và replay; tách bảo mật kênh, nội dung lưu và quyền Windows. Gắn B05–B07.
5. **§8.7.1/8.9.1 → §1.4:** hoàn thiện giải thích M3, chọn mốc đo M4 và thiết kế ba kịch bản M5; bổ sung clock của M6 từ tài liệu dự án.
6. **§5.7 và §9.2:** ghép lại toàn bộ luồng và vai trò Agent; luyện trình bày mà không chỉ đọc tên framework.

### Các câu hỏi nên trả lời được bằng lời của mình

| Câu hỏi | Ý chính cần có |
|---|---|
| Vì sao dùng TCP vẫn cần ACK của API? | TCP xác nhận byte; API ACK xác nhận xử lý/commit theo contract |
| Server lưu event nhưng Agent không nhận ACK thì sao? | Retry cùng ID, server dedup, ACK lại, Agent mới xóa outbox |
| Vì sao heartbeat 60s không đủ cho lệnh khẩn 5s? | Chờ polling có thể gần cả chu kỳ; cần đường notify nhanh và đo toàn luồng |
| Có WebSocket rồi vì sao vẫn giữ polling? | Notify có thể mất khi disconnect; queue/polling phục hồi trạng thái bền vững |
| DNS ở tầng nào? | Application; dùng UDP/TCP bên dưới |
| Vì sao query DNS không phải thời lượng web? | Cache, truy vấn nền và nhiều hostname; không có tín hiệu foreground/duration |
| Vì sao chặn DNS chưa chặn tuyệt đối trang HTTPS? | Chỉ tác động phân giải; resolver khác, cache, kết nối cũ, địa chỉ đã biết có thể đi vòng |
| Vì sao phải xét IPv6? | Cần kiểm chứng cả đường truy vấn/adapter; cấu hình IPv4 không tự bao phủ mọi đường đi |
| Vì sao restore DNS phải giữ chế độ DHCP/static? | Khôi phục hành vi cấu hình, không chỉ giá trị IP tại một thời điểm |
| Vì sao Agent kết nối ra server? | Phù hợp mô hình client–server/NAT, không cần mở endpoint quản trị vào máy trẻ |
| HTTPS rồi sao còn ký policy? | TLS bảo vệ truyền; chữ ký xác minh snapshot lưu/offline, kết hợp version chống rollback |
| SHA-256 file có phải xác thực server không? | Không; là nhận diện nội dung. Xác thực server dùng chứng chỉ/khóa tin cậy |
| Nhận lại grant 15 phút sau restart có được thêm 15 phút không? | Không; giữ ID và deadline/tác dụng đã lưu |
| Ping được có chứng minh Agent online không? | Không; còn TCP/TLS/auth/nghiệp vụ |
| Thử tắt NIC khi server ở loopback chứng minh gì? | Có thể chỉ mất đường ra upstream, chưa chứng minh Agent mất API |
| Vì sao p95 cần bên cạnh trung bình? | Thể hiện phần chậm của phân bố; phải kèm số mẫu, lỗi và điều kiện đo |
| Monotonic có tự bảo đảm usage chính xác không? | Không; cần telemetry đúng phiên, loại khoảng thiếu tín hiệu/sleep/locked |
| Sách có dạy trực tiếp DPAPI/WTS/WebSocket/DoH không? | Không trong phạm vi các mục dùng ở đây; đó là cơ chế bổ sung từ dự án/tài liệu chuyên biệt |

## 13. Ghi chú đối chiếu tài liệu và danh mục nguồn

**Một số Markdown còn thông tin cũ.** [SRS.md](SRS.md) hiện gọi WebSocket/SafeSearch là mở rộng và NFR-06 ghi policy ≤70s, command ≤10s. PDF chính thức trang 4, 7–9 và [PHAN_CONG.md](PHAN_CONG.md) yêu cầu WebSocket/SafeSearch bắt buộc, policy trong 60s và lệnh khẩn dưới 5s. Bản học này dùng yêu cầu PDF; không chỉnh sửa SRS trong lần tổng hợp.

PROJECT_BRIEF còn đoạn đề xuất cộng usage trong degraded và fallback disconnect. Khi học phần hiện hành cần đối chiếu ARCHITECTURE và báo cáo: thiếu telemetry không đủ để khẳng định usage thực, và disconnect không tương đương lock. Đây là điểm cần giữ rõ khi giải thích ACK tác động Windows.

Nguồn chính và vai trò:

- **[Computer Networking: A Top-Down Approach, 6th Edition](<D:/ĐẠI HỌC/Mạng Máy Tính/Sách/Computer.Networking.A.TopDown.Approach.6th.Edition.pdf>):** nền tảng lý thuyết; mục/trang ghi ngay tại từng chủ đề và bảng đọc.
- **[Đề bài OGK](DoAn_UD_QL_SD_PC_TreEm.pdf):** tr. 3–5 kiến trúc/giao thức/offline; tr. 6–9 chức năng, độ trễ, integrity, bảo mật; tr. 10 M1–M6.
- **[README dự án](../README.md), [PROJECT_BRIEF.md](PROJECT_BRIEF.md):** bối cảnh chung Backend/DNS, Windows Agent, Dashboard/Tray và thiết kế dự kiến.
- **[PHAN_CONG.md](PHAN_CONG.md):** phạm vi B01–B10, ranh giới TV1/TV2/TV3, đầu ra M3–M6 của TV2.
- **[ARCHITECTURE.md](ARCHITECTURE.md), [Agent README](../agent/README.md):** luồng tích hợp, trust boundary, hành vi offline và giới hạn Windows.
- **[Sync README](../agent/sync/README.md), [DNS README](../agent/dns/README.md):** outbox, command ACK, Ed25519, UDP/TCP và phạm vi SafeSearch được mô tả trong repository.
- **[BaoCaoKyThuatMang.md](BaoCaoKyThuatMang.md), [PROGRESS.md](PROGRESS.md):** kết quả lab được ghi nhận và những ca chưa hoàn tất; không phải kết quả kiểm thử mới của tài liệu này.
- **[SRS.md](SRS.md):** đối chiếu các thông tin chưa thống nhất với PDF chính thức.

Các sơ đồ, ví dụ event E, công thức tách độ trễ policy và lộ trình học là phần tổng hợp/diễn giải cho OGK. Tài liệu không tái bản các chương sách và không khẳng định mọi cơ chế Windows hay giao thức mới đều được bản 6 trình bày.
