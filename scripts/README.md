# Scripts — OpenGuard Kids (OGK)

Thư mục này chứa các công cụ dòng lệnh dùng để kiểm tra cấu trúc repo, khởi tạo môi trường lab, build/đóng gói/cài đặt Windows Agent, đo đạc thực nghiệm M1–M6 và chạy nghiệm thu trên máy ảo VirtualBox.

> **Lưu ý về tổ chức với `agent/tests/` và `server/tests/`:**
> Các bài kiểm thử tự động an toàn (không cần quyền Quản trị, cô lập bằng mock/`tmp_path`, chạy bởi `pytest`) nằm trong `agent/tests/` và `server/tests/`. Các script đo đạc thực tế (bind cổng 53, đổi DNS, cài/gỡ Windows Service, thao tác trên VM VirtualBox) được tách riêng vào `scripts/` để tránh vô tình tác động lên máy cá nhân hoặc CI khi chạy `pytest`.

Xem quy trình chạy toàn hệ thống tại [Hướng dẫn triển khai và kiểm thử](../agent/windows/DEPLOYMENT.md) và [Hướng dẫn thực nghiệm M1–M6](../docs/guides/HuongDanThucNghiemM1-M6.md).

---

## 1. Công cụ chung và xuất báo cáo (4 file)

| Tệp | Chức năng |
| :--- | :--- |
| `check_structure.py` | Kiểm tra cấu trúc thư mục, 6 tài liệu bắt buộc, 9 ảnh tham chiếu và toàn bộ liên kết Markdown nội bộ (chạy trong CI). |
| `export_calendar.py` | Xuất lịch làm việc từ [docs/management/PHAN_CONG.md](../docs/management/PHAN_CONG.md) ra tệp iCalendar (`.ics`). |
| `build_baocao_docx.py` | Tạo tệp báo cáo tổng hợp `docs/BaoCao.docx` bằng thư viện chuẩn Python (OOXML) kèm sơ đồ PNG. |
| `export_m1_m6_pdf.py` | Xuất phụ lục kỹ thuật [docs/BaoCaoKyThuatMang.md](../docs/BaoCaoKyThuatMang.md) sang `docs/BaoCaoKyThuatMang.pdf` chuẩn A4. |

---

## 2. Khởi chạy lab, build/đóng gói và cài đặt Windows Agent (13 file)

| Tệp | Chức năng |
| :--- | :--- |
| `init_project_lab.py` | Khởi tạo thư mục lab HTTPS (`ca.pem`, chứng chỉ server, khóa Ed25519, SQLite, tài khoản Parent/`child-view`, `network.json`). |
| `quick_start_lab.ps1` | Tạo venv, build Dashboard ở chế độ API, chạy migration và khởi động Backend HTTPS tại `https://127.0.0.1:8443`. |
| `build_windows_agent.ps1` | Build bộ đóng gói PyInstaller onedir `runtime/dist/OpenGuardKids/OpenGuardKids.exe`. |
| `requirements-windows-build.txt` | Danh sách gói cố định phiên bản (PyInstaller) phục vụ build Agent Windows. |
| `package_windows_agent.py` | Đóng gói bản build Agent kèm các script cài/gỡ công khai và `manifest.json` thành tệp ZIP phát hành. |
| `README-WINDOWS-RELEASE.txt` | Tệp hướng dẫn đi kèm bên trong gói ZIP phát hành Windows Agent. |
| `detect_dns.ps1` | Dò chỉ đọc adapter mạng và DNS upstream phi-loopback (hỗ trợ `-DnsUpstream`). |
| `diagnose_ogk_dns.ps1` | Chẩn đoán chỉ đọc trạng thái dịch vụ, DNS adapter, cổng 53 và kiểm tra phân giải `example.org` / `example.com`. |
| `install_agent.ps1` | Cài đặt dịch vụ `OpenGuardKidsB05`, thiết lập ACL thư mục, cấu hình DNS và tùy chọn quản trị DoH. |
| `quick_install_agent.ps1` | Lệnh cài nhanh gọi `install_agent.ps1` và tiếp nối bước ghép thiết bị `enroll_agent.ps1`. |
| `enroll_agent.ps1` | Ghép thiết bị Windows vào Backend bằng mã 8 ký tự dùng một lần rồi khởi động dịch vụ. |
| `uninstall_agent.ps1` | Dừng dịch vụ, khôi phục cấu hình DNS gốc từ bản sao lưu và gỡ `OpenGuardKidsB05`. |
| `quick_cleanup.ps1` | Gọi nhanh `uninstall_agent.ps1` để khôi phục DNS và gỡ Agent sau khi thử nghiệm. |

---

## 3. Công cụ đo đạc, fixture demo và kiểm chứng M1–M6 / F2 (4 file)

| Tệp | Chức năng |
| :--- | :--- |
| `windows_demo_app.py` | Mã nguồn ứng dụng mẫu vô hại (`OGKDemo.exe`) dùng thử tính năng chặn ứng dụng theo tên/SHA-256 và quay demo. |
| `ogk_lab_observer.py` | Công cụ đo M4/M5/M6 (chỉ dùng thư viện chuẩn Python): `watch` (ghi `status.json` mỗi 250 ms), `snapshot`/`verify` (đối chiếu UUID outbox), `stats` (tính mean/p50/p95/max). |
| `f2_dns_lab.py` | Kiểm chứng lọc 50 miền chặn cứng và 20 miền giáo dục qua listener UDP/TCP IPv4/IPv6 cổng 53 cục bộ (không đổi DNS Windows, không ra Internet). |
| `m3_loopback_lab.py` | Thử nghiệm cục bộ đường vòng qua HTTP proxy cho báo cáo [M3](../docs/evidence/M3/bypass-results.md) (không đổi cấu hình Windows). |

---

## 4. Bộ harness nghiệm thu tự động trên máy ảo VirtualBox `OGK-TV2-Win11` (20 file)

> **Cảnh báo:** Nhóm script dưới đây chỉ dành cho **máy ảo lab dùng một lần (`OGK-TV2-Win11`)** do có thao tác cài/xóa service, đổi DNS, ngắt NIC ảo, khóa phiên và chạy kéo dài. Không chạy trực tiếp trên máy cá nhân. Một số module (`tv2_lab_preflight.py`, `tv2_vm_lifecycle.py`, `tv2_trace_logs.py`) đồng thời được kiểm thử đơn vị trong `agent/tests/`.

### Mốc B05 (3 file — tham chiếu [agent/windows/B05.md](../agent/windows/B05.md))
- `install_b05.ps1`: Cài dịch vụ B05 từ Python source trên VM lab.
- `uninstall_b05.ps1`: Dừng và gỡ dịch vụ B05 trên VM lab.
- `b05_vm_acceptance.py`: Script nghiệm thu tự động LocalSystem cho mốc B05.

### Mốc B06–B10 & tái lập bằng chứng VM (17 file)
- `setup_tv2_vm_lab.ps1`: Điểm khởi chạy tổng trong VM (`-Rebuild`, `-StabilityOnly`, `-ExtendedOnly`, `-CampaignOnly`, `-FinalChecksOnly`, `-ProfileOnly`).
- `tv2_lab_backend.py`: Backend HTTPS cục bộ dùng riêng trong VM nghiệm thu.
- `tv2_lab_preflight.py`: Tái ủy quyền (re-enroll) thiết bị lab hiện có mà không lặp refresh token, đối chiếu bảo toàn dữ liệu.
- `tv2_vm_acceptance.py`: Nghiệm thu tổng hợp Agent trên VM (enrollment, policy, usage, chặn app, DNS/SafeSearch, đo hiệu năng & độ trễ).
- `tv2_extended_acceptance.py`: Kịch bản đo dài hạn (usage liên tục, ngắt NIC, dừng API).
- `tv2_vm_campaign.py`: Chuỗi chạy cố định kết hợp stability → latency → đo dài hạn → final checks.
- `tv2_vm_final_checks.py`: Kiểm tra native lịch khung giờ, grace 60 giây và khóa dự phòng WTS.
- `tv2_vm_lifecycle.py`: Kiểm tra vòng đời B10 (giữ trạng thái, gỡ/khôi phục DNS, cài lại và khởi động lại).
- `tv2_stability_probe.py`: Đo ổn định 5 phút không gây lỗi (kiểm tra PID, tuổi telemetry, timing từng chặng).
- `tv2_profile_lab.py`: Thu thập Python stack trace định kỳ của các tiến trình thuộc lab (không ghi biến cục bộ).
- `tv2_trace_logs.py`: Đọc nối tiếp timing trace qua các tệp log xoay vòng (`RotatingFileHandler`).
- `tv2_bypass_probes.py`: Bộ phép thử 9 tình huống đường vòng M3 (DNS trực tiếp, DoH, DoT, IP trực tiếp, quyền service/ACL/cổng 53, kill helper, tài khoản khác).
- `tv2_clock_probe.py`: Công cụ chỉ đọc hiệu chuẩn độ lệch giữa UTC và đồng hồ đơn điệu (QPC/tick) phục vụ chẩn đoán M6.
- `observe_tv2_vm.py`: Đọc tiến trình công khai từ VM qua một phiên `VBoxManage guestcontrol`.
- `watch_tv2_extended_acceptance.ps1`: Script phía máy host theo dõi lượt chạy VM và điều phối ngắt/bật NIC ảo theo kịch bản.
- `windows_dns_lab.py`: Kiểm thử giao dịch sao lưu/áp dụng/khôi phục DNS adapter trên VM (chỉ chạy khi truyền `--execute-lab`).
- `windows_process_lab.py`: Kiểm tra thực thi chặn tiến trình trong phiên Child trên VM.
