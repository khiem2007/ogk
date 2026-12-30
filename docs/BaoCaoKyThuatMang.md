# PHỤ LỤC KỸ THUẬT HỆ THỐNG VÀ MẠNG (M1–M6)

[F2 - DNS loopback](evidence/F2-loopback-2026-12-28.json) | [Hướng dẫn thực nghiệm M1–M6](guides/HuongDanThucNghiemM1-M6.md)
## Dự án OpenGuard Kids (OGK) — Ứng dụng hỗ trợ quản lý việc sử dụng máy tính của trẻ em

- **Nguồn yêu cầu chính thức:** [DoAn_UD_QL_SD_PC_TreEm.pdf](DoAn_UD_QL_SD_PC_TreEm.pdf) — Mục 6 (*Hạng mục đào sâu bắt buộc: kỹ thuật hệ thống và mạng*, trang 10), Mục 5 F1 (*sai số bộ đếm ≤ ±30 giây/giờ*, trang 6) và Mục 8 (*Sản phẩm phải nộp*, trang 11).
- **Đầu ra nộp bài:** `docs/BaoCaoKyThuatMang.pdf` (xuất từ tài liệu Markdown này qua `scripts/export_m1_m6_pdf.py`).
- **Quy trình thu thập số đo bổ sung:** [HuongDanThucNghiemM1-M6.md](guides/HuongDanThucNghiemM1-M6.md).
- **Nguyên tắc báo cáo trung thực:** Phân biệt rõ ràng giữa *(i) phân tích kiến trúc/thiết kế*, *(ii) kết quả kiểm thử tự động*, *(iii) số đo thực tế đã thu thập trên lab/VM/máy thật* và *(iv) các hạng mục thực nghiệm bổ sung chưa chạy*. Tuyệt đối không suy diễn, ngoại suy hoặc điền số đo giả cho các ca chưa chạy.

### Bảng tổng hợp hiện trạng nghiệm thu M1–M6

| Mục | Nội dung yêu cầu | Hiện trạng dữ liệu | Hạng mục đã có | Phần cần chạy bổ sung trên lab |
|---|---|---|---|---|
| **M1** | Sơ đồ luồng gói tin DNS + ảnh bắt gói Wireshark/tcpdump | ⚠️ Hoàn thiện sơ đồ & live test; chờ file Wireshark | Sơ đồ luồng đầy đủ (UDP/TCP, IPv4/IPv6, cache, SafeSearch, `child_session_only`), **320/320 Python tests PASS** (gồm bộ test DNS 100%/50 miền, 0 FP/20 miền giáo dục), live DNS 3/3 pha (14/12), live 10/10 nhóm tính năng (22/12), ảnh Edge SafeSearch (07/12) | Bắt gói Wireshark trên loopback khi trình duyệt mở miền bị chặn cứng (`example.com`), lưu ảnh & `.pcapng` vào `docs/evidence/M1/` |
| **M2** | Bảng so sánh 4 phương án chặn theo 5 tiêu chí + lý do chọn | ✅ Đủ nội dung | Bảng so sánh đầy đủ `hosts`, `DNS proxy`, `HTTP(S) proxy`, `WFP` theo 5 tiêu chí + lập luận chọn DNS proxy gắn với NT1–NT6 | Không cần đo lại 4 phương án |
| **M3** | Phân tích đường vòng (≥ 7 kỹ thuật) có kết quả thật & đối phó | ⚠️ Đã có 9 probe thực tế (07/12); cần chuẩn hóa/bổ sung | 9 probe trong [TV2-bypass-2026-12-07.json](evidence/TV2-bypass-2026-12-07.json): DNS trực tiếp, DoH, DoT, IP trực tiếp, `sc stop`, sửa config, giành cổng 53, kill helper, tài khoản khác | Bổ sung ca kiểm tra quyền đổi DNS adapter Windows dưới tài khoản Child; VPN lab (nếu có quyền quản trị) |
| **M4** | Đo hiệu năng CPU/RAM, DNS p50/p95, độ trễ policy (≥ 30 mẫu) | ⚠️ Đã có 10 bộ × 30 mẫu (07/12); bổ sung nút Lưu Dashboard | 30 mẫu CPU/RAM/DNS ([TV2-performance-2026-12-07.json](evidence/TV2-performance-2026-12-07.json)), 30 mẫu API → policy/command + native lock ([TV2-latency-2026-12-07.json](evidence/TV2-latency-2026-12-07.json)) | Đo bổ sung ≥ 30 mẫu từ nút **Lưu** trên Dashboard đến khi Agent áp dụng đúng version trên bản build mới |
| **M5** | Khả năng chịu lỗi 3 kịch bản: mất mạng, API dừng, kill agent | ⚠️ Hoàn tất 1/3 ca (kill service); 2 ca outage chưa chốt | Kill service phục hồi **52,363 s**, usage không giảm ([TV2-handoff-2026-12-07.md](evidence/TV2-handoff-2026-12-07.md)); thử ngắn offline giữ luật chặn app | Chạy lượt đo API dừng + đối chiếu UUID backlog (`ogk_lab_observer.py verify`) và lượt đo mất mạng tách biệt |
| **M6 & F1** | Đồng bộ thời gian, chống chỉnh giờ + sai số 1 giờ (≤ ±30 s) | ⚠️ Xong chống chỉnh giờ; chờ lượt đo liên tục 1 giờ | Monotonic + `ServerTimeGuard` (> 60 s), thực nghiệm lùi UTC 3 giờ phát `CLOCK_SUSPECT` (07/12), chẩn đoán UTC/QPC (08/12) | Đo liên tục 60 phút (3.600 s) trên Windows cấu hình chuẩn đối chiếu đồng hồ bấm tay (F1) + kiểm tra khóa/idle/S3 |

---

## M1. Sơ đồ luồng gói tin DNS và kiểm chứng lọc web

### 1.1. Kiến trúc và đường đi đầy đủ của gói tin DNS

Trong OpenGuard Kids, cơ chế lọc tên miền hoạt động hoàn toàn ở user-mode thông qua **OGK Loopback DNS Proxy** (`agent/dns/proxy.py`, điều phối vòng đời bởi `agent/windows/dns_lifecycle.py`) lắng nghe đồng thời trên **IPv4 `127.0.0.1:53`** và **IPv6 `[::1]:53`** cho cả **UDP và TCP**. Khi bật DNS proxy, `agent/windows/dns_driver.py` sao lưu cấu hình DHCP/Static gốc (IPv4 & IPv6) của adapter mạng theo GUID vào `%ProgramData%\OpenGuardKidsB05\dns-backups\`, kiểm tra sức khỏe 2 listener (4 luồng phục vụ UDP/TCP cho v4/v6) rồi mới trỏ DNS adapter về loopback. Socket lắng nghe trên Windows đặt cờ `SO_EXCLUSIVEADDRUSE` để ngăn tiến trình khác của người dùng chuẩn giành cổng 53 bằng `SO_REUSEADDR`.

Từ bản cải tiến ngày 14–15/12/2026 (`child_session_only = True` mặc định trong `agent/windows/dns_lifecycle.py`), Service kiểm tra phiên console hoạt động (`WTS`) để chỉ kích hoạt luật lọc và SafeSearch khi phiên thuộc tài khoản **Child** (kể cả khi trẻ bấm `Win+L` hoặc tắt Tray/helper để tránh lách luật). Khi phụ huynh chuyển sang tài khoản **Parent**, proxy tự động chuyển sang chế độ chuyển tiếp thuần (bypass lọc) và thực thi `ipconfig /flushdns` trên luồng nền mỗi khi chuyển đổi phiên `Parent ↔ Child` hoặc khi `policy_version` thay đổi.

```mermaid
flowchart TD
    A["Trình duyệt của trẻ (Edge/Chrome/Firefox, dùng DNS hệ thống)"] -->|"Gọi getaddrinfo() cho tên miền"| B["Windows Stub Resolver & DNS Client Cache (Dnscache)"]
    B -->|"Cache miss: gửi truy vấn DNS UDP/TCP tới 127.0.0.1:53 hoặc [::1]:53"| C["OGK Loopback DNS Proxy (LocalSystem, SO_EXCLUSIVEADDRUSE)"]
    C --> D{"Gói tin hợp lệ?<br/>(QR=0, 1 question, parse OK)"}
    D -->|"Không"| E["Trả RCODE=1 (FORMERR)"]
    D -->|"Có"| F{"Phiên Child đang hoạt động?<br/>(child_session_only)"}
    F -->|"Không (Parent dùng máy / chưa có policy)"| M["Kiểm tra DNSResponseCache<br/>(LRU ≤ 512 mục, TTL ≤ 300s)"]
    F -->|"Có"| G{"Chuẩn hóa IDNA / lowercase /<br/>bỏ dấu chấm cuối hợp lệ?"}
    G -->|"Lỗi ký tự/nhãn"| H["Trả RCODE=5 (REFUSED)"]
    G -->|"Hợp lệ"| I["DomainRuleEvaluator tra cứu theo thứ tự ưu tiên:<br/>1. Protected Allowlist NT6 (khóa cứng)<br/>2. Hard Block → 3. Explicit Allow<br/>4. Category Rules (215 miền, 6 nhóm + restricted_schedule)<br/>5. Chế độ blocklist / allowlist"]
    I -->|"BỊ CHẶN (allowed = False)"| J["Đẩy domain vào hàng đợi domain_notices<br/>(non-blocking, chống trễ DNS) → Tray hiển thị lý do NT4"]
    J --> K["Trả ngay gói phản hồi RCODE=3 (NXDOMAIN, RA=1)<br/>cùng Transaction ID & cặp cổng đảo chiều"]
    I -->|"ĐƯỢC PHÉP + www.google.com<br/>+ SafeSearch bật"| L["Tạo bản ghi CNAME → forcesafesearch.google.com.<br/>+ truy vấn đệ quy A/AAAA đích qua cache/upstream<br/>(không fallback Google thường; lỗi trả SERVFAIL)"]
    I -->|"ĐƯỢC PHÉP (miền thường)"| M
    M -->|"Cache HIT (chưa hết TTL)"| N["Gắn lại Transaction ID, giảm TTL theo thời gian lưu<br/>→ Trả phản hồi ngay về Stub Resolver"]
    M -->|"Cache MISS"| O["Chuyển tiếp tới Upstream IP unicast phi-loopback<br/>(timeout 2,0s; giữ giao thức UDP hoặc TCP)"]
    O --> P{"UDP có cờ TC=1<br/>(bị cắt ngắn)?"}
    P -->|"Có"| Q["Tự động gửi lại truy vấn qua TCP tới Upstream"]
    P -->|"Không"| R{"Upstream phản hồi hợp lệ<br/>& khớp Transaction ID?"}
    Q --> R
    R -->|"Lỗi mạng / Timeout / Sai ID"| S["Trả RCODE=2 (SERVFAIL)"]
    R -->|"NOERROR + có Answer RR"| T["Lưu vào DNSResponseCache (TTL = min(300s, min_RR_TTL))<br/>→ Trả phản hồi về Windows Stub Resolver → Trình duyệt"]
```

### 1.2. Phân tách các tình huống vận hành tầng giao vận & mạng

- **UDP vs TCP:** Mặc định Windows stub resolver gửi truy vấn qua UDP cổng 53. Proxy phục vụ song song `_UDPServer` và `_TCPServer`. Khi truy vấn UDP nhận phản hồi từ upstream có bit `TC = 1` (Truncated — thường gặp với gói DNSSEC hoặc danh sách bản ghi lớn), `DNSProxy._forward()` tự động mở kết nối TCP gửi lại truy vấn tới upstream mà không để gói bị cắt hỏng.
- **IPv4 vs IPv6:** `DNSLifecycle` khởi tạo hai `DNSProxyServer` riêng cho `127.0.0.1:53` (IPv4) và `::1:53` (IPv6) để đáp ứng adapter bật song ngăn xếp (dual-stack). Việc chỉ chặn IPv4 mà bỏ sót DNS IPv6 sẽ khiến Windows ưu tiên phân giải qua DNS IPv6 của router và đi vòng bộ lọc.
- **Cache Hit vs Cache Miss:** `DNSResponseCache` khóa theo cặp `(protocol, query_without_txid)`, giới hạn 512 mục theo LRU và trần TTL 300 giây, chỉ lưu bản ghi `NOERROR` có câu trả lời hợp lệ. Khi cache hit, proxy sao chép Transaction ID mới và trừ `elapsed` vào từng TTL trước khi trả lời. Khi `policy_version` tăng hoặc phiên chuyển `Parent ↔ Child`, `DNSLifecycle.refresh_policy()` gọi `ipconfig /flushdns` để xóa bộ đệm Windows stub resolver.
- **Timeout và Upstream lỗi:** Mọi ngoại lệ mạng (`socket.timeout` sau 2,0s, `OSError`, `DNSError`) đều trả `RCODE=2 (SERVFAIL)` và ghi log mức warning không chứa tên miền nhạy cảm. Upstream bị ràng buộc tuyệt đối phải là địa chỉ IP unicast phi-loopback (từ chối `127.0.0.0/8`, `::1`, `0.0.0.0`, multicast) để loại trừ vòng lặp tự gọi chính mình.
- **Chuỗi phản hồi SafeSearch cho Windows Stub Resolver:** Google khuyến nghị ánh xạ `www.google.com` sang CNAME `forcesafesearch.google.com` ([Google Search Help](https://support.google.com/websearch/answer/186669)). Trong kiểm nghiệm Windows ngày 07/12, phản hồi chỉ chứa bản ghi `CNAME` đủ cho `nslookup` hiển thị alias nhưng khiến Edge báo `NXDOMAIN` ở tầng `getaddrinfo()`. Do đó `DNSProxy._safesearch_reply()` bổ sung bước phân giải đệ quy bản ghi `A`/`AAAA` đích của `forcesafesearch.google.com` vào cùng gói phản hồi, không fallback sang Google thường nếu truy vấn đích thất bại. Phạm vi SafeSearch hiện tại bao phủ `www.google.com` (chưa bao phủ toàn bộ tên miền Google theo từng quốc gia).

### 1.3. Bằng chứng đã kiểm chứng và thực nghiệm Wireshark bổ sung

**Bằng chứng đã đạt trong mã nguồn và kiểm thử lab:**
1. **Kiểm thử tự động A10 & hồi quy nhánh `khoa` (24/12/2026 — 320/320 Python tests PASS):** Đạt **100%** (≥ yêu cầu 95%) trên tập 50 tên miền kiểm thử an toàn và **0 dương tính giả** trên 20 tên miền giáo dục; bộ phân loại dùng chung tại `contracts/data/domain_catalog.json` gồm **215 tên miền** thuộc 6 nhóm nội dung và **6 miền miễn chặn bảo vệ NT6** (`tongdai111.vn`, cổng giáo dục, dịch vụ khẩn cấp). Xem thêm [E2E-fixes-2026-12-15.md](evidence/E2E-fixes-2026-12-15.md) và [TV3-progress-and-bugfix-report-2026-12-22.md](evidence/TV3-progress-and-bugfix-report-2026-12-22.md).
2. **Kiểm chứng SafeSearch trên trình duyệt Microsoft Edge (07/12/2026):** Ảnh chụp [TV2-SafeSearch-Edge-2026-12-07.png](evidence/TV2-SafeSearch-Edge-2026-12-07.png) (SHA-256 `5ea0036a60f5a0ff220fcd1f55435d96739ba0cb0c5499c601ffb65387c2173d`) ghi nhận trang cài đặt Google hiển thị **Filtering on** có biểu tượng khóa, không đăng nhập tài khoản Google và không bỏ qua cảnh báo chứng chỉ TLS.
3. **Kiểm chứng Live DNS Proxy 3/3 pha trên Windows 11 x64 (14–15/12/2026):** Trên máy thật dùng upstream thật (`10.128.128.128`), pha Parent phân giải bình thường (`facebook.com` → `57.145.10.1`); pha Child chặn cứng `facebook.com` và `blocked.example.test` về `NXDOMAIN`, ép `www.google.com` về SafeSearch (`216.239.38.120`), vẫn cho phép `tongdai111.vn` (`103.194.188.32`); quay về Parent truy cập thông trở lại ngay lập tức.

**Phần thực nghiệm bắt gói Wireshark trên Loopback (Trạng thái: Chưa chạy — chờ hoàn tất theo [HUONG_DAN_THUC_NGHIEM_M1_M6.md](guides/HuongDanThucNghiemM1-M6.md)):**

- **Môi trường dự kiến:** Wireshark + Npcap Loopback Adapter; bộ lọc hiển thị `dns.qry.name == "example.com"` (lọc cả Query và Response; phân biệt rõ miền thử `example.com` với `sub.blocked.example.test` trong unit test).
- **Bộ tệp bằng chứng cần lưu tại `docs/evidence/M1/`:**
  - `docs/evidence/M1/01-dashboard-block.png` — cấu hình luật chặn cứng `example.com` trên Dashboard và xác nhận `applied_policy_version` khớp.
  - `docs/evidence/M1/02-dns-query-response.png` — ảnh Wireshark hiển thị cặp gói Query & Response có cùng Transaction ID, đảo chiều cổng nguồn/đích và mở rộng `Flags → Reply code: No such name (3)` (`NXDOMAIN`).
  - `docs/evidence/M1/03-browser-blocked.png` — kết quả trình duyệt bị chặn kèm thông báo giải thích NT4 trên Tray.
  - `docs/evidence/M1/dns-block.pcapng` — tệp gói tin đã lọc qua *Export Specified Packets* và kiểm tra không chứa lưu lượng cá nhân.

| Trường phân tích gói tin | Đối chứng trước khi chặn | Sau khi áp luật chặn cứng (`hard_block`) |
|---|---|---|
| Miền, loại truy vấn (`A`/`AAAA`), giao thức (`UDP`/`TCP`) | *(Chờ bắt gói lab)* | *(Chờ bắt gói lab)* |
| IP và cổng nguồn → đích | *(Chờ bắt gói lab)* | *(Chờ bắt gói lab)* |
| Số khung hỏi / trả lời, Transaction ID | *(Chờ bắt gói lab)* | *(Chờ bắt gói lab)* |
| Thời điểm gói hỏi / gói trả lời | *(Chờ bắt gói lab)* | *(Chờ bắt gói lab)* |
| Mã phản hồi (`RCODE`) và độ trễ DNS (ms) | *(Chờ bắt gói lab — kỳ vọng `0 / NOERROR`)* | *(Chờ bắt gói lab — kỳ vọng `3 / NXDOMAIN`)* |
| Kết quả quan sát trên trình duyệt | *(Chờ kiểm chứng lab)* | *(Chờ kiểm chứng lab)* |

> *Ghi chú phương pháp:* Độ trễ DNS (ms) = `(thời điểm phản hồi − thời điểm truy vấn) × 1.000`. Một bản bắt gói riêng trên giao diện loopback xác nhận proxy phản hồi `NXDOMAIN` cục bộ, nhưng để chứng minh tuyệt đối proxy không chuyển tiếp ra ngoài cần kết hợp bắt đồng thời trên card mạng vật lý hoặc kiểm tra bằng chứng unit test không gọi upstream khi `decision.allowed == False`.

---

## M2. So sánh các phương án chặn website và lý do lựa chọn

*Lưu ý phân biệt:* Bảng dưới đây là **phân tích kiến trúc và đánh đổi thiết kế** dựa trên cơ chế hoạt động của hệ điều hành Windows và các giao thức mạng; các chỉ số thực nghiệm của phương án được chọn nằm ở mục **M3** và **M4**.

### 2.1. Bảng so sánh 4 phương án chặn theo 5 tiêu chí bắt buộc

| Tiêu chí | 1. Tệp `hosts` (`System32\drivers\etc\hosts`) | 2. DNS Proxy cục bộ (`127.0.0.1:53`) — **Phương án chính của OGK** | 3. Proxy HTTP(S) cục bộ | 4. Bộ lọc tầng nhân Windows Filtering Platform (WFP) |
|---|---|---|---|---|
| **1. Độ chính xác** | **Thấp.** Chỉ khớp tĩnh từng tên miền đầy đủ; không hỗ trợ wildcard subdomain (`*.example.com`), không hỗ trợ lịch khung giờ động, không phân biệt theo phiên người dùng `Parent`/`Child`, không tự hỗ trợ SafeSearch CNAME linh hoạt. | **Trung bình – Cao (ở mức tên miền).** Hỗ trợ khớp chuẩn IDNA, nhãn tên miền + toàn bộ tên miền con, 6 nhóm phân loại (215 miền), Protected Allowlist NT6, lịch `restricted_schedule`, SafeSearch CNAME+A/AAAA và tách theo phiên `child_session_only`. Không nhìn thấy đường dẫn URL (`/path`, query string) và không đo thời gian ở lại trên trang. | **Cao nhất (tới mức URL/path).** Với HTTP thấy toàn bộ URL/header. Với HTTPS chỉ thấy `CONNECT host:port` trừ khi giải mã TLS (MITM) — lúc đó mới lọc được theo đường dẫn cụ thể. | **Cao (tầng IP/Port/Process/ALE).** Lọc chính xác theo PID/SID tiến trình, địa chỉ IP, cổng (kể cả chặn cổng 53/853 ra ngoài, chặn IP trực tiếp), kết hợp phân tích gói sâu nếu cài callout driver; tuy nhiên lọc theo tên miền vẫn cần ghép DNS/SNI. |
| **2. Khả năng chặn HTTPS** | **Có (mức tên miền).** Ngăn phân giải tên miền thành IP trước khi trình duyệt tạo kết nối TCP/TLS; không cần giải mã HTTPS. | **Có (mức tên miền).** Chặn ngay bước phân giải DNS trước khi TLS handshake diễn ra mà **không cần cài Root CA tự ký hay giải mã lưu lượng mã hóa**. Không tuyên bố nhìn thấy URL/path bên trong HTTPS. | **Hạn chế nếu không MITM.** Chặn theo host trong `HTTP CONNECT` được nhưng gặp khó với ứng dụng không tôn trọng system proxy. Muốn lọc path HTTPS buộc phải giải mã TLS (cài Root CA) — vi phạm nguyên tắc tối thiểu dữ liệu NT2 và làm gãy certificate pinning của nhiều ứng dụng. | **Có (mức IP/SNI/cổng).** Chặn kết nối tới IP/cổng đích hoặc trích xuất TLS ClientHello SNI ở callout driver mà không cần giải mã nội dung; gặp giới hạn khi Encrypted Client Hello (ECH) phổ biến. |
| **3. Chi phí hiện thực & bảo trì** | **Rất thấp.** Chỉ cần ghi tệp văn bản quyền Admin. Tuy nhiên quản lý danh sách lớn (> 200 miền + hàng nghìn subdomain) dễ xung đột, chậm `Dnscache` và dễ để lại rác nếu gỡ không sạch. | **Thấp – Trung bình (phù hợp đồ án 6 tuần).** Triển khai thuần Python user-mode trong Windows Service (`dnslib` + `socketserver` UDP/TCP IPv4/IPv6), tích hợp trực tiếp `DomainPolicy` ký số Ed25519 và giao dịch backup/restore DNS theo GUID. Không cần biên dịch C/C++ hay ký driver nhân hệ điều hành. | **Trung bình – Cao.** Cần xử lý đầy đủ HTTP/1.1, HTTP/2, WebSocket, `CONNECT` tunneling, tương thích cấu hình WinINET/WinHTTP/trình duyệt và quản lý chứng chỉ cục bộ nếu inspect TLS; dễ gây lỗi tương thích với ứng dụng cập nhật hệ thống/ngân hàng. | **Rất cao.** Viết callout driver tầng kernel (C/C++, WDK) đòi hỏi chứng chỉ ký mã **EV Code Signing + WHQL/Attestation của Microsoft** để nạp trên Windows 10/11 bật Secure Boot; lỗi nhỏ trong kernel gây màn hình xanh (BSOD), vượt xa chi phí một đồ án môn học. |
| **4. Khả năng bị vượt (Bypass)** | **Rất dễ bị vượt.** Dùng subdomain khác là qua mặt ngay; cũng bị vượt bởi DoH, DoT, VPN, IP trực tiếp, hoặc phần mềm tự truy vấn DNS ngoài. | **Trung bình (mức user-mode).** Chặn được đổi tên miền con và giành cổng 53 (`SO_EXCLUSIVEADDRUSE`), tài khoản Child không sửa được dịch vụ/ACL; **nhưng vẫn bị vượt** bởi truy vấn UDP DNS trực tiếp tới IP ngoài, DoH, DoT, VPN/proxy và truy cập IP trực tiếp (đã kiểm chứng rõ ở M3). | **Trung bình.** Nhiều ứng dụng (game, công cụ dòng lệnh, trình duyệt cấu hình proxy riêng hoặc dùng QUIC/HTTP3 qua UDP/443) bỏ qua cài đặt System Proxy nếu không kết hợp tường lửa chặn kết nối trực tiếp. | **Khó bị vượt nhất (trong user-mode).** Có thể khóa chặt lưu lượng đi ra ngoài trên cổng 53/UDP, 853/TCP, chặn danh sách IP DoH/VPN theo đúng SID trẻ. Vẫn không chống được tài khoản Administrator, Safe Mode hoặc boot từ USB. |
| **5. Ảnh hưởng hiệu năng** | **Gần như bằng 0** khi danh sách nhỏ; suy giảm nếu tệp `hosts` phình to hàng chục nghìn dòng khiến dịch vụ `Dnscache` tải nặng. | **Thấp (chỉ tác động bước phân giải DNS).** Lưu lượng dữ liệu TCP/TLS (video, tải tệp, học trực tuyến) đi thẳng trực tiếp qua card mạng, không đi qua proxy. Cache LRU 512 mục giúp giảm truy vấn lặp lại; chỉ chịu độ trễ vài ms khi cache miss. | **Trung bình – Cao.** Toàn bộ lưu lượng HTTP/HTTPS phải đi qua tiến trình proxy user-mode (copy buffer, phân tích giao thức, tái mã hóa nếu MITM), làm tăng tiêu thụ CPU/RAM và độ trễ băng thông khi xem video học tập. | **Rất thấp khi tối ưu tốt** (xử lý ngay trong ngăn xếp TCP/IP kernel), nhưng tốn chi phí chuyển ngữ cảnh (kernel ↔ user) nếu cần gọi lên user-mode kiểm tra chính sách phức tạp. |

### 2.2. Lý do chọn DNS Proxy cục bộ làm phương án chính

Nhóm lựa chọn **DNS Proxy cục bộ (`127.0.0.1:53` & `[::1]:53`)** kết hợp cơ chế **quản lý tiến trình theo SID/SHA-256** làm giải pháp chính dựa trên 4 lý do kỹ thuật và đạo đức thiết kế:

1. **Nhất quán tuyệt đối với triết lý minh bạch NT1–NT6 và khung pháp lý (Nghị định 13/2023/NĐ-CP):** Đề bài cấm thu thập URL đầy đủ và nội dung duyệt web (NT2). Một proxy HTTP(S) giải mã TLS (MITM) sẽ tạo ra bề mặt rủi ro quyền riêng tư rất lớn (có thể đọc mật khẩu, tin nhắn web, tài liệu học tập) và làm hỏng cơ chế kiểm chứng chứng chỉ của trình duyệt. DNS Proxy chỉ quan sát đúng tên miền cần phân giải, chặn trước khi thiết lập TLS và không giải mã bất kỳ gói tin mã hóa nào.
2. **Đáp ứng trọn vẹn đặc tả F2 mà tệp `hosts` không làm được:** Hỗ trợ chặn tên miền kèm toàn bộ subdomain, 6 nhóm phân loại (215 miền), Protected Allowlist NT6 bất biến, khung giờ `restricted_schedule`, cưỡng chế SafeSearch trả đầy đủ chuỗi `CNAME + A/AAAA`, và lọc chọn lọc theo phiên `child_session_only` để không cản trở phụ huynh trên cùng máy.
3. **Khả thi, an toàn và ổn định trong phạm vi đồ án 6 tuần:** Triển khai hoàn toàn ở user-mode trong Windows Service LocalSystem, không đòi hỏi chứng chỉ ký kernel driver EV/WHQL như WFP, không có nguy cơ gây BSOD, và có giao dịch sao lưu/khôi phục adapter DNS tự động theo GUID (DHCP/Static, IPv4/IPv6) khi lỗi hoặc gỡ cài đặt.
4. **Chi phí hiệu năng phù hợp máy gia đình:** Vì không nằm trên đường truyền dữ liệu (data path) của luồng HTTP/HTTPS/WebRTC, các hoạt động học trực tuyến (Zoom, Meet, video bài giảng) không bị thắt cổ chai băng thông qua proxy. Nhóm thừa nhận trung thực các đường vòng cố hữu của tầng DNS (DoH, DoT, VPN, IP trực tiếp, truy vấn DNS trực tiếp) tại mục **M3** và ghi nhận WFP / quy tắc tường lửa egress là hướng mở rộng cho giai đoạn sau MVP.

---

## M3. Phân tích đường vòng (Bypass Analysis)

### 3.1. Bối cảnh và phương pháp kiểm thử thực tế

Các phép thử đường vòng cốt lõi được chạy ngày **07/12/2026** trên máy ảo `OGK-TV2-Win11` (Windows 11 Enterprise Evaluation) với tài khoản **Child (Standard User)** và tài khoản **ogklab (không nâng quyền)** bằng công cụ tái lập `scripts/tv2_bypass_probes.py --role child|parent`. Toàn bộ phép thử chỉ dùng tên miền công khai an toàn (Google, Cloudflare) và tệp demo `OGKDemo` của dự án; tuyệt đối không dùng tên miền độc hại/người lớn và không tắt xác minh TLS. Dữ liệu thô lưu tại [TV2-bypass-2026-12-07.json](evidence/TV2-bypass-2026-12-07.json).

### 3.2. Ma trận phân tích đầy đủ các kỹ thuật vượt rào

Đề bài yêu cầu tối thiểu **7 kỹ thuật** trong danh sách 9 kỹ thuật phổ biến. Dưới đây là tổng hợp **toàn bộ 9 nhóm kỹ thuật** (gồm **6 nhóm / 9 phép thử độc lập đã chạy thực tế** ngày 07/12 và **3 nhóm ngoài phạm vi / chưa có lab được cấp phép** ghi rõ lý do chấp nhận rủi ro), phân biệt rõ ca nào do **hệ điều hành (OS)** chặn và ca nào do **OGK** xử lý:

| # | Kỹ thuật vượt rào | Điều kiện & thao tác thử nghiệm | Kết quả thực tế quan sát được | Cơ chế đối phó (OS vs OGK) & giới hạn / lý do chấp nhận rủi ro | Tệp bằng chứng |
|---|---|---|---|---|---|
| 1 | **Đổi DNS thủ công / Gửi truy vấn DNS trực tiếp** | *(a) Đã chạy 07/12:* Child gửi truy vấn UDP DNS trực tiếp tới `10.0.2.3:53` so với loopback `127.0.0.1:53` cho `www.google.com`.<br/>*(b) Cần bổ sung:* Child mở *Settings → Network & Internet → DNS server assignment* để thử đổi DNS adapter. | *(a)* Loopback trả `local_forced_alias = true`, truy vấn thẳng `10.0.2.3` trả `external_forced_alias = false` → **Đi vòng được** khi tự gửi gói UDP ra ngoài mà không đổi cấu hình adapter.<br/>*(b)* Quyền sửa adapter trên GUI: **chưa chụp bằng chứng bổ sung** (kỳ vọng OS/UAC yêu cầu quyền Admin). | **OS:** Tài khoản Standard User không có quyền đổi DNS của network adapter (UAC chặn).<br/>**Giới hạn OGK:** DNS proxy user-mode không chặn được gói UDP cổng 53 gửi trực tiếp ra IP ngoài. Cần luật tường lửa egress (Windows Firewall/WFP chặn outbound UDP/TCP 53 trừ tiến trình Service) nếu muốn đóng triệt để đường vòng này. | [TV2-bypass-2026-12-07.json](evidence/TV2-bypass-2026-12-07.json) (`manual_dns_query`); bổ sung `docs/evidence/M3/` |
| 2 | **DNS-over-HTTPS (DoH)** | Child dùng `httpx` gửi truy vấn DNS wire-format tới điểm cuối Cloudflare DoH qua HTTPS (xác minh đầy đủ CA + hostname). | Resolver độc lập trả lời `rcode = 0`, `forced_alias = false` → **Đi vòng được** ở tầng DNS thuần (khi không áp chính sách trình duyệt). | **OGK:** (a) Catalog 215 miền đưa sẵn **5 điểm cuối DoH phổ biến** để chặn phân giải tên miền điểm cuối; (b) Từ bản cập nhật 22/12 (`84daf29`), bộ cài Windows (`install_agent.ps1 -DisableBrowserDoh` / `quick_install_agent.ps1` bật mặc định) áp **chính sách trình duyệt có hoàn nguyên** (`DnsOverHttpsMode = off` cho Chrome/Edge, sao lưu vào `doh-policy-backup.json` và khôi phục hoàn nguyên khi gỡ trong `uninstall_agent.ps1`).<br/>**Giới hạn:** Các client tự gửi HTTPS DoH trực tiếp bằng IP cứng (bootstrap IP) ngoài Chrome/Edge vẫn không đi qua DNS proxy nếu chưa có tường lửa egress/WFP. | [TV2-bypass-2026-12-07.json](evidence/TV2-bypass-2026-12-07.json) (`dns_over_https`), [TV3 report 22/12](evidence/TV3-progress-and-bugfix-report-2026-12-22.md) |
| 3 | **DNS-over-TLS (DoT)** | Child mở kết nối TLS trực tiếp tới `1.1.1.1:853` (xác minh `certifi` CA và hostname) rồi gửi truy vấn DNS qua TLS. | Resolver độc lập trả lời `rcode = 0`, `forced_alias = false` → **Đi vòng được**. | **Giới hạn OGK:** Tầng DNS proxy không kiểm soát kết nối TCP cổng 853 đi ra ngoài.<br/>**Hướng đối phó:** Chặn outbound TCP cổng 853 bằng Windows Firewall / router gia đình. Không tự nhận công chặn của hạ tầng mạng bên ngoài là tính năng của OGK. | [TV2-bypass-2026-12-07.json](evidence/TV2-bypass-2026-12-07.json) (`dns_over_tls`) |
| 4 | **Truy cập trực tiếp bằng địa chỉ IP** | Child lấy IP của máy chủ Google từ upstream rồi kết nối HTTPS trực tiếp tới địa chỉ IP đó (giữ nguyên SNI & xác minh hostname TLS). | Máy chủ phản hồi `HTTP/1.1 200 OK` (`direct_ip_tls_reachable`) → **Đi vòng được**. | **Giới hạn cố hữu của lọc DNS:** Kết nối bằng IP thuần không phát sinh truy vấn DNS. Giảm thiểu chỉ khả thi khi triển khai lọc tầng IP/SNI (WFP hoặc tường lửa mạng). Rủi ro được chấp nhận trong phạm vi học sinh tiểu học 6–11 tuổi và tài liệu hóa rõ cho phụ huynh. | [TV2-bypass-2026-12-07.json](evidence/TV2-bypass-2026-12-07.json) (`direct_ip_with_validated_tls`) |
| 5 | **Kết thúc tiến trình / Dừng dịch vụ / Phá hoại cục bộ** | Child thực hiện 4 thao tác tấn công cục bộ:<br/>(5a) `sc stop OpenGuardKidsB05`<br/>(5b) Mở ghi tệp cấu hình trong `%ProgramData%\OpenGuardKidsB05`<br/>(5c) Bind UDP `:53` bằng `SO_REUSEADDR`<br/>(5d) Kill tiến trình Helper/Tray trong chính phiên Child. | (5a) **Bị từ chối** (`exit_code = 5`, Access Denied).<br/>(5b) **Bị từ chối** (`PermissionError`).<br/>(5c) **Bị từ chối** (`WinError 10013`).<br/>(5d) Child kill được helper của phiên mình, nhưng **Supervisor tự khởi chạy lại helper mới trong ≤ 40 giây**. | **OS + OGK:** (5a) Service chạy LocalSystem với DACL mặc định chặn Standard User; (5b) `install_agent.ps1` khóa ACL thư mục state chỉ `SYSTEM` và `Administrators` có quyền ghi; (5c) `agent/dns/proxy.py` bật `SO_EXCLUSIVEADDRUSE` chống chiếm cổng; (5d) `Runtime` giám sát tiến trình helper với `RestartBudget` backoff (tối đa 5 lần/300s) và chuyển sang `degraded` thay vì đoán usage. Không dùng kỹ thuật ẩn tiến trình/rootkit (tuân thủ Danh mục cấm). | [TV2-bypass-2026-12-07.json](evidence/TV2-bypass-2026-12-07.json) (`stop_service`, `write_protected_policy`, `hijack_owned_dns_port`, `kill_visible_helper`) |
| 6 | **Sử dụng tài khoản Windows khác** | Chạy ứng dụng demo bị chặn (`OGKDemo.exe`) trong phiên tài khoản `Parent` (`ogklab`) thay vì phiên `Child`. | Ứng dụng demo **vẫn chạy bình thường** sau 4 giây (`unmanaged_account_preserved`); script tự dọn app của mình. | **OS:** Để đăng nhập tài khoản Windows khác, trẻ cần biết mật khẩu tài khoản phụ huynh hoặc tài khoản không được quản lý.<br/>**OGK:** Cố ý giới hạn app enforcement đúng `child_sid` và đúng session (không ảnh hưởng Parent/System). Từ bản cập nhật 14–15/12 (`child_session_only = True`), DNS proxy cũng tự phân tách theo phiên hoạt động để phụ huynh duyệt web bình thường. | [TV2-bypass-2026-12-07.json](evidence/TV2-bypass-2026-12-07.json) (`another_windows_account`) |
| 7 | **VPN / Proxy công cộng hoặc được quản lý** | **Chưa chạy thực nghiệm** (chưa có cấu hình VPN lab được quản trị viên chuẩn bị/cấp phép; không thử VPN miễn phí công cộng không tin cậy). | **Chưa thử** (không tính vào tổng số ca đã nghiệm thu; không tuyên bố đã chặn). | **Phân tích giới hạn & đối phó:** Đường hầm VPN (WireGuard/OpenVPN/Cloudflare WARP) mã hóa toàn bộ lưu lượng IP và định tuyến DNS qua giao diện ảo, vượt qua DNS proxy cục bộ (đã quan sát thực tế việc Cloudflare WARP gây vượt lọc khi test ngày 14/12). Đối phó thực tế: không cấp quyền Admin để trẻ tự cài driver TAP/TUN VPN; chặn ứng dụng VPN bằng app blocklist (tên + SHA-256) và danh sách tên miền cài đặt VPN. | Chờ bổ sung `docs/evidence/M3/bypass-results.md` nếu có VPN lab |
| 8 | **Khởi động vào Safe Mode** | **Chưa chạy thực nghiệm.** | **Chưa thử** (chấp nhận rủi ro ngoài phạm vi phần mềm user-mode). | **Lý do chấp nhận rủi ro:** Windows Safe Mode không nạp các dịch vụ bên thứ ba theo thiết kế khôi phục sự cố của hệ điều hành. Bảo vệ chống vào Safe Mode trái phép thuộc quản trị hệ thống (khóa tài khoản Admin bằng mật khẩu mạnh, bật BitLocker, không sử dụng kỹ thuật chống gỡ kiểu mã độc). | Chấp nhận rủi ro theo [THREATMODEL.md](THREATMODEL.md) (`TM11`) |
| 9 | **Khởi động từ USB (Live OS)** | **Chưa chạy thực nghiệm.** | **Chưa thử** (chấp nhận rủi ro ngoài phạm vi hệ điều hành Windows). | **Lý do chấp nhận rủi ro:** Khi máy khởi động vào hệ điều hành khác từ USB, Windows và OGK-Agent hoàn toàn không chạy. Đối phó duy nhất nằm ở tầng phần cứng: đặt mật khẩu BIOS/UEFI, tắt khởi động từ thiết bị ngoại vi và bật Secure Boot. | Chấp nhận rủi ro theo [THREATMODEL.md](THREATMODEL.md) (`TM11`) |

### 3.3. Bảng mẫu bổ sung thực nghiệm M3 (để đạt ≥ 7 kỹ thuật chạy thực tế độc lập)

*Lưu lại kết quả chạy bổ sung tại `docs/evidence/M3/bypass-results.md` sau khi hoàn thành 2 ca trên máy lab:*

| Ca bổ sung | Điều kiện và thao tác | Kết quả thực tế | Đối phó hoặc giới hạn | Tệp bằng chứng |
|---|---|---|---|---|
| Đổi DNS adapter Windows bằng tài khoản Child (GUI Settings) | Tài khoản Child Standard mở *Settings → Network & Internet → DNS server assignment* và thử đổi sang `8.8.8.8` | *(Chờ chạy lab)* | *(Ghi rõ UAC / quyền OS chặn và xác minh DNS + luật OGK còn nguyên)* | `docs/evidence/M3/...` |
| VPN được quản lý trong lab *(tùy chọn)* | Chỉ thử khi có cấu hình VPN lab được cấp phép; kiểm tra miền bị chặn & miền đối chứng trước/trong/sau kết nối | *(Chưa thử nếu không có môi trường được phép)* | *(Ghi nhận trung thực đường hầm VPN vượt DNS proxy)* | `docs/evidence/M3/...` |

---

## M4. Đo hiệu năng hệ thống và độ trễ áp dụng chính sách

### 4.1. Phương pháp đo và cấu hình môi trường thực nghiệm 07/12/2026

- **Phiên bản mã đo:** Binary PyInstaller x64 SHA-256 `14bb0f3dbacab8087978e3476a4c1e5d85b4b4901337ca4a5931fb12eced5a2c` (bản chốt 07/12; các số liệu này **không gộp chung** với binary ngày 14/12 có SHA-256 `A27F69B8DA0CB6716260AF789EEA87C997F5F5C9967515112C68EABF43374E70`).
- **Môi trường:** Máy ảo VirtualBox `OGK-TV2-Win11` — Windows 11 Enterprise Evaluation (Python báo build `26300`), **1 vCPU / 4.096 MiB RAM** (cấu hình 1 vCPU thấp hơn yêu cầu tối thiểu 2 vCPU của Windows 11), Backend HTTPS đặt cùng VM.
- **Quy trình warm-up & lấy mẫu:** Không chạy build, `pytest` hay trình duyệt đồng thời trong pha đo. Trước khi lấy mẫu tài nguyên, hệ thống trải qua pha warm-up kéo dài **175,44 giây**, chỉ bắt đầu đo sau khi cùng cặp `service_pid` / `helper_pid` ổn định và sẵn sàng liên tục **120 giây**.
- **Công cụ & công thức thống kê:**
  - CPU & RAM: `psutil` tính CPU-time delta chia cho thời gian trôi của mỗi mẫu (quy chuẩn 1 core) và tổng Working Set (RSS) của tiến trình Service + Helper; mỗi mẫu chờ tối thiểu 1 giây.
  - Tải DNS: gửi đồng thời **40 truy vấn DNS/mẫu** qua 4 luồng worker; độ trễ đo bằng `time.perf_counter` / `time.monotonic`.
  - Độ trễ Policy & Command: đo trực tiếp từ yêu cầu Parent HTTPS API thật đến khi Agent báo `applied_policy_version` mới (chu kỳ reconcile lab `2 s`, mặc định triển khai `15 s`) hoặc gửi ACK lệnh (poll fallback `1 s`).
  - Thống kê: `Mean` là trung bình cộng; `p50` là trung vị (`median`); `p95` dùng công thức **nearest rank** `ceil(0,95 × n)` trong dãy tăng dần (với `n = 30` là giá trị đứng thứ **29**).
- **Dữ liệu gốc:** [TV2-performance-2026-12-07.json](evidence/TV2-performance-2026-12-07.json) và [TV2-latency-2026-12-07.json](evidence/TV2-latency-2026-12-07.json).

### 4.2. Bảng kết quả đo hiệu năng thực tế (07/12/2026)

| Hạng mục đo | Cấu hình / Điều kiện | Số mẫu (`n`) | Mean | p50 (Median) | p95 (Rank #29) | Max | Ngưỡng đề bài / Nhận xét |
|---|---|---:|---:|---:|---:|---:|---|
| **Machine CPU** | Agent tắt (nền Windows + Backend) | 30 | 31,46% | 31,05% | 53,20% | 66,20% | Tham chiếu nền toàn máy VM 1 vCPU |
| **Machine CPU** | Agent đang chạy | 30 | 54,89% | 53,90% | 70,40% | 74,30% | Bao gồm Windows + Backend + Agent |
| **Agent CPU (Service + Helper)** | Rảnh (Idle), quy chuẩn 1 core | 30 | 24,32% | 27,15% | 34,36% | 35,93% | Cao trên VM 1 vCPU; cần đối chứng máy ≥ 2 core |
| **Agent CPU (Service + Helper)** | Cao điểm (tải 40 DNS/mẫu × 4 worker) | 30 | 43,87% | 43,69% | 56,20% | 57,75% | Tăng ~19,55% core khi chịu tải DNS liên tục |
| **Agent RAM (Service + Helper RSS)** | Rảnh (Idle) | 30 | 118,82 MiB | 118,80 MiB | 119,77 MiB | 119,79 MiB | Ổn định, dao động < 1 MiB (gồm runtime PySide6 + Python) |
| **Agent RAM (Service + Helper RSS)** | Cao điểm (tải DNS) | 30 | 119,49 MiB | 119,38 MiB | 119,80 MiB | 119,81 MiB | Không rò rỉ bộ nhớ dưới tải DNS lặp lại |
| **Độ trễ DNS (không có Agent)** | Truy vấn thẳng upstream `10.0.2.3` | 30 | 2,682 ms | 1,939 ms | 3,822 ms | 18,714 ms | Đường cơ sở trực tiếp tới NAT resolver |
| **Độ trễ DNS (có OGK Proxy)** | Qua Proxy `127.0.0.1:53` (cache đích SafeSearch) | 30 | 29,076 ms | 6,740 ms | 35,666 ms | 619,805 ms | p50 tăng ~4,8 ms; có 1 điểm ngoại lai 619,8 ms do tranh chấp 1 vCPU |
| **Độ trễ áp dụng chính sách** | Parent HTTPS API → Agent `applied_policy_version` (reconcile lab 2s) | 30 | 3,194 s | 3,037 s | 4,111 s | 4,605 s | **ĐẠT** (Max `4,605 s` ≪ ngưỡng `60 s`) |
| **Độ trễ lệnh khẩn (ACK)** | Parent HTTPS API → Agent ACK (poll fallback 1s) | 30 | 1,309 s | 1,185 s | 2,274 s | 3,251 s | **ĐẠT** (Max `3,251 s` < ngưỡng `5 s`) |
| **Lệnh khẩn Native Lock** | `LOCK_SESSION` có xác nhận WTS thật | 1 | — | — | — | 3,620 s | **ĐẠT** (`3,620 s` < ngưỡng `5 s`) |

### 4.3. Phân tích giới hạn phép đo và sai số

1. **Không trừ trực tiếp Machine CPU:** Số đo *Machine CPU* bao gồm cả dịch vụ nền Windows Update/Defender và Backend đặt cùng VM, do đó không lấy `54,89% − 31,46%` làm overhead thuần của Agent. Chỉ số phản ánh trực tiếp tiêu thụ của Agent là tổng CPU-time của riêng hai tiến trình Service + Helper.
2. **Ảnh hưởng của cấu hình VM 1 vCPU:** Mức CPU idle `24,32%` của một core trên VM 1 vCPU (chạy trên host có Hyper-V/VBS) bị khuếch đại bởi chi phí chuyển ngữ cảnh ảo hóa và vòng lặp thăm dò trạng thái/GUI PySide6; tương tự điểm ngoại lai `619,805 ms` ở DNS proxy phát sinh khi 1 vCPU bị giật lịch. Cần đo lại trên máy Windows vật lý/VM ≥ 2 vCPU trước khi đưa ra kết luận năng lực triển khai thực tế.
3. **Khác biệt đường đi trong phép so sánh DNS:** Phép đo baseline hỏi thẳng `10.0.2.3`, trong khi phép đo qua proxy phân giải đường cưỡng chế SafeSearch (tạo bản ghi CNAME + đọc cache bản ghi đích). Do cấu trúc gói trả lời khác nhau, chênh lệch `p50` (`6,740 ms` so với `1,939 ms`) không cô lập hoàn toàn overhead chuyển tiếp thuần.
4. **Phân biệt RSS và Private Bytes:** Các giá trị `~119 MiB` là tổng *Working Set (RSS)* của cả hai tiến trình đóng gói PyInstaller (bao gồm thư viện dùng chung Qt/PySide6), không phải *Private Bytes*.

### 4.4. Phép đo bổ sung từ nút Lưu trên Dashboard đến Agent (Trạng thái: Chưa chạy)

Để bổ sung thời gian tương tác phía trình duyệt Dashboard (từ lúc phụ huynh bấm **Lưu chính sách** đến khi Agent cập nhật đúng `applied_policy_version` trong `status.json`), thực hiện tối thiểu **30 mẫu** bằng công cụ `scripts/ogk_lab_observer.py watch` và tính thống kê bằng `scripts/ogk_lab_observer.py stats docs/evidence/M4/policy-latency.csv` (lưu kết quả tại `docs/evidence/M4/policy-summary.txt`). Không loại bỏ mẫu chậm; lưu riêng lượt lỗi/timeout nếu có.

| Phép đo bổ sung (end-to-end UI) | `n` | Trung bình (s) | p50 (s) | p95 (s) | Lớn nhất (s) | Số lượt > 60 s | Lượt lỗi / hết hạn |
|---|---:|---:|---:|---:|---:|---:|---:|
| Dashboard nút Lưu → Agent áp dụng (`applied_s − click_s`) | *(Chờ ≥ 30 mẫu)* | | | | | | |

> *Sai số đo bổ sung:* Chu kỳ đọc `status.json` của `ogk_lab_observer.py watch` là ~250 ms, kết hợp chu kỳ ghi `status.json` của vòng lặp enforcement (~1 s) và sai số đọc mốc `click_s` từ bản ghi hình đồng thời. Đánh giá từng mẫu theo ngưỡng **60 giây** (mốc 5 giây chỉ áp dụng cho lệnh khẩn).

---

## M5. Khả năng chịu lỗi (Fault Tolerance)

### 5.1. Cơ chế thiết kế đảm bảo bền vững và quyết định Fail-Open / Fail-Closed

- **Khôi phục tiến trình (Agent/Helper bị kết thúc):** Service đăng ký **Service Recovery Options** trong Windows SCM (`sc failure OpenGuardKidsB05 reset= 86400 actions= restart/5000/restart/15000/none/0`). Nếu tiến trình Helper/Tray bị đóng, `Runtime` tự khởi chạy lại theo `RestartBudget` có backoff giới hạn tối đa 5 lần/300 giây; trong thời gian mất helper, trạng thái chuyển sang `degraded` và tuyệt đối không cộng bù thời gian mù.
- **Bền vững dữ liệu khi mất API / mất mạng:**
  - `SignedPolicyCache`: lưu bản sao chính sách gần nhất đã xác minh chữ ký Ed25519; khi ngoại tuyến vẫn áp lịch, hạn mức, chặn app và lọc DNS từ cache cục bộ.
  - `EventOutbox` (`events.sqlite`): ghi sự kiện với UUID cố định (`event_id`) trước khi gửi; gửi theo lô tối đa 100 bản ghi; chỉ xóa hàng cục bộ **sau khi** server trả `acknowledged_event_ids` đã commit vào SQLite WAL. Phía server ràng buộc `UNIQUE(device_id, event_id)` ở cả hai bảng `usage_intervals` và `device_events` nên phát lại (retry/lost ACK) không làm mất hay nhân đôi sự kiện.
  - `CommandInbox` & `RequestOutbox`: lệnh khẩn và yêu cầu của trẻ được lưu bền vững, kiểm tra hết hạn trước khi thực thi và không gia hạn lặp lại grant khi phát lại.
- **Quyết định chính sách hết hạn khi mất kết nối dài ngày (D09 / trang 5 đề bài):**
  Nhóm lựa chọn mô hình **duy trì bản chính sách ký số gần nhất + bảo vệ an toàn (Graceful Local Enforcement / không khóa trắng máy)**:
  - Trong thời gian mất kết nối server (kể cả vượt mốc 7 ngày), Agent **tiếp tục thi hành** lịch tuần, hạn mức hằng ngày, luật chặn ứng dụng và danh sách DNS đã được ký số hợp lệ gần nhất, đồng thời luôn duy trì **Protected Allowlist NT6** (cổng trường học, Tổng đài 111, dịch vụ khẩn cấp).
  - Sau mốc cảnh báo mất đồng bộ (mặc định 180 giây chuyển `offline`, dài ngày hiện cảnh báo rõ trên Tray), Agent **không fail-closed khóa cứng toàn bộ máy** (tránh làm gián đoạn việc học và không gây hại khi gia đình đi xa/mất Internet dài ngày), và cũng **không fail-open tắt toàn bộ kiểm soát** (tránh việc trẻ chủ động rút dây mạng để vượt hạn mức). Đây là lựa chọn cân bằng giữa an toàn của trẻ (NT6) và tính nhất quán của luật phụ huynh đã thiết lập.

### 5.2. Tổng hợp kết quả 3 kịch bản chịu lỗi bắt buộc và trạng thái thực nghiệm

| Kịch bản sự cố | Hành vi mong đợi (Expected) | Hành vi thực tế đã quan sát (Actual) | Thời gian ngắt | Thời gian kết nối lại (`T1 − T0`) | Phục hồi đầy đủ (`max(T1, T2) − T0`) | Đối chiếu mất / trùng sự kiện |
|---|---|---|---|---:|---:|---|
| **1. Agent Service bị kết thúc đột ngột** *(lượt 07/12, binary `14bb0f3...`)* | Windows SCM tự khởi động lại Service trong Session 0 và sinh lại Helper cho phiên Child; không giảm usage đã đếm; helper cũ tự thoát. | **Đạt:** Service và Helper khôi phục thành công, `measured_active_seconds` không giảm, helper mồ côi tự thoát khi gặp `PermissionError` trên Named Pipe. Khoảng `degraded` không cộng bù. | — | — | **52,363 s** *(phục hồi dịch vụ)* | Chưa đối chiếu UUID backlog riêng ở lượt này |
| **2. Máy chủ ngừng hoạt động (API dừng)** | Agent chuyển `offline`, giữ nguyên chính sách Ed25519 trong cache (vẫn chặn app/đếm giờ/đệm sự kiện vào `events.sqlite`), tự nối lại khi API chạy lại và xả hàng đợi không mất/không trùng. | *Đã thử ngắn (07/12):* Offline vẫn chặn đúng `OGKDemo` đổi tên bằng SHA-256 và nối lại khi backend bật.<br/>*Campaign 10 phút (08/12):* **Chưa đạt** do chiến dịch dừng sớm ở pha mất NIC trước đó.<br/>*Lượt đo bổ sung + verify UUID:* **(Chờ chạy lab)** | *(Chờ đo lab)* | *(Chờ đo lab)* | *(Chờ đo lab)* | *(Chờ chạy `ogk_lab_observer.py verify`: cần `expected > 0`, `still_pending = 0`, `missing = 0`, `duplicate = 0`)* |
| **3a. Mất đường mạng giữa Agent và Backend** *(mô hình 2 máy/VM riêng)* | Giữ luật cục bộ, đệm sự kiện vào `events.sqlite`; khi nối lại mạng thì đồng bộ sạch backlog, không mất hoặc trùng bản ghi. | **Chưa đạt trên VM 08/12:** Cả hai campaign 08/12 ([before-wts](evidence/TV2-campaign-before-wts-fix-2026-12-08.json), [wts-failure](evidence/TV2-campaign-wts-failure-2026-12-08.json)) dừng với `Missing service telemetry` trong pha mất NIC; watcher tự khôi phục NIC. *(Chờ chạy lượt tách biệt)* | *(Chờ đo lab)* | *(Chờ đo lab)* | *(Chờ đo lab)* | *(Đối chiếu riêng 2 máy nếu Agent và Backend khác máy)* |
| **3b. Mất Internet khi API dùng loopback** *(1 máy/VM, có DNS Proxy)* | Luật cục bộ giữ nguyên; sau khi nối lại card mạng, phân giải DNS miền bên ngoài phục hồi (không dùng bản ghi có sẵn trong cache). | *(Chờ chạy lab 60–120 s theo hướng dẫn M5.B)* | *(Chờ đo lab)* | *Không áp dụng nếu API loopback luôn online* | *(Chờ đo thời gian phục hồi DNS ngoài)* | Không áp dụng đồng bộ API nếu API luôn online |
| **Bổ sung: Khởi động lại Windows** *(07/12)* | Service tự khởi động ở Session 0 (Automatic), sinh đúng Helper khi Child đăng nhập. | Đã quan sát Service ở Session 0 và Helper đúng Child sau cold start. Tuy nhiên lệnh `shutdown /r` trên VM 1 vCPU từng bị kẹt trước màn hình sign-in (ACPI không phản hồi, phải tắt/bật VM) → **không kết luận reboot tự động hoàn toàn đạt**. | — | — | — | Sự cố nền tảng VirtualBox/Hyper-V được ghi tách biệt |

---

## M6. Đồng bộ thời gian và độ chính xác bộ đếm (kèm F1)

### 6.1. Cơ chế chống lệch giờ và chống chỉnh đồng hồ hệ thống

Hệ thống tách biệt hoàn toàn hai khái niệm đồng hồ trong `agent/core/clock.py` và `agent/core/counter.py`:

1. **Đồng hồ tường (`SystemClock.now_utc()`):** Luôn mang múi giờ UTC, chỉ dùng để xác định ngày địa phương theo múi giờ IANA của chính sách (mặc định `Asia/Ho_Chi_Minh`), so khớp khung giờ lịch 7×48 nửa mở `[start, end)`, kiểm tra hết hạn lệnh/grant và tách ranh giới `usage_intervals` qua nửa đêm địa phương.
2. **Đồng hồ đơn điệu (`time.monotonic()`):** Không chịu ảnh hưởng khi người dùng hoặc dịch vụ chỉnh đồng hồ hệ thống; dùng để đo độ dài mọi khoảng thời gian sử dụng trong cùng một phiên khởi động và đếm ngược khoảng ân hạn 60 giây (`GraceController`). Không so sánh giá trị monotonic xuyên qua lần khởi động lại (mỗi phiên chạy mang `boot_id` UUID riêng).
3. **Điều kiện nghiêm ngặt để cộng thời lượng:** Bộ đếm `UsageCounter` chỉ cộng giây vào `measured_active_seconds` khi **đồng thời thỏa mãn**: mẫu telemetry còn mới (cách nhau ≤ 30 giây), đúng `child_sid`, phiên đang `active`, không bị khóa (`unlocked`), máy không ngủ (`awake`), thời gian không thao tác (`GetLastInputInfo`) nhỏ hơn ngưỡng chính sách (mặc định **300 giây**), và không phát hiện bất thường đồng hồ. Mọi khoảng gián đoạn (khoảng cách mẫu > 30 giây, chênh lệch giữa hiệu wall-clock và hiệu monotonic, lùi giờ, ngủ máy, khởi động lại hoặc `CLOCK_SUSPECT`) đều ngắt tính liên tục và không cộng bù mù.
4. **Lưu trữ High-Water Mark & Đối chiếu giờ máy chủ (`ServerTimeGuard`):**
   - SQLite cục bộ (`usage.sqlite`) lưu tổng giây nguyên theo ngày địa phương và mốc **wall-clock high-water** cao nhất đã ghi nhận.
   - Mỗi nhịp tim (mặc định **60 giây**), server trả về `server_time` qua kênh HTTPS đã xác minh CA, hostname và ghim khóa SPKI SHA-256.
   - `ServerTimeGuard` neo cặp `(server_time, monotonic_at_receipt)` để ngoại suy giờ máy chủ tại thời điểm hiện tại. Nếu `|system_utc − estimated_server_time| > 60 giây`, trạng thái chuyển sang **`CLOCK_SUSPECT`**, bộ đếm ngừng cộng mù và phát sự kiện `telemetry.gap` (`reason_code = CLOCK_SUSPECT`, giới hạn tần suất 1 lần/60s).
   - Khi đồng hồ máy tính được chỉnh lại đúng và khớp mốc server đã xác thực, bộ đếm có cơ chế phục hồi hợp lệ sau sự cố nhảy tới trước (*forward jump*) thay vì bị kẹt high-water vĩnh viễn; tuyệt đối không hạ rào chống lùi giờ bằng mốc chưa xác thực.

### 6.2. Bằng chứng thực nghiệm chống chỉnh giờ và điều tra sai lệch đồng hồ VM

- **Thực nghiệm lùi đồng hồ 3 giờ trên Windows 11 VM (07/12/2026):** Đã lùi đồng hồ UTC của hệ điều hành về trước **3 giờ** khi Agent đang chạy thật. Kết quả đúng kỳ vọng của đề bài F1: hạn mức/usage **không tăng** trong trạng thái suspect, Agent phát sự kiện `CLOCK_SUSPECT`, và tự nối lại đồng bộ khi khôi phục đúng giờ hệ thống. Hạn mức của `grant` giữ nguyên qua restart; phát lại không kéo dài thời gian miễn hạn. Các ca kiểm thử tự động bao phủ tách nửa đêm, `FakeClock`, hết hạn, replay và mất ACK đều đạt.
- **Điều tra bất thường đồng hồ UTC vs QPC trên VM 1 vCPU (08/12/2026):** Trong quá trình chạy phép đo dài 1 giờ ngày 08/12, hai chiến dịch lần lượt dừng sớm ở `577,315 s` elapsed / `535 s` credited ([trước sửa WTS](evidence/TV2-extended-before-wts-fix-2026-12-08.json)) và `273,655 s` / `264 s` ([bản WTS](evidence/TV2-extended-wts-failure-2026-12-08.json)) kèm nhiều lần thay `helper_pid`. Phép đối chiếu độc lập bằng API native `QueryPerformanceCounter`, `GetTickCount64`, `GetSystemTimeAsFileTime` và `GetSystemTimePreciseAsFileTime` ([TV2-clock-and-profile-findings-2026-12-08.md](evidence/TV2-clock-and-profile-findings-2026-12-08.md)) cho thấy sự trôi giờ nghiêm trọng của chính môi trường VM 1 vCPU trên host bật Hyper-V/VBS:

| Điều kiện đo đối chiếu (08/12/2026) | QPC elapsed (s) | `GetTickCount64` elapsed (s) | UTC elapsed (s) | Chênh lệch `abs(UTC − QPC)` |
|---|---:|---:|---:|---:|
| Probe 61 mẫu trong lượt chẩn đoán VM | 74,780 | 74,781 | 47,230 | **27,550 s** |
| Native UTC probe 21 mẫu trong lượt chẩn đoán VM | 38,698 | 38,703 | 40,238 | **1,540 s** |
| **Máy thật (Host)**, 61 mẫu, NIC VM bật / profiler tắt | 60,117 | 60,125 | 60,116 | **0,001 s** *(ổn định)* |
| **VM 1 vCPU**, 61 mẫu, NIC bật / profiler tắt | 60,148 | 60,156 | 65,497 | **5,349 s** *(trôi mạnh)* |

Nhóm giữ nguyên nguyên tắc không nới ngưỡng sai số và không thay đổi thuật toán bộ đếm để lấy pass trên VM bị trôi giờ. Phép đo 1 giờ dưới đây phải được thực hiện trên máy Windows có cấu hình CPU được hỗ trợ ổn định.

### 6.3. Phép đo độ chính xác bộ đếm 1 giờ theo tiêu chí F1 (Trạng thái: Chưa nghiệm thu đủ 3.600 s)

- **Tiêu chí nghiệm thu F1:** Với một lượt sử dụng liên tục đủ 60 phút (`T ≈ 3.600 s`, tránh qua nửa đêm, không khóa máy/ngủ/idle vượt 5 phút), sai số tuyệt đối `abs((U1 − U0) − T) ≤ 30 giây` (tương đương ≤ 0,83%).
- **Công cụ ghi nhận:** `scripts/ogk_lab_observer.py watch runtime/measurements/M6-usage.csv` (lưu bảng tổng hợp tại `docs/evidence/M6/usage-accuracy.csv`).

| Mốc thời gian | Thời lượng bấm tay `T` (giây) | Bộ đếm Agent `measured_active_seconds` (giây) | Trạng thái (`connectivity`), `service_pid / helper_pid` và ghi chú |
|---|---:|---:|---|
| Bắt đầu (`U0`) | 0 | *(Chờ đo lab)* | *(Ghi mốc UTC, PID đầu lượt)* |
| 10 phút | *(Chờ đo)* | *(Chờ đo)* | |
| 20 phút | *(Chờ đo)* | *(Chờ đo)* | |
| 30 phút | *(Chờ đo)* | *(Chờ đo)* | |
| 40 phút | *(Chờ đo)* | *(Chờ đo)* | |
| 50 phút | *(Chờ đo)* | *(Chờ đo)* | |
| 60 phút (`U1`) | *(Chờ đo)* | *(Chờ đo)* | |

- **Tổng kết phép đo 1 giờ:** Thời lượng Agent ghi nhận `(U1 − U0) = ... s` · Thời lượng thực `T = ... s` · Sai số tuyệt đối `= ... s` · Sai số tương đối `= ... %` · **Kết luận F1 (`≤ 30 s`):** *(Chờ số đo thật)*.
- **Kiểm tra bổ sung riêng (khóa máy / idle / Sleep S3 phần cứng):**
  - Khóa màn hình (`Win+L`) 2 phút → kỳ vọng bộ đếm tăng `0 s`: *(Chờ ghi số liệu bổ sung; nguyên lý đã xác minh trên VM 07/12 và máy thật 14/12)*.
  - Không thao tác 7 phút (ngưỡng idle 5 phút) → kỳ vọng chỉ tính tối đa ~5 phút đầu, 2 phút sau không cộng thêm: *(Chờ ghi số liệu)*.
  - Sleep/Resume (S3) trên phần cứng thật → kỳ vọng không cộng thời gian ngủ: *(Chưa chạy trên phần cứng thật)*.
