# OpenGuard Kids | Hướng dẫn thực nghiệm M1–M6

Dùng tài liệu này để thu thập đầy đủ bằng chứng thực tế còn thiếu và hoàn thiện [Báo cáo kỹ thuật hệ thống và mạng](BaoCaoKyThuatMang.md) theo [đề bài chính thức](DoAn_UD_QL_SD_PC_TreEm.pdf), mục 6 và mục 8, trang 10–11 (kèm phép đo một giờ cho F1 ở trang 6). Các ô trống trong [BaoCaoKyThuatMang.md](BaoCaoKyThuatMang.md) dành cho kết quả đo thực tế.

## Lộ trình

| Mục | Việc cần làm | Thời gian dự kiến |
|---|---|---:|
| M1 | Bắt cặp truy vấn và phản hồi DNS bằng Wireshark khi trình duyệt mở miền bị chặn | 15–30 phút |
| M2 | Kiểm tra lại bảng so sánh 4 phương án × 5 tiêu chí đã hoàn thiện | Đã đủ nội dung |
| M3 | Bổ sung bằng chứng đổi DNS adapter (Child) và VPN lab (nếu có) để đủ ≥ 7 kỹ thuật độc lập | 20–40 phút |
| M4 | Đo từ nút **Lưu** trên Dashboard đến khi Agent áp dụng đúng phiên bản, tối thiểu 30 mẫu | 20–40 phút |
| M5 | Đo phục hồi khi dừng API (có verify UUID) và khi mất mạng, tách thành hai lượt | 30–50 phút |
| M6 | Giữ bằng chứng đồng bộ giờ, đo thêm sai số sử dụng liên tục 1 giờ theo F1 | 60 phút |

**Thứ tự thực hành gợi ý** — Chuẩn bị → M4 → M5 dừng API → M6 → M1 → M3 → M5 mất mạng. Dự kiến 2,5–4 giờ, chưa tính cài đặt và xử lý sự cố.

## Chuẩn bị môi trường

### 1. Chọn mô hình

- **Một máy Windows thử nghiệm** chạy Backend, Dashboard và Agent. Dùng cho M4, M5 dừng API và M6. M1 và một phần M3 cần bật DNS trong lab.
- **Hai máy hoặc hai máy ảo** cho phép ngắt riêng đường mạng giữa Agent và Backend. Dùng cho M5 mất kết nối với máy chủ. Nên có một phiên quản trị độc lập để quan sát trong khi tài khoản Child vẫn hoạt động.
- **Demo** qua `run_demo.bat` chỉ mô phỏng giao diện. Các phép đo cần API và Agent thật.

> **Giới hạn của localhost.** Script lab mặc định dùng `https://127.0.0.1:8443`. Tắt Wi-Fi hoặc ngắt card mạng ảo vẫn có thể giữ được kết nối này. Nếu chuyển sang hai máy, cần địa chỉ máy chủ có thể truy cập từ máy trẻ, chứng chỉ khớp địa chỉ, CA, khóa ghim và cấu hình Agent tương ứng. Chỉ thử trong mạng lab. Không bỏ qua xác minh TLS.

### 2. Chuẩn bị thư mục và công cụ

Mở PowerShell bằng **Run as administrator** trên máy thử. Trong mỗi cửa sổ mới, chuyển về thư mục gốc `ogk-main` của dự án (thay đường dẫn theo máy của bạn):

```powershell
Set-Location -LiteralPath "<DUONG_DAN_TOI_OGK_MAIN>"
py -3.13 --version
node --version
npm.cmd --version
New-Item -ItemType Directory -Force -Path "docs\evidence\M1","docs\evidence\M3","docs\evidence\M4","docs\evidence\M5","docs\evidence\M6","runtime\measurements"
```

Dùng CPython 3.13 x64 và Node.js 20 trở lên. Giữ CSV thô, danh sách UUID và video chưa che thông tin trong `runtime\measurements`. Chỉ đưa các tệp đã kiểm tra vào `docs\evidence`. Không nộp mật khẩu, token, mã ghép, khóa riêng, cơ sở dữ liệu hoặc lưu lượng cá nhân.

### 3. Khởi động hệ thống thật

Nếu đã cài và ghép máy, chuyển đến bước 4. Xem [hướng dẫn triển khai Windows](../agent/windows/DEPLOYMENT.md) khi cần cấu hình chi tiết.

**Cửa sổ A — Backend.** Chạy từ thư mục gốc rồi giữ cửa sổ mở:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\quick_start_lab.ps1
```

Đợi `Application startup complete`. Script tạo `.venv`, cài thư viện, build Dashboard và khởi tạo lab HTTPS tại `%ProgramData%\OpenGuardKidsProjectLab` nếu chưa có. Lần chạy sau dùng lại dữ liệu lab cũ.

**Cửa sổ B — Dashboard qua Vite.** Mở sau khi A khởi động xong. Dùng CA của lab để Vite xác minh HTTPS:

```powershell
$lab = Join-Path $env:ProgramData 'OpenGuardKidsProjectLab'
notepad.exe "$lab\accounts.json"
Set-Location -LiteralPath .\dashboard
$env:VITE_API_MODE = 'api'
$env:OGK_DEV_API_TARGET = 'https://127.0.0.1:8443'
$env:NODE_EXTRA_CA_CERTS = Join-Path $lab 'ca.pem'
npm.cmd run dev -- --host 127.0.0.1
```

Mở `http://127.0.0.1:5173/api/v1/health` và xác nhận `status` là `ok`. Mở `http://127.0.0.1:5173`, dùng `parent_email` và `parent_password` trong tệp vừa mở. Đóng tệp tài khoản trước khi ghi hình.

**Cửa sổ C — Agent.** Tạo tài khoản Windows **Child** loại **Standard User** trong *Settings → Accounts → Other users*. Đăng nhập Child một lần để tạo hồ sơ. Chuyển lại tài khoản quản trị bằng *Switch user*.

Nếu cần build lại Agent, chạy các lệnh sau:

```powershell
py -3.13 -m venv .\runtime\agent-build-venv
.\scripts\build_windows_agent.ps1 -PythonExe .\runtime\agent-build-venv\Scripts\python.exe
Get-FileHash .\runtime\dist\OpenGuardKids\OpenGuardKids.exe -Algorithm SHA256
```

**Chọn một lệnh cài duy nhất** trên máy chưa có Agent:

```powershell
# Phương án A: Thử Agent không đổi DNS và không đổi chính sách DoH trình duyệt
powershell -ExecutionPolicy Bypass -File .\scripts\quick_install_agent.ps1 -ChildAccount Child -SkipDns -SkipBrowserDoh
```

```powershell
# Phương án B: Máy lab riêng có bật DNS & tự động tắt DoH Chrome/Edge có hoàn nguyên (mặc định của quick_install_agent.ps1)
Get-DnsClientServerAddress | Format-Table InterfaceAlias,AddressFamily,ServerAddresses -AutoSize
powershell -ExecutionPolicy Bypass -File .\scripts\quick_install_agent.ps1 -ChildAccount Child
```

Khi script hỏi mã ghép, vào **Trẻ & Thiết bị → Child Lab → Tạo mã ghép** và nhập mã 8 ký tự trong 10 phút.

### 4. Xác nhận sẵn sàng

Chuyển sang phiên Child để Agent có dữ liệu thật. Giữ phiên quản trị chạy Backend. Kiểm tra trong cửa sổ quản trị:

```powershell
Get-Service OpenGuardKidsB05
Get-Content "$env:ProgramData\OpenGuardKidsB05\status.json" -Raw |
    ConvertFrom-Json |
    Select-Object connectivity,applied_policy_version,dns_active,dns_filtering_active,measured_active_seconds,service_pid,helper_pid
```

- Dịch vụ ở trạng thái `Running`, có `applied_policy_version` và `service_pid`.
- Khi Child hoạt động, kiểm tra biểu tượng Tray, `helper_pid`, trạng thái `online` và `measured_active_seconds` tăng.
- M1 cần `dns_active = True` và `dns_filtering_active = True` trong phiên Child.

**Công cụ đo** — [ogk_lab_observer.py](../scripts/ogk_lab_observer.py) dùng thư viện chuẩn Python (không cần thư viện ngoài). Chế độ `watch` đọc trạng thái ~250 ms/lần; `watch` và `snapshot` chỉ tạo tệp mới (từ chối ghi đè). Đổi tên thành `-02`, `-03` cho lượt chạy kế tiếp.

## Tóm tắt lệnh chạy từng mục M1–M6

1. **M1 (Wireshark):** Tắt Secure DNS (DoH) trên hồ sơ trình duyệt thử nghiệm, thêm `example.com` vào *Lọc web → Chặn cứng (`hard_block`)*, chạy `Clear-DnsClientCache`, bắt trên *Npcap Loopback Adapter* với filter `dns.qry.name == "example.com"`, xuất gói và lưu 4 tệp trong `docs/evidence/M1/`.
2. **M3 (Bổ sung bypass):** Dùng tài khoản Child Standard thử sửa DNS của adapter mạng trong Windows Settings (chụp hộp thoại UAC nếu Windows hỏi quyền Admin, không nhập mật khẩu); lưu tổng hợp tại `docs/evidence/M3/bypass-results.md`.
3. **M4 (Dashboard → Agent ≥ 30 mẫu):**
   ```powershell
   py -3.13 .\scripts\ogk_lab_observer.py watch .\runtime\measurements\M4-agent.csv
   # Sau khi ghi lại version,click_s,applied_s vào docs/evidence/M4/policy-latency.csv:
   py -3.13 .\scripts\ogk_lab_observer.py stats .\docs\evidence\M4\policy-latency.csv |
       Tee-Object -FilePath .\docs\evidence\M4\policy-summary.txt
   ```
4. **M5 (API dừng + Verify UUID & Mất mạng):**
   ```powershell
   py -3.13 .\scripts\ogk_lab_observer.py watch .\runtime\measurements\M5-server.csv
   # Khi API đang tắt và Child đã tạo thêm hoạt động:
   py -3.13 .\scripts\ogk_lab_observer.py snapshot .\runtime\measurements\M5-server-pending.json
   # Bật lại API, đợi Agent online rồi chạy đối chiếu:
   py -3.13 .\scripts\ogk_lab_observer.py verify .\runtime\measurements\M5-server-pending.json
   ```
5. **M6 & F1 (Đo 1 giờ liên tục):**
   ```powershell
   py -3.13 .\scripts\ogk_lab_observer.py watch .\runtime\measurements\M6-usage.csv
   ```
   Duy trì tương tác liên tục trong 60 phút, đối chiếu đồng hồ bấm tay độc lập với `U1 − U0` (đạt F1 nếu `abs((U1 − U0) − T) ≤ 30 giây`), lưu bảng tổng hợp vào `docs/evidence/M6/usage-accuracy.csv`.

## Kết thúc, dọn dẹp và xuất lại PDF

1. Dừng công cụ quan sát bằng `Ctrl+C`, khôi phục luật lọc và hạn mức ban đầu.
2. Nếu cần gỡ Agent và khôi phục DNS:
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\quick_cleanup.ps1
   ```
3. Điền toàn bộ số đo thực tế và đường dẫn ảnh vào [BaoCaoKyThuatMang.md](BaoCaoKyThuatMang.md).
4. Xuất lại `docs/BaoCaoKyThuatMang.pdf` bằng 1 lệnh:
   ```powershell
   py -3.13 .\scripts\export_m1_m6_pdf.py
   ```
