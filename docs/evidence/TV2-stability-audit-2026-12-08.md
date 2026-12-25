# TV2 — điều tra ổn định và fallback, 08/12/2026

Trạng thái: **chưa nghiệm thu native; chưa chốt release mới**. Baseline đọc lúc
bắt đầu là `500dda6`. Những thay đổi mô tả dưới đây đang ở working tree.

## Bằng chứng đã kiểm tra

- `runtime/tv2-extended-acceptance.json`: `passed: false`, lỗi
  `No stable 120-second service/helper window after baseline`. Log kèm theo có
  TLS timeout/RemoteDisconnected và nhiều lần tạo helper mới.
- `runtime/tv2-extended-four-minute-helper-stall.json`: lượt trước chỉ khoảng
  276,8s/268s credited rồi dừng khi helper đổi PID. Không thay cho 3600s.
- Đọc lại `C:\lab\tv2-profile-stacks.log` từ VM: các snapshot service/pipe đang
  wait; helper chỉ lộ main thread trong Qt event loop. Không đủ để kết luận
  SHA-256, Qt hay backend là nguyên nhân gốc.
- Probe `runtime/probe-qt-thread.py` trên CPython 3.13.17 trong VM trả
  `ipc_is_background: true`; receiver chạy trên main thread. Chưa chứng minh
  mọi đường IPC đều ổn định dài hạn.
- Helper log đã lưu có `WaitNamedPipe` error 121. Không có trace đầy đủ từng
  chặng của lượt lỗi cũ, vì vậy nguyên nhân gốc vẫn chưa được xác nhận.

## Thay đổi để kiểm chứng và khắc phục

- Timing cho helper collection/IPC, service IPC/session/counter/enforcement,
  HTTPS; có PID, thread, sample age và thời lượng. Không log body/token/URL.
  Slow operation từ 500ms được ghi; `timing_trace` chỉ bật toàn bộ trong probe.
- Worker Qt bắt exception bất ngờ, phát tín hiệu lỗi để owner xóa single-flight
  flag và còn poll lại được. Test tái hiện một failure rồi recovery; chưa gán
  lỗi này là nguyên nhân gốc của sự cố VM.
- Fallback monotonic 2s, recheck LocalSystem 0, Child SID/token session, tài
  khoản không thuộc Administrators và trạng thái active trước native request.
  Chỉ ghi `SESSION_DISCONNECTED` sau WTS xác nhận đúng account; phân biệt
  `SESSION_LOCKED`, kiểm tra expiry và khôi phục sau crash mà không lặp action.
- Parent history API trả `result_code` cho Dashboard; create/poll command
  envelope giữ nguyên. Harness final checks có ca suspend đúng helper lab,
  yêu cầu native disconnect/ACK <5s và luôn cố gắng resume/clear manual lock.

## Kiểm tra và giới hạn

Đã chạy snapshot hồi quy 256 tests đạt (198,95s, 9 deprecation warnings).
Sau bổ sung API/result recovery, một lượt 257 passed/1 failed đã bắt được việc
POST command thêm field không tương thích với envelope cũ; đã sửa để chỉ GET
history Parent có field mới. Lượt toàn bộ kế tiếp bị GuestControl read timeout,
không được tính là pass. Snapshot focused cuối đạt **35 passed, 0 skipped**,
40,67s: coordinator, native guards (mock), helper, Qt poll recovery, command
effects, Parent command API và live HTTPS/WSS. Log:
[TV2-focused-regression-2026-12-08.txt](TV2-focused-regression-2026-12-08.txt).
PowerShell parser, compileall Python và `git diff --check` không phát hiện lỗi
cú pháp/whitespace (Git có thông báo chuyển LF/CRLF cho script PowerShell).

Đã build candidate PyInstaller onedir bằng CPython 3.13.17 trong VM và đóng
gói riêng, không thay ZIP 07/12. Artifact:
`runtime/releases/OGK-TV2-Candidate-2026-12-08.zip`, 54.775.891 byte,
874 file công khai. SHA-256 ZIP:
`0ba85c9faf80dbfec6aeb93a8a72276fd4d07f99487f197e9a10944641250950`.
Executable:
`0eeb2a4be6e4f41537e78a0c56cc86e6225e6941454214783f47c48431f0ecfb`.
Package script kiểm tra CRC/hash từng file; hash ZIP sau copy về host khớp.
[Metadata và source hashes](TV2-candidate-build-2026-12-08.json).
Entry point `OpenGuardKids.exe --help` chạy được trong VM. Candidate **chưa
được cài/chạy service/helper hoặc nghiệm thu native**, không gán các số đo
binary cũ cho nó.

Host `.venv` thực tế là PyPy 3.11, thiếu jsonschema/cryptography; không dùng
collection error của môi trường đó để đánh giá mã. Test chạy trong VM CPython.

VM được khởi động headless, nhưng chưa có interactive user (`query user` trả
`No User exists`). GuestControl ogklab nhận `Access is denied` khi chạy task
SYSTEM. Đã yêu cầu người dùng đăng nhập và chạy setup nâng quyền; chưa có phiên
Child để lấy trace mới hoặc chạy nghiệm thu native. Không tự đánh dấu các ca
đang phụ thuộc này là đạt. S3 phần cứng, reboot không giám sát, M5/usage một giờ
và lifecycle trên binary mới vẫn còn mở.

## Lượt chạy tiếp theo

Trong VM, chạy PowerShell nâng quyền:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "\\VBOXSVR\ogk\scripts\setup_tv2_vm_lab.ps1" -Rebuild -StabilityOnly
```

Chuyển sang Child và giữ phiên mở. Kết quả là
`C:\lab\tv2-stability.json`; probe 300s yêu cầu cùng PID service/helper,
source measured, online, telemetry <=5000ms, đủ mọi timing stage; tự phục hồi
cấu hình trace sau chạy. Không chạy build/pytest/profiler trong cửa sổ đo.
Nếu fail, dùng raw timing để sửa đúng chặng rồi đo lại. Nếu đạt, chạy
`-ExtendedOnly` + host watcher hiện có và `-FinalChecksOnly`.

Chỉ đóng gói release cuối khi đủ số đo/ca native trên cùng binary, có SHA-256,
manifest và review. Các số đo/ZIP 07/12 vẫn được giữ làm bằng chứng lịch sử.

## Cập nhật sau đăng nhập Child

Đã quan sát Child Session 2 active lúc 08:28 và ogklab disconnected. Lượt probe
08:19 đã hết chờ trước đó, ghi 9 lỗi `ReenrollmentRequired` và chưa có sample
đo; đây là lỗi readiness/credential, không phải kết luận đo helper dưới tải.
[Kết quả thô](TV2-stability-wait-failure-2026-12-08.json) xác định binary đã cài
là `2e0d4fda618c01b6b3387b1496ff3b04364ba2d2661a16be69e2f752ef0e2457`.

Đã thêm `tv2_lab_preflight.py` vào harness stability: dừng agent, khởi động lại
backend lab cùng DB/CA, cấp mã Parent mới, re-enroll đúng device, đối chiếu
usage và event/request rows giữ nguyên rồi mới bật trace/start service.
Không xóa marker refresh để thử lại token cũ. Test bảo toàn rows đạt 1/1;
preflight mới chưa chạy native. Người dùng chỉ cần lặp setup `-StabilityOnly`
với quyền admin rồi chuyển lại Child; thay đổi này không cần `-Rebuild`.

## Kết quả trace và tối ưu enforcement

[Baseline 300s](TV2-stability-baseline-2026-12-08.json) trên binary `2e0d4f...`
giữ PID service/helper, max telemetry age 148ms; CPU hai process 24,86% một
core, enforcement p50 265,025ms. Có 6 timeout mạng trong khoảng log được thu,
bao gồm startup, nên không kết luận HTTPS hoàn toàn không lỗi.

[Probe chỉ đọc](TV2-enforcement-hash-profile-2026-12-08.json) xác nhận mỗi scan
hash 67.882.352 byte qua 19 process, mất 215,7–258,7ms. Cache discovery có TTL
5s, bound 512 và key process identity/metadata đã được thêm; native executor
vẫn rehash và xác thực handle trước kill. Hồi quy cache/pinning/refresh/live TLS:
[37 passed](TV2-cache-tls-regression-2026-12-08.txt).

Người dùng build `e28e8a1162e0cf5c38e6cd998df906ece9f106c2ef71e6cf9cc2e0909118ad0e`
bằng `-Rebuild -StabilityOnly`. [Lượt mới](TV2-stability-cache-2026-12-08.json)
đạt 300,357s, PID không đổi, telemetry max 275ms; CPU 7,42% một core. Trong
phần log còn giữ, enforcement p50/p95 24,326/176,031ms và helper IPC p95
10,594ms. Đây là so sánh hai trace ngắn, không phải benchmark CPU triển khai
hay nghiệm thu sai số usage: pha cuối lượt mới có idle, và log rotation làm
một số stage chỉ còn 123–124 mẫu dù đo đủ 300s.

Collector tiếp theo đọc đủ suffix qua log rotation, có cờ trace_complete và
kiểm tra tuổi status snapshot. Các lỗi HTTPS được phân loại connect/send/
headers/body với route label tĩnh, không có ID/query/body. Test collector 2/2
đạt. Những thay đổi này thuộc harness, không thay binary đã đo.

Campaign một giờ/native chưa được bắt đầu bởi lệnh StabilityOnly. Sau lượt
ngắn này chỉ cần setup `-CampaignOnly`, rồi trở lại Child; watcher host đã
chuẩn bị. Không suy ra M5/grace/fallback native đạt từ hai lượt trace ngắn.

## Campaign sau tối ưu: thất bại, đang kiểm tra bản sửa WTS

[Campaign](TV2-campaign-before-wts-fix-2026-12-08.json) đã chạy trên `e28e8a...`:
stability và 30 mẫu latency qua, nhưng [phép đo mở rộng](TV2-extended-before-wts-fix-2026-12-08.json)
dừng với `Missing service telemetry` trong pha mất NIC, trước pha mất API.
Bản ghi usage cuối: 577,315s elapsed, 535s credited; không đạt một giờ hoặc ±30s.
Service PID 10236 giữ nguyên; helper đã bị thay. Watcher khôi phục NIC khi kết thúc lỗi.

Trace ghi `service.session` tới 7.150,898ms và 9.503,215ms, đồng thời helper stale
và HTTPS timeout kéo dài. Mã nguồn [pywin32 b312](https://github.com/mhammond/pywin32/blob/b312/win32/src/win32tsmodule.cpp)
gọi các API WTS này mà không nhả GIL. Đây là cơ chế có bằng chứng cần kiểm chứng
trên binary mới, chưa phải kết luận bản sửa đã giải quyết toàn bộ sự cố VM.

Bản sửa trong source dùng `ctypes.WinDLL` để nhả GIL, fast path console chỉ cho
helper còn sống đã xác thực, và kiểm tra lock WTS nền thay vì chặn mỗi telemetry
tick. Thông báo native vẫn quyết định lock; trạng thái unknown/secure desktop
không được dùng làm bằng chứng ACK locked. Khi launch hoặc fallback vẫn kiểm tra
lại Child SID/session/token và loại tài khoản admin. Native smoke kiểm tra ABI,
buffer/handle ownership và đối chiếu với pywin32 đạt; 30 test tập trung đạt.
Chưa build/cài hoặc chạy nghiệm thu native bản sửa này.

Full suite báo 278 passed nhưng tiến trình thoát mã `0xC0000409` sau phần tổng kết;
không ghi nhận cả lượt là pass. Tách riêng: core/server 256 passed, tray state
18 passed, cả hai exit 0. Request queue riêng tái hiện lỗi thoát sau 4 passed.
Fixture Qt đã được sửa thành session scope, hủy RequestDialog native trước
QApplication để tránh wrapper còn sống lúc interpreter shutdown. Nhóm Qt
23 passed, exit 0; sau đó [toàn bộ 278 tests](TV2-wts-regression-2026-12-08.txt)
đạt trong 115,17s, 9 cảnh báo deprecation, exit 0. Các kết quả này kiểm tra source;
campaign tiếp theo cần `-Rebuild -CampaignOnly` để thử đúng binary có sửa WTS.

## Đã cài WTS và đo ngắn trên Child

Người dùng build/cài binary `d165b48dfa381b5a632f4a3dbc6ed27df466e88cd04731fda844b0009ce9f71f`.
[Lượt đầu](TV2-wts-child-readiness-timeout-2026-12-08.json) timeout chờ Child/readiness,
chưa vào đo. Transcript lần kế tiếp lúc 16:19 dùng `-StabilityOnly`; Child console
active và [probe](TV2-stability-wts-2026-12-08.json) đạt **300,948s**, PID 1636/3516
không đổi, max effective telemetry age **1016,04ms**, CPU **7,77% một core**.
Trace đủ stage, không bị mất do rotation, cấu hình trace được phục hồi.
Log vẫn có 10 sync TimeoutError; không kết luận HTTPS hoàn toàn hết lỗi hoặc
toàn bộ nguyên nhân VM đã xử lý. Campaign dài chưa bắt đầu trên binary này;
bước tiếp theo chỉ cần `-CampaignOnly`, không build lại, rồi chuyển Child.

## Campaign WTS vẫn thất bại trong NIC outage

[Campaign bắt đầu 16:29:47](TV2-campaign-wts-failure-2026-12-08.json) trên `d165b48...`
qua stability (CPU 7,66%, max effective telemetry age 1145,23ms) và 30 latency.
Warm-up có một lần mất readiness rồi trở lại đúng PID 7468/6260, sau đó đủ 120s;
không coi riêng lần reset readiness đó là helper replacement.

[Extended](TV2-extended-wts-failure-2026-12-08.json) vẫn dừng với
`Missing service telemetry` trong pha NIC outage, trước pha dừng API. Bản ghi
usage cuối là 273,655s/264s; service PID 7468 giữ nguyên nhưng helper đã thay.
Log còn có refresh HTTPS timeout và sau đó ReenrollmentRequired. Watcher đã
khôi phục NIC. Không coi WTS là nguyên nhân duy nhất hoặc coi bản sửa đã đạt.

Chẩn đoán tiếp theo cần stack service/helper/backend cùng timestamp khi status
quá hạn. Stack helper riêng (quyền Child, NIC diagnostic khoảng 3 phút) chưa đủ
xác định chặng service bị chặn; NIC đã được xác nhận on. Profiler SYSTEM đã được
bổ sung trigger status age/telemetry age, snapshot định kỳ 30s, tối đa 10 phút,
chỉ dump Python frames không locals. Chạy setup `-ProfileOnly` nâng quyền rồi
trở lại Child; không chạy lại campaign trước khi có bằng chứng chặng tiếp theo.

## Kết quả sau ProfileOnly

Đã thu 19 snapshot và hoàn tất NIC diagnostic 605,029s, khôi phục NIC. Service
giữ PID, helper có 5 PID khác nhau; snapshot wall age tới 18,359s. Đối chứng
đồng hồ khi profiler đã dừng/NIC đã bật: host QPC/UTC 60,117s/60,116s, VM
60,148s/65,497s. UTC native cũng ghi nhận lệch. Chưa xác định một lời gọi duy
nhất gây mất ổn định hoặc tác nhân điều chỉnh clock. Cần xác nhận trên môi
trường Windows lab được hỗ trợ, giữ nguyên tiêu chí nghiệm thu. Xem
[findings và giới hạn](TV2-clock-and-profile-findings-2026-12-08.md),
[raw data](TV2-system-profile-2026-12-08.json),
[stacks](TV2-system-profile-stacks-2026-12-08.txt).
