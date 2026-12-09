# TV2 — kết quả profiler và đối chứng đồng hồ 08/12/2026

## Kết luận hiện tại

Môi trường VM đang có sai lệch đáng kể giữa UTC và các đồng hồ đo duration.
Đã tái hiện helper replacement, nhưng stack chưa xác định một lời gọi duy nhất
gây mất ổn định. Không kết luận WTS, CPU, backend hoặc VirtualBox là nguyên nhân
duy nhất. Chưa đạt usage một giờ, M5, native grace/fallback hoặc release cuối.

[Dữ liệu JSON đầy đủ](TV2-system-profile-2026-12-08.json) và
[19 snapshot stack không locals](TV2-system-profile-stacks-2026-12-08.txt).

## Quan sát trực tiếp

- Binary đã cài thuộc lượt WTS `d165b48dfa381b5a632f4a3dbc6ed27df466e88cd04731fda844b0009ce9f71f`;
  profiler không rebuild hay thay runtime.
- Service PID 7468 giữ nguyên. Các helper PID quan sát theo thứ tự:
  11624 → 800 → 7228 → 3520 → 7656. Initial helper 0 khi chưa trở lại Child
  được ghi riêng, không tính là một lần replacement ngoài dự kiến.
- Tuổi status snapshot tính bằng UTC/mtime có mẫu tới **18,359s**. Stack service
  tại lượt capture tương ứng đang ở `Event.wait` trong runtime; helper PID cũ
  đã không còn mở được. Status được đọc trước discovery/dump, nên stack có thể
  phản ánh thời điểm đã phục hồi; không suy từ đó rằng service không từng chặn.
- NIC diagnostic ngắt **605,029s theo host timer**, đã bật lại và xác nhận
  `cableconnected1="on"`. Đây không phải M5 pass: API đã offline từ refresh mơ hồ
  của lượt trước, không có online preflight hoặc phép đo usage/UUID trong lượt này.
- W32Time đang stopped, VBoxService running. Các phép đọc clock không thay đổi
  hai service, không đặt UTC hay chỉnh frequency. Chưa xác định tác nhân gây
  sai lệch; không coi trạng thái hai service là chứng minh quan hệ nhân quả.

## Đối chiếu đồng hồ

| Điều kiện | QPC elapsed | GetTickCount64 elapsed | UTC elapsed |
|---|---:|---:|---:|
| Probe 61 mẫu trong lượt chẩn đoán | 74,780s | 74,781s | 47,230s |
| Native UTC probe 21 mẫu trong lượt chẩn đoán | 38,698s | 38,703s | 40,238s |
| Host, 61 mẫu, NIC VM đã bật/profiler đã dừng | 60,117s | 60,125s | 60,116s |
| VM, 61 mẫu, NIC đã bật/profiler đã dừng | 60,148s | 60,156s | 65,497s |

Hai baseline cuối dùng trực tiếp `QueryPerformanceCounter`/frequency, không
phụ thuộc implementation `time.monotonic` của Python. UTC được đối chiếu qua
Python, `GetSystemTimeAsFileTime` và `GetSystemTimePreciseAsFileTime`; các API UTC
native cũng ghi nhận sai lệch. Probe 61 mẫu là 60 lần sleep yêu cầu 1s; không
giả định scheduler luôn thức đúng hạn, và không ngoại suy sai số một phút
thành số đo một giờ. API time-adjustment cho thấy correction đang bật và giá
trị thay đổi trong probe; dữ liệu chưa chỉ ra nguồn điều chỉnh.

Lượt profiler ban đầu dùng dump có thể pause process và chưa đo riêng overhead.
Không dùng thời gian của lượt đó làm benchmark. Profiler source cho lần sau
đã chuyển `--nonblocking` và ghi duration/return code từng dump; CLI đã xác nhận
hỗ trợ tùy chọn. Hai baseline clock cuối không chạy profiler.

## Môi trường và bước tiếp theo

VM hiện tại có một vCPU/4 GiB, VirtualBox 7.2.22 r175245, paravirtualization
Hyper-V; host có Windows hypervisor. Windows 11 VM yêu cầu ít nhất hai virtual
processors và 4 GB RAM theo [Microsoft](https://learn.microsoft.com/en-us/windows/whats-new/windows-11-requirements).
[Oracle mô tả khả năng xung đột VirtualBox/Hyper-V](https://docs.oracle.com/en/virtualization/virtualbox/7.2/user/Troubleshooting.html),
nhưng tài liệu đó không chứng minh root cause của ca này. Log VBox lịch sử có
time-lag/heartbeat gaps; có thể gồm thời gian host sleep, chưa tương quan chính
xác với từng lỗi đang đo. Giữ nguyên bảo mật host.

1. Chọn Windows lab/VM được hỗ trợ để đối chứng; chạy probe chỉ đọc trước:
   `python scripts/tv2_clock_probe.py > clock-probe.jsonl`.
2. Nếu chỉ có VM hiện tại, cần điều tra riêng clock correction/scheduling bằng
   phép thử có kiểm soát; chưa chạy lặp campaign dài hay nới ngưỡng để lấy pass.
3. Khi môi trường ổn định, dùng preflight fresh Parent code cho đúng device nếu
   refresh mơ hồ, giữ dữ liệu/ACK và đo lại. Không replay refresh hoặc xóa marker
   để bỏ qua trạng thái re-enroll.
4. Chỉ sau khi telemetry đều và không có replacement ngoài dự kiến mới tiếp tục
   usage ≥3600s, sai số ±30s, NIC/API mỗi pha ≥600s, UUID/ACK và native grace/fallback.

Probe mới dùng stdlib, chỉ đọc clock và adjustment state. Native smoke 3 mẫu
trên host và VM đã thoát 0; source profile/clock đã qua kiểm tra cú pháp.
278 regression trước đó vẫn thuộc mã agent/server đã kiểm thử, không thay thế
những phép nghiệm thu còn mở.
