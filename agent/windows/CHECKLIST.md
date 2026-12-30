# Checklist tích hợp trên Windows

Checklist tập trung vào tác động thật trên máy trẻ. TV2 chủ trì môi trường Windows; TV1 đối chiếu API, ACK và DNS resolver; TV3 đối chiếu Tray, Dashboard và thông báo cho người dùng. Các ca Backend/giao diện đầy đủ nằm trong [hướng dẫn triển khai toàn hệ thống](DEPLOYMENT.md).

Ghi mỗi ca: commit, Windows build, account/SID, adapter, steps, expected, actual,
pass/fail/blocked, link evidence. Chỉ dùng VM lab và app thử nghiệm không chứa dữ liệu cần lưu.

B05 service/helper/IPC/app enforcement đã chạy riêng trên VM; xem [bằng chứng B05](../../docs/evidence/B05-windows-service-2026-12-06.md). B06–B10 đã tích hợp và có bản đóng gói. Các dòng dưới là ca nghiệm thu toàn luồng; chỉ đánh dấu khi có quan sát thực tế tương ứng.

- [x] [Windows] Service LocalSystem Session 0, helper đúng Child SID/session; foreground/idle đúng phiên.
- [x] [Windows + source/tests] Tray công khai; thiếu icon thì dừng; không title/URL/nội dung trong telemetry.
- [x] [Windows + protocol tests] Từ chối SID/PID khác, stale timestamp, oversized/invalid/replay IPC.
- [x] [Core/tests + Windows restart] Counter giữ quota qua restart; idle/locked không được tính như active.
- [ ] [Hardware] Sleep/resume S3 trên phần cứng thật.
- [x] [Windows] Kill helper: degraded, supervisor tạo helper mới; không giả usage bằng 0 hoặc đoán khoảng thiếu.
- [x] [Windows] Native LOCK_SESSION có WTS xác nhận trước ACK, 3,620s trên binary đã ghi hash.
- [ ] [Windows] Fallback sau 2s đã có mã/guard/test; còn cần binary mới xác nhận WTS DISCONNECTED và ACK SESSION_DISCONNECTED, không suy từ unit thành native pass.
- [x] [Windows] App Parent/System được giữ; demo đổi tên vẫn bị chặn bằng SHA-256.
- [x] [Tray tests + status] Có reason code và người đặt luật trong thông báo block.
- [x] [Unit/live TLS] Expiry, replay/crash/lost ACK không tạo tác động muộn hoặc kéo dài grant.
- [x] [Windows + DNS tests] DNS UDP/TCP hai family, domain boundary, cache, timeout và socket ownership.
- [x] [Windows] SafeSearch qua nslookup/Windows stub và Edge: Filtering on có khóa cho `www.google.com`.
- [x] [DNS rule tests] Protected allowlist trường học/111/cứu hộ; không coi lookup miền giả là network pass.
- [x] [Driver tests + elevated VM transactions] Preflight/rollback; DHCP/static DNS được khôi phục, không forward loopback.
- [x] [Windows] Install → enroll → stop/restart → demo → DELETE ACK → uninstall DNS restore → reinstall cùng device.
- [ ] [Platform] Windows reboot hoàn toàn không giám sát: `/r` đã kẹt, phải cold start; autostart sau phục hồi đã quan sát.
- [x] [Windows] 30 policy samples ≤60s và 30 command samples <5s.
- [ ] [Windows] Native khóa ngoài lịch sau grace ≤5s; ca riêng đang chuẩn bị.
- [ ] [Windows] Usage sai số ≤±30s trong đủ một giờ active; cả hai campaign 08/12 dừng trong pha mất NIC, chưa đạt. Bản WTS đã cài, lượt cuối ghi 273,655s/264s và helper thay; đang cần stack service lúc chặn.
- [x] [M4] Đủ 30 mẫu mỗi pha CPU/RAM/DNS và policy; ghi rõ giới hạn/đường đi khác nhau và raw samples.
- [ ] [M5] Hai outage 10 phút và đối chiếu backlog sau reconnect; chiến dịch đã thất bại, cần chạy lại sau stability probe. Service kill/recovery riêng đã quan sát 52,363s trên bản cũ.
- [x] [M6] Thật sự lùi UTC 3h, không cộng usage khi suspect, có CLOCK_SUSPECT event; khôi phục/đối chiếu server.

Kết quả và hash binary đã thử: [bàn giao Windows Agent](../../docs/evidence/TV2-handoff-2026-12-07.md). Các lỗi còn mở sau đó xem ở [tiến độ chung](../../docs/management/PROGRESS.md).
Các ô có nhãn test chỉ chứng minh phạm vi unit/integration tương ứng; không thay bằng chứng hardware/network.

Các ca T01–T23 đầy đủ xem PROJECT_BRIEF mục 10. Mock không thay bằng chứng Windows/network.
