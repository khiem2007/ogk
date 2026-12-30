# OpenGuard Kids | Hướng dẫn thực nghiệm M1–M6

Dùng tài liệu này để hoàn thiện [Báo cáo kỹ thuật hệ thống và mạng](../BaoCaoKyThuatMang.md) theo [đề bài](../DoAn_UD_QL_SD_PC_TreEm.pdf), mục 6 và mục 8, trang 10–11. Phép đo một giờ bổ sung cho F1 ở trang 6. Các ô trống dành cho kết quả thực tế.

## Lộ trình

| Mục | Việc cần làm | Thời gian dự kiến |
|---|---|---:|
| M1 | Bắt cặp truy vấn và phản hồi DNS khi trình duyệt mở miền bị chặn | 15–30 phút |
| M2 | Kiểm tra lại bảng so sánh đã có | Đã đủ nội dung |
| M3 | Bổ sung bằng chứng để đủ ít nhất 7 kỹ thuật khác nhau | 20–40 phút |
| M4 | Đo từ nút Lưu trên Dashboard đến khi Agent áp dụng đúng phiên bản, tối thiểu 30 mẫu | 20–40 phút |
| M5 | Đo phục hồi khi dừng API và khi mất mạng, tách thành hai lượt | 30–50 phút |
| M6 | Giữ bằng chứng đồng bộ giờ, đo thêm sai số sử dụng theo F1 | 60 phút |

**Thứ tự thực hành gợi ý** — Chuẩn bị → M4 → M5 dừng API → M6 → M1 → M3 → M5 mất mạng. Dự kiến 2,5–4 giờ, chưa tính cài đặt và xử lý sự cố.

## Chuẩn bị môi trường

### 1. Chọn mô hình

- **Một máy Windows thử nghiệm** chạy Backend, Dashboard và Agent. Dùng cho M4, M5 dừng API và M6. M1 và một phần M3 cần bật DNS trong lab.
- **Hai máy hoặc hai máy ảo** cho phép ngắt riêng đường mạng giữa Agent và Backend. Dùng cho M5 mất kết nối với máy chủ. Nên có một phiên quản trị độc lập để quan sát trong khi tài khoản Child vẫn hoạt động.
- **Demo** qua `run_demo.bat` chỉ mô phỏng giao diện. Các phép đo cần API và Agent thật.

> **Giới hạn của localhost.** Script lab mặc định dùng `https://127.0.0.1:8443`. Tắt Wi-Fi hoặc ngắt card mạng ảo vẫn có thể giữ được kết nối này. Nếu chuyển sang hai máy, cần địa chỉ máy chủ có thể truy cập từ máy trẻ, chứng chỉ khớp địa chỉ, CA, khóa ghim và cấu hình Agent tương ứng. Chỉ thử trong mạng lab. Không bỏ qua xác minh TLS.

### 2. Chuẩn bị thư mục và công cụ

Mở PowerShell bằng **Run as administrator** trên máy thử. Trong mỗi cửa sổ mới, chuyển về thư mục gốc dự án. Nếu sao chép dự án sang máy ảo, thay đường dẫn cho đúng.

```powershell
Set-Location -LiteralPath "D:\ĐẠI HỌC\Mạng Máy Tính\Đồ Án\ogk"
py -3.13 --version
node --version
npm.cmd --version
New-Item -ItemType Directory -Force -Path "docs\evidence\M1","docs\evidence\M3","docs\evidence\M4","docs\evidence\M5","docs\evidence\M6","runtime\measurements"
```

Dùng CPython 3.13 x64 và Node.js 20 trở lên. Giữ CSV thô, danh sách UUID và video chưa che thông tin trong `runtime\measurements`. Chỉ đưa các tệp đã kiểm tra vào `docs\evidence`. Không nộp mật khẩu, token, mã ghép, khóa riêng, cơ sở dữ liệu hoặc lưu lượng cá nhân.

### 3. Khởi động hệ thống thật

Nếu đã cài và ghép máy, chuyển đến bước 4. Xem [hướng dẫn triển khai Windows](../../agent/windows/DEPLOYMENT.md) khi cần cấu hình chi tiết.

**Cửa sổ A — Backend.** Chạy từ thư mục gốc rồi giữ cửa sổ mở.

```powershell
.\scripts\quick_start_lab.ps1
```

Đợi `Application startup complete`. Script tạo môi trường riêng, cài thư viện, build Dashboard và khởi tạo lab nếu chưa có. Lần chạy sau dùng lại dữ liệu lab.

**Cửa sổ B — Dashboard qua Vite.** Mở sau khi A khởi động xong. Dùng CA của lab để Vite xác minh HTTPS.

```powershell
$lab = Join-Path $env:ProgramData 'OpenGuardKidsProjectLab'
notepad.exe "$lab\accounts.json"
Set-Location -LiteralPath .\dashboard
$env:VITE_API_MODE = 'api'
$env:OGK_DEV_API_TARGET = 'https://127.0.0.1:8443'
$env:NODE_EXTRA_CA_CERTS = Join-Path $lab 'ca.pem'
npm.cmd run dev -- --host 127.0.0.1
```

Mở [kiểm tra API](http://127.0.0.1:5173/api/v1/health) và xác nhận `status` là `ok`. Mở [Dashboard](http://127.0.0.1:5173), dùng `parent_email` và `parent_password` trong tệp vừa mở. Nếu Vite chọn cổng khác, thay 5173 bằng cổng hiển thị. Đóng tệp tài khoản trước khi ghi hình.

**Cửa sổ C — Agent.** Tạo tài khoản Windows **Child** loại **Standard User** trong Settings → Accounts → Other users. Đăng nhập Child một lần để tạo hồ sơ. Chuyển lại tài khoản quản trị bằng Switch user. Tài khoản Windows này khác tài khoản trẻ trên web.

Nếu cần build lại Agent, chạy các lệnh sau. Bỏ qua lệnh tạo môi trường nếu đã có môi trường build phù hợp.

```powershell
py -3.13 -m venv .\runtime\agent-build-venv
.\scripts\build_windows_agent.ps1 -PythonExe .\runtime\agent-build-venv\Scripts\python.exe
Get-FileHash .\runtime\dist\OpenGuardKids\OpenGuardKids.exe -Algorithm SHA256
```

**Chọn một lệnh cài duy nhất** trên máy chưa có Agent. Để làm cả M1 trong cùng lượt cài, nên chọn máy ảo lab có DNS ngay từ đầu. Bật DNS có thể ảnh hưởng mọi tài khoản trên máy. Ghi cấu hình gốc và tạo điểm khôi phục máy ảo trước khi thử.

```powershell
# Phương án A. Thử Agent không đổi DNS
.\scripts\quick_install_agent.ps1 -ChildAccount Child
```

```powershell
# Phương án B. Máy lab riêng có bật DNS
Get-DnsClientServerAddress | Format-Table InterfaceAlias,AddressFamily,ServerAddresses -AutoSize
.\scripts\quick_install_agent.ps1 -ChildAccount Child -EnableDns
```

Khi script hỏi mã ghép, vào **Trẻ & Thiết bị → Child Lab → Tạo mã ghép**. Nhập mã 8 ký tự trong 10 phút. Mã chỉ dùng một lần. Nếu dịch vụ hoặc thư mục dữ liệu đã tồn tại, xem hướng dẫn triển khai trước khi cài lại. Không xóa trạng thái cũ để ép cài.

### 4. Xác nhận sẵn sàng

Chuyển sang phiên Child để Agent có dữ liệu thật. Giữ phiên quản trị chạy Backend. Chạy lệnh kiểm tra trong cửa sổ quản trị trên máy Agent.

```powershell
Get-Service OpenGuardKidsB05
Get-Content "$env:ProgramData\OpenGuardKidsB05\status.json" -Raw |
    ConvertFrom-Json |
    Select-Object connectivity,applied_policy_version,dns_active,measured_active_seconds,service_pid,helper_pid
```

- Dịch vụ ở trạng thái `Running`, có phiên bản áp dụng và PID dịch vụ.
- Khi Child hoạt động, kiểm tra biểu tượng Tray, PID tiến trình hỗ trợ, trạng thái `online` và bộ đếm tăng. Chuyển tài khoản có thể làm phiên trẻ mất trạng thái hoạt động.
- M1 cần `dns_active = True`. Nếu trạng thái là `degraded` hoặc dữ liệu đã cũ, ghi nhận sự cố rồi kiểm tra lại trước khi đo.
- Ghi ngày, phiên bản Windows, CPU/RAM, mã SHA-256 của Agent, cấu hình mạng và phiên bản chính sách đầu lượt. Không gộp kết quả của các bản build khác nhau.

**Công cụ đo** — [ogk_lab_observer.py](../../scripts/ogk_lab_observer.py) dùng thư viện chuẩn Python. Chế độ `watch` đọc trạng thái khoảng 250 ms/lần và in theo thứ tự thời gian đã trôi, kết nối, phiên bản, DNS, giây sử dụng, PID dịch vụ, PID hỗ trợ. CSV có thêm cột UTC. Nhấn Ctrl+C để dừng. `watch` và `snapshot` chỉ tạo tệp mới. Đổi tên thành `-02`, `-03` cho lượt chạy tiếp theo. Dòng `unavailable` biểu thị không đọc được trạng thái mới, không đồng nghĩa với mất mạng.

## M1. Bắt gói DNS bằng Wireshark

**Mục tiêu** — Ghi được cặp câu hỏi và phản hồi khi trình duyệt dùng DNS hệ thống mở một miền bị luật chặn cứng.

1. Trên máy lab, cài [Wireshark](https://www.wireshark.org/download.html) kèm Npcap. Chọn giao diện **Adapter for loopback traffic capture** hoặc **Npcap Loopback Adapter**.
2. Kiểm tra proxy và DNS của bộ điều hợp bằng các lệnh dưới đây. Đối chiếu tiến trình sở hữu cổng với Agent.

```powershell
Get-NetUDPEndpoint -LocalPort 53
Get-NetTCPConnection -LocalPort 53 -State Listen
Get-DnsClientServerAddress | Format-Table InterfaceAlias,AddressFamily,ServerAddresses -AutoSize
```

3. Dùng hồ sơ trình duyệt thử nghiệm có DNS hệ thống. Trước khi thêm luật, mở `https://example.com` và ghi nhận kết quả phân giải để làm đối chứng. Nếu miền đã bị chặn từ trước, chọn một miền thử vô hại khác có thể phân giải được.
4. Vào Dashboard → **Lọc web → Chặn cứng (hard_block)**. Nhập `example.com`, nhấn **Thêm miền → Lưu cấu hình lọc web**. Chờ phiên bản Agent khớp phiên bản trên máy chủ.
5. Bắt đầu ghi trên loopback. Nhập bộ lọc hiển thị `dns.qry.name == "example.com"`. Đóng phiên trình duyệt thử cũ, chạy `Clear-DnsClientCache` trên máy lab rồi mở lại trang bằng trình duyệt.
6. Dừng bắt gói. Tìm câu hỏi A hoặc AAAA và phản hồi có cùng Transaction ID, cùng tên miền, loại truy vấn và cặp cổng đảo chiều. Mở **Domain Name System (response) → Flags → Reply code**. Với luật chặn cứng, kết quả mong đợi là NXDOMAIN, mã 3.
7. Dùng `dns.qry.name == "example.com" && dns.flags.rcode == 3` để tìm phản hồi. Sau đó **quay về bộ lọc chỉ theo tên miền** để giữ cả câu hỏi và phản hồi. Nếu cần chẩn đoán riêng, chạy `nslookup example.com 127.0.0.1` trong lượt khác. Phép thử chính vẫn phải từ trình duyệt.
8. Chụp cấu hình luật, cặp gói tin và kết quả trình duyệt. Chọn đúng các gói thử nghiệm rồi dùng **File → Export Specified Packets** để xuất riêng chúng. Mở lại tệp đã xuất và kiểm tra nội dung trước khi nộp.
9. Lưu trong `docs/evidence/M1/` với tên `01-dashboard-block.png`, `02-dns-query-response.png`, `03-browser-blocked.png` và `dns-block.pcapng`. Gỡ luật thử sau khi hoàn tất các ca cần dùng luật đó.

| Trường | Đối chứng trước khi chặn | Sau khi chặn |
|---|---|---|
| Miền, loại truy vấn, UDP/TCP | | |
| IP và cổng nguồn → đích | | |
| Số khung hỏi / trả lời, Transaction ID | | |
| Thời điểm hỏi / trả lời | | |
| Mã phản hồi và độ trễ | | |
| Kết quả trên trình duyệt | | |

**Độ trễ DNS (ms)** = (thời điểm phản hồi − thời điểm truy vấn) × 1.000 nếu thời gian hiển thị bằng giây. Phân biệt miền `example.com` dùng trong thực nghiệm với `sub.blocked.example.test` trong kiểm thử đơn vị và sơ đồ hiện có. Một ảnh loopback riêng lẻ chưa chứng minh proxy không gửi truy vấn ra ngoài.

## M2. Kiểm tra bảng so sánh

Báo cáo đã có bốn phương án gồm hosts, DNS proxy, HTTP(S) proxy và WFP. Giữ đủ năm tiêu chí về độ chính xác, HTTPS, chi phí hiện thực, khả năng bị vượt và hiệu năng. Giữ lý do chọn DNS proxy và phân biệt phân tích thiết kế với số đo thực tế. Không cần đo lại bốn phương án.

## M3. Bổ sung thử nghiệm đường vòng

Đối chiếu [kết quả ngày 07/12](../evidence/TV2-bypass-2026-12-07.json). Đã có dữ liệu về DNS trực tiếp, DoH, DoT, IP trực tiếp, tài khoản khác, dừng dịch vụ hoặc tiến trình, sửa cấu hình và chiếm cổng DNS. Đếm theo kỹ thuật độc lập. Dừng dịch vụ và dừng tiến trình hỗ trợ cùng thuộc nhóm kết thúc tiến trình.

### Quyền đổi DNS thủ công

1. Dùng tài khoản Child tiêu chuẩn trên máy lab. Ghi lại cấu hình hiện tại và kết quả chặn miền mẫu.
2. Mở Settings → Network & Internet → bộ điều hợp đang dùng → DNS server assignment. Kiểm tra quyền chỉnh sửa.
3. Nếu Windows yêu cầu thông tin quản trị, dừng ở đó, chụp yêu cầu quyền và không nhập mật khẩu. Nếu chưa thử lưu, ghi chính xác phạm vi quan sát.
4. Kiểm tra lại DNS, trạng thái Agent và hiệu lực luật. Ghi rõ đây là kiểm tra quyền thay đổi cấu hình bộ điều hợp, khác với phép gửi truy vấn DNS trực tiếp trước đây.

### VPN được quản lý trong lab

1. Chỉ dùng cấu hình thử nghiệm do quản trị viên chuẩn bị và cho phép. Ghi kết quả truy cập miền đã chặn và một miền đối chứng trước khi kết nối.
2. Khi kết nối VPN thử nghiệm, ghi trạng thái DNS, Agent, phiên bản luật và kết quả hai miền.
3. Ngắt phiên thử, khôi phục cấu hình ban đầu và kiểm tra lại. Nếu không có môi trường được phép, ghi **chưa thử**. Không tính ca này vào tổng số thực nghiệm.

Lưu bảng sau tại `docs/evidence/M3/bypass-results.md`. Mỗi hàng phải có kết quả quan sát và cách giảm thiểu hoặc lý do chấp nhận rủi ro. Ghi rõ ca nào do hệ điều hành ngăn, ca nào do OGK xử lý. Không kết luận Safe Mode hoặc USB boot đã bị chặn khi chưa có số liệu.

| Kỹ thuật | Điều kiện và thao tác | Kết quả thực tế | Đối phó hoặc giới hạn | Tệp bằng chứng |
|---|---|---|---|---|
| Đổi DNS thủ công | | | | |
| DoH | | | | |
| DoT | | | | |
| VPN hoặc proxy được quản lý | | | | |
| IP trực tiếp | | | | |
| Kết thúc tiến trình | | | | |
| Tài khoản Windows khác | | | | |

## M4. Đo độ trễ từ Dashboard đến Agent

Đã có [30 mẫu tài nguyên và DNS](../evidence/TV2-performance-2026-12-07.json) và [30 mẫu từ API](../evidence/TV2-latency-2026-12-07.json). Bổ sung phép đo từ nút Lưu để tính cả thời gian giao diện gửi yêu cầu.

1. Chọn một thiết bị, chờ phiên bản máy chủ và Agent khớp nhau. Ghi lại hạn mức gốc. Bắt đầu quan sát trên máy Agent.

```powershell
py -3.13 .\scripts\ogk_lab_observer.py watch .\runtime\measurements\M4-agent.csv
```

2. Đặt Dashboard và cửa sổ quan sát cạnh nhau. Ghi hình đồng thời vùng nút Lưu và đồng hồ `elapsed_s` để đọc lại thời điểm nhấn. Nếu màn hình tách biệt, cần mốc thời gian chung. Không trừ trực tiếp hai đồng hồ độc lập.
3. Trong phần ứng dụng và lịch, luân phiên giữa hai hạn mức hợp lệ, ví dụ 180 và 181 phút khi cả hai đều cao hơn thời gian đã dùng. Tránh thay đổi gây khóa máy.
4. Nhấn **Lưu chính sách**. Ghi `click_s` theo đồng hồ của công cụ tại lúc nhấn và ghi phiên bản mới được máy chủ chấp nhận. Thông báo lưu thành công chưa xác nhận Agent đã áp dụng.
5. Tìm dòng đầu tiên có `applied_policy_version` bằng đúng phiên bản vừa lưu. Ghi `elapsed_s` của dòng này vào `applied_s`. Chỉ đo lượt tiếp theo khi lượt trước đã được xác nhận hoặc đã ghi nhận lỗi.
6. Thu ít nhất 30 mẫu hoàn tất. Lưu riêng những lượt lỗi, hết thời gian chờ hoặc mất trạng thái, kèm lý do. Không loại mẫu chậm. Dừng bằng Ctrl+C, khôi phục hạn mức ban đầu và xác nhận đã đồng bộ.
7. Tạo `docs/evidence/M4/policy-latency.csv` với dòng đầu như sau. Mỗi hàng tiếp theo gồm phiên bản dạng số, giây nhấn Lưu và giây Agent áp dụng. Dùng dấu chấm cho phần thập phân. Không dùng trực tiếp CSV do `watch` tạo làm đầu vào `stats`.

```csv
version,click_s,applied_s
```

8. Tính thống kê và lưu kết quả.

```powershell
py -3.13 .\scripts\ogk_lab_observer.py stats .\docs\evidence\M4\policy-latency.csv |
    Tee-Object -FilePath .\docs\evidence\M4\policy-summary.txt
```

**Độ trễ mỗi lượt** = `applied_s − click_s`. p50 là trung vị. p95 dùng vị trí làm tròn lên của 0,95 × n trong dãy tăng dần, tức giá trị thứ 29 với 30 mẫu. Ghi sai số do chu kỳ quan sát khoảng 250 ms, tần suất Agent cập nhật trạng thái và cách xác định thời điểm nhấn. Đánh giá từng lượt theo ngưỡng chính sách 60 giây. Mốc 5 giây dành riêng cho lệnh khẩn.

| Phép đo | n | Trung bình | p50 | p95 | Lớn nhất | Số lượt > 60 s | Lượt lỗi / hết hạn |
|---|---:|---:|---:|---:|---:|---:|---:|
| Dashboard → Agent (giây) | | | | | | | |

## M5. Đo khả năng chịu lỗi

[Bản ghi Windows ngày 07/12](../evidence/TV2-handoff-2026-12-07.md) đã ghi nhận dịch vụ phục hồi sau 52,363 giây trong một lượt. Giữ nguyên bối cảnh bản build. Thực hiện hai ca còn lại riêng biệt. Có thể thử ngắn 1–3 phút trước khi thử dài hơn. Mục 6 không quy định phải ngắt đúng 10 phút.

### A. Máy chủ ngừng hoạt động

Lượt này dùng Agent và Backend cùng máy. Đảm bảo chính sách đã áp dụng, phiên Child hoạt động và máy vẫn có mạng. Dùng cửa sổ quản trị riêng cho từng lệnh chạy liên tục.

1. Mở bộ quan sát và giữ nó chạy trong suốt phép thử.

```powershell
py -3.13 .\scripts\ogk_lab_observer.py watch .\runtime\measurements\M5-server.csv
```

2. Nhấn Ctrl+C **tại cửa sổ A chạy Backend**. Ghi thời điểm dừng và lúc Agent báo `offline`. Nếu chỉ thấy `degraded`, kiểm tra phiên Child và tiến trình hỗ trợ trước khi kết luận.
3. Trong phiên Child, thử luật đã lưu, quan sát Tray và sử dụng ứng dụng thử để tạo sự kiện. Ghi nhận bộ đếm có tăng hay không.
4. Trước khi bật lại API, chụp danh sách UUID đang chờ từ một PowerShell quản trị khác trên máy Agent.

```powershell
py -3.13 .\scripts\ogk_lab_observer.py snapshot .\runtime\measurements\M5-server-pending.json
```

Nếu thấy `Empty backlog`, tạo thêm hoạt động khi API vẫn tắt rồi thử lại. Hàng đợi trống chưa cho phép đánh giá mất hoặc trùng sự kiện.

5. Dừng Vite ở cửa sổ B bằng Ctrl+C trước khi chạy lại script cài thư viện Dashboard. Trong cửa sổ A tại thư mục gốc chạy `.\scripts\quick_start_lab.ps1`. Giữ nguyên cơ sở dữ liệu lab. Khi Uvicorn sẵn sàng, kiểm tra trực tiếp API bằng CA của lab.

```powershell
curl.exe --cacert "$env:ProgramData\OpenGuardKidsProjectLab\ca.pem" https://127.0.0.1:8443/api/v1/health
```

6. Dùng cùng đồng hồ `elapsed_s` của bộ quan sát để ghi **T0** khi API lần đầu trả `ok` và **T1** khi Agent lần đầu báo `online` với đúng phiên bản. Theo dõi đồng thời hai cửa sổ. Nếu Agent đã online trước lần kiểm tra API đầu tiên, ghi giới hạn đo và thử lại với kiểm tra sớm hơn.
7. Chạy lệnh sau đến khi các UUID đã chụp đều được đối chiếu. Ghi **T2** lúc kiểm tra thành công lần đầu và khoảng cách giữa các lần kiểm tra.

```powershell
py -3.13 .\scripts\ogk_lab_observer.py verify .\runtime\measurements\M5-server-pending.json
```

Điều kiện xác nhận gồm `expected > 0`, `still_pending = 0`, `missing = 0` và `duplicate = 0`. Công cụ kiểm tra các UUID đã chụp trong hai bảng `usage_intervals` và `device_events`. Chỉ kết luận cho tập UUID đó. Nếu lỗi còn tồn tại, ghi số lượng và thời gian đã chờ. Khởi động lại cửa sổ B khi cần dùng Dashboard.

**Thời gian kết nối lại** = T1 − T0. **Thời gian phục hồi đầy đủ quan sát được** = max(T1, T2) − T0. Ghi cả thời gian chủ động ngừng API ở cột riêng. Độ trễ kiểm tra thủ công có thể làm thời điểm quan sát muộn hơn thời điểm hoàn tất thực tế.

### B. Mất mạng

**Chỉ mất Internet khi API dùng loopback**

1. Trên máy ảo có DNS hoạt động, kiểm tra một miền được phép và một miền bị chặn. Bắt đầu ghi trạng thái.

```powershell
py -3.13 .\scripts\ogk_lab_observer.py watch .\runtime\measurements\M5-network.csv
```

2. Trong cửa sổ VirtualBox của máy thử, vào **Devices → Network**, ngắt kết nối cáp của card mạng ảo. Không ngắt card mạng của máy thật đang dùng để quản trị.
3. Sau 60–120 giây, ghi nhận luật cục bộ, trạng thái bộ đếm và khả năng phân giải miền được phép. Không dùng một kết quả đã có sẵn trong bộ đệm để chứng minh Internet còn hoạt động.
4. Kết nối lại card mạng ảo, ghi lúc đường mạng sẵn sàng và lần phân giải mới thành công. Có thể kiểm tra bằng `Resolve-DnsName example.org` nếu miền này được phép và chưa có trong bộ đệm.
5. Ghi kết quả là **phục hồi DNS bên ngoài**. Nếu API vẫn online, không dùng số này làm thời gian Agent kết nối lại máy chủ.

**Mất đường mạng giữa Agent và Backend**

1. Dùng hai máy đã cấu hình HTTPS phù hợp. Kiểm tra API truy cập được từ máy trẻ trước khi ngắt. Giữ Backend hoạt động và theo dõi độc lập phía máy chủ.
2. Mở `watch` với tên tệp mới. Ngắt riêng card mạng ảo của máy Child. Xác nhận API vẫn hoạt động trên máy chủ và không còn truy cập được từ máy trẻ.
3. Kiểm tra luật cục bộ, tạo hoạt động và dùng `snapshot` với tên tệp mới trước khi nối lại mạng.
4. Bật lại card mạng và ghi T0 khi đường mạng đến API sẵn sàng. Ghi T1 khi Agent online với đúng phiên bản, T2 khi xác nhận xong các sự kiện đã chụp.
5. Đối chiếu UUID còn chờ trên Agent và số lần mỗi UUID xuất hiện trong hai bảng phía máy chủ. Chế độ `verify` hiện đọc cả hai cơ sở dữ liệu trên cùng máy. Với hai máy cần đối chiếu riêng ở từng bên. Nếu chưa làm được, báo cáo thời gian kết nối lại và ghi phần đồng bộ chưa xác nhận.
6. Khôi phục kết nối kể cả khi thử nghiệm thất bại. Lưu ảnh và bảng tổng hợp trong `docs/evidence/M5/`.

| Sự cố | Mong đợi | Thực tế | Thời gian ngắt | Kết nối lại | Phục hồi đầy đủ | Mất / trùng |
|---|---|---|---:|---:|---:|---|
| Dịch vụ bị kết thúc, lượt 07/12 | Dịch vụ và tiến trình hỗ trợ chạy lại | Đã phục hồi, bộ đếm không giảm | — | — | 52,363 s cho dịch vụ | Chưa đối chiếu ở lượt này |
| API dừng | Giữ luật và đồng bộ khi API trở lại | | | | | |
| Mất đường mạng đến API | Giữ luật và gửi lại sự kiện | | | | | |
| Mất Internet, API loopback | DNS ngoài phục hồi | | | Không áp dụng nếu API luôn online | | |

## M6. Đồng bộ giờ và độ chính xác của bộ đếm

Báo cáo đã mô tả đồng hồ đơn điệu, đối chiếu giờ máy chủ mỗi nhịp tim, ngưỡng lệch trên 60 giây và lần thử lùi 3 giờ. Không cần chỉnh đồng hồ máy cá nhân. Phép đo dưới đây kiểm tra riêng tiêu chí F1 về sai số tối đa 30 giây mỗi giờ.

1. Chọn khung giờ cho phép sử dụng liên tục, tránh qua nửa đêm. Đảm bảo còn trên 60 phút hạn mức, máy có nguồn điện ổn định và không chạy thử mất mạng đồng thời.
2. Mở công cụ trước khi chuyển sang Child. Giữ cửa sổ quản trị trong phiên riêng. Tệp có thể bao gồm thời gian chuẩn bị, nên ghi rõ mốc đầu và cuối của giờ đo.

```powershell
py -3.13 .\scripts\ogk_lab_observer.py watch .\runtime\measurements\M6-usage.csv
```

3. Khi Child hoạt động ổn định, ghi giờ bắt đầu theo UTC để tìm dòng tương ứng trong CSV và bật đồng hồ bấm tay độc lập. Gọi số giây `measured_active_seconds` tại dòng đó là U0.
4. Duy trì tương tác bình thường trong 60 phút. Không khóa máy, chuyển phiên, để ngủ hoặc bỏ máy quá ngưỡng không hoạt động. Ghi mốc 10 phút một lần mà không chuyển khỏi phiên trẻ.
5. Sau một giờ, dừng đồng hồ bấm tay, ghi thời lượng thực T và mốc kết thúc. Lấy U1 từ dòng CSV gần mốc này. Dừng công cụ bằng Ctrl+C. Kiểm tra các khoảng `degraded`, `unavailable` và thay PID. Không tự cộng bù thời gian thiếu mẫu hay ngoại suy từ một lượt ngắn.
6. Lưu bảng tổng hợp tại `docs/evidence/M6/usage-accuracy.csv`. Nếu lượt đo bị gián đoạn, ghi nguyên nhân và đo lại riêng.

| Mốc | Thời lượng bấm tay (s) | Bộ đếm Agent (s) | Trạng thái, PID và ghi chú |
|---|---:|---:|---|
| Bắt đầu | | | |
| 10 phút | | | |
| 20 phút | | | |
| 30 phút | | | |
| 40 phút | | | |
| 50 phút | | | |
| 60 phút | | | |

- Thời lượng Agent ghi nhận = U1 − U0.
- Sai số tuyệt đối = abs((U1 − U0) − T).
- Sai số tương đối (%) = 100 × sai số tuyệt đối / T.
- Với lượt đủ một giờ hoạt động hợp lệ, đạt F1 nếu sai số tuyệt đối ≤ 30 giây. Ví dụ minh họa với U0 = 120, U1 = 3.708 và T = 3.600 cho sai số 12 giây, tương đương 0,33%. Không dùng số minh họa làm kết quả nộp.

**Kiểm tra bổ sung riêng** — Khóa máy 2 phút, để không tương tác 7 phút, quay lại sử dụng và thử ngủ/thức nếu thiết bị hỗ trợ. Ghi chênh lệch bộ đếm từng ca. Kiểm tra khoảng khóa, khoảng ngủ và phần không tương tác sau ngưỡng 5 phút không bị tính thêm.

## Kết thúc và cập nhật báo cáo

1. Dừng các công cụ quan sát bằng Ctrl+C. Khôi phục hạn mức, luật lọc, kết nối mạng và thiết lập trình duyệt ban đầu.
2. Nếu gỡ Agent trên máy lab, chạy `.\scripts\quick_cleanup.ps1` trong PowerShell quản trị tại thư mục gốc. Script khôi phục DNS trước khi gỡ và giữ dữ liệu. Kiểm tra DNS sau khi gỡ. Nếu khôi phục lỗi, giữ bản sao cấu hình và xem [quy trình khôi phục](../../agent/windows/DEPLOYMENT.md). Không để proxy ngừng khi bộ điều hợp vẫn trỏ vào DNS cục bộ.
3. Dừng Vite và Backend bằng Ctrl+C trong từng cửa sổ. Dữ liệu, tài khoản và khóa của lab vẫn được giữ trong ProgramData.
4. Điền số đo, phiên bản và điều kiện thử vào [bản Markdown](../BaoCaoKyThuatMang.md). Dùng liên kết tương đối, ví dụ `evidence/M1/02-dns-query-response.png` sau khi ảnh đã tồn tại. Phân biệt kết quả đạt, không đạt, chưa thử và kết quả chỉ quan sát một phần.
5. Xuất lại `docs/BaoCaoKyThuatMang.pdf` sau khi cập nhật. Kiểm tra chữ tiếng Việt, ảnh gói tin, chú thích và bảng số liệu trong PDF trước khi nộp.

### Checklist bàn giao

- [ ] **M1** — Sơ đồ luồng đầy đủ, ảnh luật, cặp Query/Response, kết quả trình duyệt, tệp bắt gói đã lọc và bảng phân tích.
- [x] **M2** — Đã có bốn phương án, năm tiêu chí và lý do chọn DNS proxy.
- [ ] **M3** — Ít nhất bảy kỹ thuật riêng có kết quả thật, bằng chứng và biện pháp đối phó hoặc lý do chấp nhận rủi ro.
- [ ] **M4** — Giữ số liệu CPU, RAM, DNS và API đã có. Bổ sung ít nhất 30 mẫu từ Dashboard, thống kê và các lượt lỗi.
- [ ] **M5** — Đủ ba kịch bản, hành vi mong đợi, quan sát, thời gian phục hồi và phạm vi xác nhận sự kiện.
- [ ] **M6 và F1** — Giữ bằng chứng xử lý lệch giờ, bổ sung số đo một giờ và kết luận theo ngưỡng.
- [ ] **Bản nộp** — Kiểm tra liên kết, loại dữ liệu riêng tư và xuất lại PDF đúng tên.

