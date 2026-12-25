# Báo cáo kỹ thuật hệ thống và mạng

Báo cáo trình bày luồng mạng, lựa chọn kỹ thuật và kết quả thử của toàn bộ OGK. Bản Markdown còn đang hoàn thiện để xuất `docs/BaoCaoKyThuatMang.pdf`; các phép đo bên dưới giữ nguyên môi trường, phiên bản và giới hạn của lần chạy.

| Phần đóng góp | Nội dung cần hoàn thiện |
|---|---|
| TV1 — Backend, DNS và triển khai | M1 bắt gói DNS/HTTPS, M2 so sánh phương án; phối hợp đo độ trễ, ACK và thời gian server |
| TV2 — Windows Agent | M3 đường vòng, M4 tài nguyên/độ trễ, M5 phục hồi, M6 bộ đếm và đồng hồ trên Windows |
| TV3 — Dashboard, Tray và tài liệu | Minh họa thao tác đầu/cuối của luồng, đối chiếu thông báo với kết quả API/Agent, tổng hợp hình/bảng vào báo cáo và demo |

Cả nhóm review kết luận. M1 chưa có packet capture hoàn chỉnh; M2 dưới đây là phân tích thiết kế; M3–M6 đã có một phần số liệu lab nhưng còn ca chưa đạt.

## M1. Sơ đồ luồng gói tin

Hai luồng cần trình bày là truy vấn DNS trên máy trẻ và đồng bộ chính sách/sự kiện với server:

```text
Trình duyệt → Windows stub resolver → DNS proxy loopback → rule/cache → upstream
Dashboard → HTTPS API → lưu chính sách → Agent tải và xác minh → Tray hiển thị
Agent → HTTPS gửi sự kiện/kết quả lệnh → server lưu và ACK → Dashboard cập nhật
```

DNS proxy xử lý truy vấn UDP/TCP cục bộ; adapter Windows đưa truy vấn về proxy và lưu cấu hình gốc để khôi phục. Truy vấn được trả lời theo rule/cache hoặc chuyển tới upstream. Dashboard làm việc với API, không kết nối trực tiếp vào Service trên máy trẻ.

**Cần bổ sung bằng chứng:** ảnh và tệp bắt gói cho UDP/TCP, IPv4/IPv6, cache hit/miss và timeout; ghi filter, cấu hình lab, bước thao tác và kết quả thực tế. TV1 chủ trì bắt gói/giải thích giao thức, TV2 đối chiếu proxy/adapter, TV3 ghi lại trạng thái giao diện ở cùng lượt chạy. Sơ đồ trên mô tả thiết kế, chưa thay cho packet capture.

## M2. So sánh phương án chặn

| Phương án | Phạm vi và độ chính xác | Với HTTPS | Chi phí hiện thực | Đường vòng/giới hạn | Hiệu năng cần đánh giá |
|---|---|---|---|---|---|
| File hosts | Ánh xạ tên máy; khó biểu diễn rule động theo lịch/danh mục | Không đọc URL/path hay nội dung mã hóa | Thấp cho danh sách nhỏ; cần quyền sửa và khôi phục file | Resolver riêng, IP trực tiếp, quyền admin | Tra cứu cục bộ; cần đo khi danh sách lớn |
| DNS proxy cục bộ | Lọc theo tên miền và ranh giới nhãn; dùng chung catalog/quy tắc | Chặn ở bước phân giải; không thấy đường dẫn trang | Vừa; cần cache, UDP/TCP và restore adapter | DoH/DoT/VPN, cache, kết nối đã mở | Đo độ trễ truy vấn và CPU/RAM; số liệu hiện có ở M4 |
| HTTP(S) proxy | Có thể xử lý yêu cầu HTTP; mức quan sát HTTPS tùy cấu hình tunnel/giải mã | Tunnel không tự cung cấp URL/path bên trong TLS; giải mã cần cơ chế tin cậy riêng | Cao hơn, nhất là khi phải tương thích nhiều ứng dụng | Ứng dụng không qua proxy, pinning và giao thức khác | Cần đo chi phí trung chuyển/xử lý lưu lượng |
| Windows Filtering Platform (WFP) | Lọc luồng/kết nối ở các lớp mạng Windows; lọc nội dung cần thêm cơ chế | Không tự giải mã TLS | Cao; cần thiết kế filter, quyền và kiểm thử Windows | Kết quả phụ thuộc lớp lọc và quyền quản trị | Cần đo trên tải thực tế và kiểm tra ảnh hưởng hệ thống |

OGK chọn DNS proxy vì phù hợp phạm vi lọc tên miền và SafeSearch của đồ án, đồng thời có thể ghép với rule, cache và khôi phục cấu hình Windows. Các ứng dụng chia sẻ một tên miền không thể được phân biệt bằng URL/path ở lớp DNS. Dự án chưa triển khai HTTP(S) interception hay WFP; bảng là cơ sở thiết kế, không phải kết quả benchmark bốn phương án. Các đường vòng đã thử được ghi riêng ở M3.

Tham khảo về phạm vi kỹ thuật: [giới hạn lọc DNS của AdGuard Home](https://github.com/AdguardTeam/AdGuardHome#comparison-limitations) và [Windows Filtering Platform của Microsoft](https://learn.microsoft.com/en-us/windows/win32/fwp/windows-filtering-platform-start-page).

## M3. Phân tích đường vòng

Đã chạy bằng **Child Standard** và **ogklab không nâng quyền** trong VM `OGK-TV2-Win11`; chỉ dùng miền Google/Cloudflare an toàn và app demo của dự án. Tái lập bằng `scripts/tv2_bypass_probes.py --role child|parent`. [Kết quả thô](evidence/TV2-bypass-2026-12-07.json) ghi từng outcome, không tuyên bố mọi đường vòng đều bị chặn.

| Ca | Bước thử | Actual | Đối phó / giới hạn |
|---|---|---|---|
| DNS thủ công | So sánh Google qua loopback và `10.0.2.3` | Loopback có alias forced, upstream không có: đi vòng được | Không sửa adapter vẫn tự gửi được UDP DNS; cần egress policy nếu yêu cầu chống vượt |
| DoH | POST DNS đến Cloudflare qua HTTPS xác minh CA/hostname | Resolver độc lập trả lời, không có alias forced | DNS proxy không thấy DNS trong HTTPS; chưa triển khai WFP/browser quản trị |
| DoT | TLS `1.1.1.1:853`, xác minh CA và hostname | Resolver độc lập trả lời | Cần egress policy cho DNS mã hóa; không nhận công chặn của mạng khác là OGK |
| IP trực tiếp | Kết nối IP Google từ upstream, giữ TLS SNI/hostname xác minh | `HTTP/1.1 200 OK` | Truy cập này không qua DNS proxy |
| Dừng service | Child chạy `sc stop OpenGuardKidsB05` | Bị từ chối, mã 5 | Service DACL/LocalSystem; admin vẫn có quyền quản trị |
| Sửa config | Mở đọc/ghi, không thay nội dung | `PermissionError` | State chỉ SYSTEM/Administrators có quyền |
| Giành cổng 53 | Child bind UDP bằng SO_REUSEADDR | Bị từ chối, Winsock 10013 | Listener Windows dùng SO_EXCLUSIVEADDRUSE |
| Kill helper | Kết thúc helper của chính Child | Supervisor tạo helper mới trong giới hạn 40s | Tiến trình/UI minh bạch; trong khoảng mất helper chuyển degraded, không đoán usage |
| Tài khoản khác | Chạy app demo trong phiên Parent | Còn chạy sau 4s, script tự dọn app của mình | App enforcement chỉ áp Child SID/session; đăng nhập tài khoản khác cần credential. DNS adapter có phạm vi toàn máy |

VPN/proxy, Safe Mode và USB boot chưa chạy, không suy diễn đã bị chặn. Chống admin/boot khác cần quản trị tài khoản và bảo mật khởi động. Không tự tắt bảo mật host để làm đẹp kết quả.

Google hướng dẫn CNAME đến `forcesafesearch.google.com` cho miền cần ép SafeSearch. Proxy còn phải cung cấp chuỗi địa chỉ hoàn chỉnh cho Windows stub; chỉ nhìn alias trong nslookup chưa đủ nghiệm thu browser. Phạm vi hiện tại là `www.google.com`, chưa bao phủ mọi miền quốc gia. [Google Search Help](https://support.google.com/websearch/answer/186669).

## M4. Đo hiệu năng

Đã hoàn tất các pha tài nguyên trước khi chiến dịch usage dài hạn bị hủy vì helper thay PID. Các số dưới đây thuộc executable SHA-256 `14bb0f3dbacab8087978e3476a4c1e5d85b4b4901337ca4a5931fb12eced5a2c`; không phải chứng nhận ổn định một giờ. [Mẫu thô và metadata](evidence/TV2-performance-2026-12-07.json), [policy/command](evidence/TV2-latency-2026-12-07.json).

| Phép đo | Cấu hình | n | Mean | p50 | p95 | Max |
|---|---|---:|---:|---:|---:|---:|
| Machine CPU | Agent tắt | 30 | 31,46% | 31,05% | 53,20% | 66,20% |
| Machine CPU | Agent chạy | 30 | 54,89% | 53,90% | 70,40% | 74,30% |
| Service + helper CPU, một core | Idle | 30 | 24,32% | 27,15% | 34,36% | 35,93% |
| Service + helper CPU, một core | Tải DNS | 30 | 43,87% | 43,69% | 56,20% | 57,75% |
| Service + helper RSS | Idle | 30 | 118,82 MiB | 118,80 MiB | 119,77 MiB | 119,79 MiB |
| Service + helper RSS | Tải DNS | 30 | 119,49 MiB | 119,38 MiB | 119,80 MiB | 119,81 MiB |
| DNS latency | Upstream trực tiếp | 30 | 2,682 ms | 1,939 ms | 3,822 ms | 18,714 ms |
| DNS latency | Proxy, cache đích SafeSearch | 30 | 29,076 ms | 6,740 ms | 35,666 ms | 619,805 ms |
| Parent API → policy applied | Lab reconcile 2s | 30 | 3,194 s | 3,037 s | 4,111 s | 4,605 s |
| Parent API → command ACK | Poll fallback 1s | 30 | 1,309 s | 1,185 s | 2,274 s | 3,251 s |

Công cụ: `psutil` CPU-time delta/working set, monotonic/perf_counter, DNSRecord và Parent HTTPS API thật. p50 là median; p95 dùng nearest rank `ceil(0.95*n)`. Tải DNS gửi 40 truy vấn mỗi mẫu qua 4 worker; mỗi mẫu chờ ít nhất 1s. Warm-up đợt này 175,44s, trong đó yêu cầu cùng service/helper và trạng thái ready liên tục 120s trước lấy mẫu. Không chạy build/pytest/browser cùng benchmark.

VM một vCPU/4GB, Windows báo build 26300, backend cùng VM. Machine CPU gồm Windows và backend, không được trừ hai mean để kết luận riêng overhead agent. RSS là tổng working set, không phải private bytes. DNS baseline hỏi upstream `10.0.2.3`, còn proxy trả đích forced từ cache, nên hai đường đi có câu trả lời khác nhau và không cô lập overhead forwarding thuần. CPU khá cao trên cấu hình này; cần đo lại trên máy Windows có CPU được hỗ trợ trước kết luận hiệu năng triển khai.

## M5. Khả năng chịu lỗi

| Ca | Expected | Actual đã quan sát | Dữ liệu / giới hạn |
|---|---|---|---|
| Agent service bị kết thúc | SCM phục hồi service/helper, giữ usage | **52,363s**, usage không giảm, helper cũ thoát | Khoảng degraded không được tính bù |
| API dừng trong vòng chính | Cache policy ký tiếp tục áp dụng | Offline, hash rule vẫn chặn demo đổi tên, nối lại khi backend chạy | Ca ngắn không thay cho phép đo 10 phút |
| NIC mất 10 phút | Giữ local policy, phục hồi upstream | Chưa đạt: cả hai campaign 08/12 dừng với Missing service telemetry trong pha mất NIC; watcher đã phục hồi NIC | API lab dùng loopback, tách khỏi mất NIC; bản WTS đã cài nhưng chưa giải quyết hết sự cố |
| API dừng 10 phút | Queue giữ sự kiện, ACK rồi xóa, không nhân bản | Chưa đạt: chiến dịch mở rộng đã thất bại | Đối chiếu UUID backlog local và server ở lượt chạy lại |
| Khởi động lại Windows | Autostart LocalSystem Session 0/helper đúng Child | Đã thấy sau cold boot phục hồi | Windows `/r` kẹt trước sign-in; ACPI không phản hồi, cần tắt/bật VM; không gọi là reboot tự động hoàn toàn đạt |

Sự cố VirtualBox xảy ra ở VM một vCPU trên host có Hyper-V/VBS. Checkpoint đã lưu trước reboot; giữ nguyên bảo mật host. Kết quả service autostart và sự cố nền tảng được ghi riêng.

## M6. Đồng bộ thời gian

`SystemClock.now_utc()` cung cấp UTC có timezone cho lịch/ngày/expiry; `monotonic()` đo duration trong một tiến trình. Counter chỉ cộng khoảng có telemetry mới, đúng Child, active, unlocked, awake, idle dưới ngưỡng policy (mặc định 300s). Mẫu cách quá 30s, wall-clock không khớp monotonic, rollback hay server-time suspect ngắt tính liên tục; không đoán usage qua restart/sleep.

SQLite lưu tổng giây nguyên và wall-clock high-water; ngày theo timezone policy. Khi đổi app chưa biết chính xác ranh giới, vẫn có machine usage nhưng không gán bừa cả khoảng cho một app. Restart chỉ tiếp tục từ mẫu mới; monotonic không so sánh xuyên reboot.

Heartbeat thường mỗi 60s đưa server-time qua HTTPS đã xác minh CA/hostname/SPKI. `ServerTimeGuard` ngoại suy mốc bằng monotonic, đánh dấu suspect khi lệch tuyệt đối trên 60s. Không bỏ rào rollback bằng mốc chưa xác thực. Khi đồng hồ được sửa đúng và mốc server mới phù hợp, counter có thể phục hồi sau forward jump thay vì kẹt high-water mãi.

Đã thực sự lùi UTC **3 giờ** trong VM: usage không tăng khi suspect, có event `CLOCK_SUSPECT`, sau đó khôi phục giờ và nối lại backend. Deadline grant giữ nguyên qua restart; replay không kéo dài miễn hạn. Usage event có UUID và khoảng giây không chồng lấn. Unit/integration bao phủ midnight, fake clock, expiry, replay và lost ACK.

Sai số usage một giờ chưa nghiệm thu: [campaign trước WTS](evidence/TV2-extended-before-wts-fix-2026-12-08.json) ghi cuối 577,315s elapsed/535s credited; [campaign WTS mới](evidence/TV2-extended-wts-failure-2026-12-08.json) ghi cuối 273,655s/264s. Cả hai có helper thay PID rồi dừng vì status telemetry quá cũ trong pha mất NIC, chưa tới pha mất API. Các lượt trước từng dừng ở warm-up hoặc sau khoảng 277s. Lượt chạy lại phải đủ 3600s, Child luôn unlocked, host gửi Shift mỗi 30s để duy trì điều kiện active-input xác định; ghi elapsed, credited, degraded, PID changes và sai số, không thay bằng test ngắn. Source sửa WTS có 278 tests đạt nhưng binary mới vẫn chưa đạt phép đo dài. Sleep/resume S3 trên phần cứng thật chưa nghiệm thu.

[Chẩn đoán clock/profile 08/12](evidence/TV2-clock-and-profile-findings-2026-12-08.md)
ghi 19 snapshot, nhiều helper replacement và UTC/QPC lệch đáng kể. Đối chứng
sau khi NIC bật/profiler dừng: host QPC/UTC 60,117s/60,116s; VM 60,148s/65,497s.
API UTC native ghi cùng hiện tượng. Chưa xác định tác nhân hoặc sole root cause,
chưa đổi thuật toán counter hay nới tiêu chí để lấy pass. NIC diagnostic
605,029s không là M5: API vốn đã offline và lượt đó không đo usage/UUID ACK.
