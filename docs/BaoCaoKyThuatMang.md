# Báo cáo kỹ thuật hệ thống và mạng

OpenGuard Kids · Phụ lục M1–M6 · Đối chiếu ngày 27/12/2026

## Tình trạng bằng chứng

Theo [checklist bàn giao M1–M6](HuongDanThucNghiemM1-M6.md#checklist-bàn-giao), M2 đã đủ nội dung. Năm mục còn lại có kết quả từng phần. Ngày đối chiếu là ngày rà soát hồ sơ. Các số đo dưới đây thuộc từng lượt thử được dẫn nguồn.

| Mục | Kết quả đã ghi nhận | Nội dung còn thiếu |
|---|---|---|
| M1 | Kiểm thử NXDOMAIN và quan sát chặn miền trên Windows 11 | Ảnh luật, ảnh cặp truy vấn và phản hồi, ảnh trình duyệt, tệp bắt gói đã lọc và bảng phân tích gói thực tế |
| M2 | Bốn phương án, năm tiêu chí và lý do chọn DNS proxy | Đã đủ theo checklist |
| M3 | 5 kỹ thuật đã thử trên VM và 1 phép thử proxy HTTP cục bộ | Kiểm tra quyền đổi DNS của bộ điều hợp và xác nhận proxy hoặc VPN trong phiên Child |
| M4 | Có số liệu CPU, RAM, DNS và độ trễ tính từ API | Ít nhất 30 mẫu từ lúc nhấn Lưu trên Dashboard đến khi Agent áp dụng đúng phiên bản, thống kê và các lượt lỗi |
| M5 | Dịch vụ phục hồi sau 52,363 giây trong một lượt thử | Thời gian phục hồi và đối chiếu sự kiện sau hai ca riêng biệt, mất mạng và dừng máy chủ |
| M6 | Đã quan sát phản ứng khi lùi giờ và các lượt đếm ngắn | Đo đủ một giờ để đánh giá F1 và kiểm tra riêng khi máy ngủ rồi thức |

## M1. Luồng gói tin khi chặn tên miền

Khi trình duyệt dùng bộ phân giải của Windows và chưa có kết quả trong bộ đệm, Windows gửi câu hỏi DNS đến proxy của Agent trên địa chỉ loopback. Với luật chặn bắt buộc, proxy tự tạo phản hồi NXDOMAIN (RCODE 3). Trình duyệt không nhận được địa chỉ IP để mở kết nối mới qua đường phân giải này.

### Hình 1. Truy vấn và phản hồi cục bộ

```text
Trình duyệt → Windows stub resolver → DNS proxy cục bộ (cổng 53)
                                            ↓
                              Đối chiếu danh sách chặn
                                            ↓
Trình duyệt ← Windows stub resolver ← NXDOMAIN (RCODE 3)
```

| Bước | Thành phần | Dữ liệu và kết quả mong đợi |
|---|---|---|
| 1 | Trình duyệt | Yêu cầu phân giải sub.blocked.example.test qua hệ điều hành. |
| 2 | Windows | Gửi truy vấn loại A đến proxy. Có thể kiểm tra riêng loại AAAA cho IPv6. |
| 3 | DNS proxy | Tên miền con khớp luật chặn blocked.example.test. Không hỏi DNS bên ngoài. |
| 4 | Windows và trình duyệt | Nhận phản hồi có cùng mã giao dịch với câu hỏi, RCODE 3. Không có địa chỉ đích. |

### Bằng chứng kiểm thử

[Kiểm thử DNS](../agent/tests/test_dns_proxy.py) dùng truy vấn A qua bộ xử lý UDP, kiểm tra mã NXDOMAIN và danh sách lời gọi tới bộ phân giải ngoài rỗng. Ngày 24/12, cả 25 kiểm thử trong hai tệp test_dns_proxy.py và test_reports.py đều đạt. Hình 1 mô tả thiết kế. Chưa có ảnh bắt gói Wireshark hoặc tcpdump của phiên trình duyệt.

[Bản ghi kiểm thử Windows 11 ngày 14/12](evidence/E2E-fixes-2026-12-15.md) xác nhận DNS đã chặn miền trên máy thật. Bản ghi không kèm cặp gói để đối chiếu mã giao dịch và RCODE. Ảnh Edge ở M3 minh họa SafeSearch, một phép thử khác với chặn miền bằng NXDOMAIN.

### Cách thu bằng chứng còn thiếu

Trên máy thử, áp dụng luật chặn cho miền mẫu, dùng DNS hệ thống và phiên trình duyệt chưa lưu kết quả. Bắt trên giao diện loopback với bộ lọc hiển thị Wireshark `dns.qry.name == "sub.blocked.example.test"`. Giữ cả câu hỏi và câu trả lời, đối chiếu Transaction ID, địa chỉ, cổng, loại truy vấn và mã phản hồi. Chỉ đưa lưu lượng thử nghiệm vào ảnh.

### Kênh quản lý

Dashboard gửi chính sách qua HTTPS đến API. Agent tải và xác minh phiên bản đã ký, áp dụng tại máy trẻ rồi gửi trạng thái và sự kiện về máy chủ. Dashboard đọc kết quả từ API. Truy vấn DNS bị chặn được xử lý tại máy trẻ, không cần chờ Dashboard.

## M2. So sánh phương án chặn

| Phương án | Phạm vi và độ chính xác | Với HTTPS | Chi phí hiện thực | Đường vòng/giới hạn | Hiệu năng cần đánh giá |
|---|---|---|---|---|---|
| File hosts | Ánh xạ tên máy; khó biểu diễn rule động theo lịch/danh mục | Không đọc URL/path hay nội dung mã hóa | Thấp cho danh sách nhỏ; cần quyền sửa và khôi phục file | Resolver riêng, IP trực tiếp, quyền admin | Tra cứu cục bộ; cần đo khi danh sách lớn |
| DNS proxy cục bộ | Lọc theo tên miền và ranh giới nhãn; dùng chung catalog/quy tắc | Chặn ở bước phân giải; không thấy đường dẫn trang | Vừa; cần cache, UDP/TCP và restore adapter | DoH/DoT/VPN, cache, kết nối đã mở | Đo độ trễ truy vấn và CPU/RAM; số liệu hiện có ở M4 |
| HTTP(S) proxy | Có thể xử lý yêu cầu HTTP; mức quan sát HTTPS tùy cấu hình tunnel/giải mã | Tunnel không tự cung cấp URL/path bên trong TLS; giải mã cần cơ chế tin cậy riêng | Cao hơn, nhất là khi phải tương thích nhiều ứng dụng | Ứng dụng không qua proxy, pinning và giao thức khác | Cần đo chi phí trung chuyển/xử lý lưu lượng |
| Windows Filtering Platform (WFP) | Lọc luồng/kết nối ở các lớp mạng Windows; lọc nội dung cần thêm cơ chế | Không tự giải mã TLS | Cao; cần thiết kế filter, quyền và kiểm thử Windows | Kết quả phụ thuộc lớp lọc và quyền quản trị | Cần đo trên tải thực tế và kiểm tra ảnh hưởng hệ thống |

OGK chọn DNS proxy vì phù hợp phạm vi lọc tên miền và SafeSearch của đồ án, đồng thời có thể ghép với rule, cache và khôi phục cấu hình Windows. Các ứng dụng chia sẻ một tên miền không thể được phân biệt bằng URL/path ở lớp DNS. Dự án chưa triển khai HTTP(S) interception hay WFP; bảng là cơ sở thiết kế, không phải kết quả benchmark bốn phương án. Các đường vòng đã thử được ghi riêng ở M3.

Tham khảo về phạm vi kỹ thuật: [giới hạn lọc DNS của AdGuard Home](https://github.com/AdguardTeam/AdGuardHome#comparison-limitations) và [Windows Filtering Platform của Microsoft](https://learn.microsoft.com/en-us/windows/win32/fwp/windows-filtering-platform-start-page).

### Phạm vi quyết định

DNS proxy nằm giữa bộ phân giải Windows và máy chủ DNS ngoài. Khi không có luật chặn, proxy có thể trả lời từ bộ đệm hoặc chuyển tiếp truy vấn. Khi gỡ dịch vụ, cần khôi phục cấu hình DNS ban đầu để máy tiếp tục phân giải tên miền.

Với hai trang cùng tên miền nhưng khác đường dẫn, quyết định DNS áp dụng chung cho cả hai. Muốn phân biệt hai đường dẫn cần thông tin ở lớp ứng dụng. Vì vậy nhóm giới hạn báo cáo ở tên miền và không thu thập nội dung HTTPS.

### Tiêu chí kiểm chứng

M3 kiểm tra khi ứng dụng chọn đường phân giải khác. M4 đo tài nguyên và độ trễ trên cấu hình đã chọn. M5 ghi nhận hành vi khi dịch vụ hoặc kết nối gặp sự cố.

## M3. Phân tích đường vòng

Máy ảo OGK-TV2-Win11 sử dụng tài khoản trẻ tiêu chuẩn và tài khoản ogklab không nâng quyền. [Kết quả từng ca](evidence/TV2-bypass-2026-12-07.json) được ghi ngày 07/12 bằng scripts/tv2_bypass_probes.py với vai trò child và parent. Chín phép thử dưới đây gồm cả kiểm tra quyền cục bộ.

| Ca | Bước thử | Kết quả | Đối phó / giới hạn |
|---|---|---|---|
| Truy vấn DNS trực tiếp | So sánh Google qua loopback và `10.0.2.3` | Loopback có alias forced, upstream không có. Truy vấn đi vòng được. | Cần kiểm soát lưu lượng DNS đi ra ngoài |
| DoH | POST DNS đến Cloudflare qua HTTPS xác minh CA/hostname | Resolver độc lập trả lời, không có alias forced | DNS proxy không thấy DNS trong HTTPS; chưa triển khai WFP/browser quản trị |
| DoT | TLS `1.1.1.1:853`, xác minh CA và hostname | Resolver độc lập trả lời | Giới hạn kết nối DNS mã hóa trên mạng quản lý |
| IP trực tiếp | Kết nối IP Google từ upstream, giữ TLS SNI/hostname xác minh | `HTTP/1.1 200 OK` | Truy cập này không qua DNS proxy |
| Dừng service | Child chạy `sc stop OpenGuardKidsB05` | Bị từ chối, mã 5 | Service DACL/LocalSystem; admin vẫn có quyền quản trị |
| Sửa config | Mở đọc/ghi, không thay nội dung | `PermissionError` | State chỉ SYSTEM/Administrators có quyền |
| Giành cổng 53 | Child bind UDP bằng SO_REUSEADDR | Bị từ chối, Winsock 10013 | Listener Windows dùng SO_EXCLUSIVEADDRUSE |
| Dừng tiến trình hỗ trợ | Kết thúc helper của chính Child | Dịch vụ tạo lại tiến trình trong 40 giây | Tạm ngừng tính thời lượng nếu thiếu mẫu |
| Tài khoản khác | Chạy app demo trong phiên Parent | Ứng dụng vẫn chạy sau 4 giây | Luật ứng dụng theo SID và phiên trẻ. DNS áp dụng toàn máy. Bảo vệ tài khoản khác bằng mật khẩu riêng. |

### Giới hạn

Đối chiếu với [bảng thực nghiệm M3](HuongDanThucNghiemM1-M6.md#m3-bổ-sung-thử-nghiệm-đường-vòng), năm kỹ thuật đã có kết quả gồm DoH, DoT, IP trực tiếp, kết thúc tiến trình và dùng tài khoản Windows khác. Hai ca dừng dịch vụ và dừng tiến trình hỗ trợ thuộc cùng một nhóm. Thử sửa cấu hình và chiếm cổng 53 cung cấp thêm thông tin về quyền cục bộ.

[Thử nghiệm proxy HTTP ngày 28/12](evidence/M3/bypass-results.md) ghi nhận miền bị chặn trả NXDOMAIN trước và sau khi dùng proxy. Khi proxy tự ánh xạ tên miền, cả miền bị chặn và miền đối chứng đều trả HTTP 200. Phép thử dùng DNS proxy của OGK trên loopback với máy chủ HTTP cục bộ. Cần kiểm chứng thêm trong phiên Child có Agent hoạt động.

Truy vấn thẳng đến `10.0.2.3` chưa cho biết tài khoản trẻ có thể đổi DNS của bộ điều hợp hay không. Quyền này, Safe Mode và khởi động USB chưa được thử. Biện pháp bổ sung gồm giới hạn quyền cấu hình mạng, quản lý proxy, bảo vệ tài khoản quản trị và kiểm soát quyền khởi động máy.

SafeSearch đã thử với www.google.com. Cần kiểm tra cả chuỗi địa chỉ trả về và kết quả trình duyệt. Xem [hướng dẫn Google](https://support.google.com/websearch/answer/186669) và [ảnh thử trên Edge](evidence/TV2-SafeSearch-Edge-2026-12-07.png).

## M4. Đo hiệu năng

Windows 11 build 26300, VirtualBox, 1 vCPU, RAM 4 GB, máy chủ cùng máy ảo. [Mẫu tài nguyên](evidence/TV2-performance-2026-12-07.json) và [độ trễ](evidence/TV2-latency-2026-12-07.json) ngày 07/12 thuộc bản có SHA-256 `14bb0f3dbacab8087978e3476a4c1e5d85b4b4901337ca4a5931fb12eced5a2c`.

| Phép đo | Cấu hình | n | TB | p50 | p95 | Cực đại |
|---|---|---:|---:|---:|---:|---:|
| CPU toàn máy | Agent tắt | 30 | 31,46% | 31,05% | 53,20% | 66,20% |
| CPU toàn máy | Agent chạy | 30 | 54,89% | 53,90% | 70,40% | 74,30% |
| CPU dịch vụ và tiến trình hỗ trợ | Rảnh | 30 | 24,32% | 27,15% | 34,36% | 35,93% |
| CPU dịch vụ và tiến trình hỗ trợ | Tải DNS | 30 | 43,87% | 43,69% | 56,20% | 57,75% |
| RSS hai tiến trình | Rảnh | 30 | 118,82 MiB | 118,80 MiB | 119,77 MiB | 119,79 MiB |
| RSS hai tiến trình | Tải DNS | 30 | 119,49 MiB | 119,38 MiB | 119,80 MiB | 119,81 MiB |
| Độ trễ DNS | Upstream trực tiếp | 30 | 2,682 ms | 1,939 ms | 3,822 ms | 18,714 ms |
| Độ trễ DNS | Proxy, cache đích SafeSearch | 30 | 29,076 ms | 6,740 ms | 35,666 ms | 619,805 ms |
| API → áp dụng luật | Đồng bộ 2 s | 30 | 3,194 s | 3,037 s | 4,111 s | 4,605 s |
| API → xác nhận lệnh | Hỏi lệnh 1 s | 30 | 1,309 s | 1,185 s | 2,274 s | 3,251 s |

### Hình 2. CPU trung bình của hai tiến trình trên một lõi

```text
Rảnh       ████████████            24,32%
Tải DNS    ██████████████████████  43,87%
```

### Phương pháp

Sau 175,44 giây làm nóng, gồm 120 giây liên tục ở trạng thái sẵn sàng, psutil đo chênh lệch thời gian CPU và tổng bộ nhớ thường trú (RSS). Mỗi mẫu tải gửi 40 truy vấn với 4 luồng, chờ ít nhất 1 giây. DNSRecord và đồng hồ đơn điệu đo độ trễ. p50 là trung vị, p95 là mẫu thứ 29 trong 30 giá trị đã sắp tăng dần.

### Nhận xét

CPU hai tiến trình tăng 19,55 điểm phần trăm khi có tải. RSS trung bình tăng 0,67 MiB. CPU toàn máy còn bao gồm Windows và máy chủ. DNS trực tiếp hỏi 10.0.2.3, còn proxy dùng đích SafeSearch đã lưu. Hai đường trả lời khác nhau nên chưa thể tách chi phí chuyển tiếp. Mẫu 619,805 ms kéo trung bình lên cao hơn trung vị. Chưa xác định nguyên nhân.

Độ trễ lớn nhất từ API đến áp dụng luật dưới 60 giây và đến xác nhận lệnh dưới 5 giây trong cấu hình thử. Cần đo thêm 30 lần từ nút Lưu trên Dashboard đến khi máy trẻ báo đúng phiên bản. Xác nhận lệnh khi hỏi định kỳ chưa đánh giá riêng WebSocket.

## M5. Khả năng chịu lỗi

[Bản ghi vòng đời Windows](evidence/TV2-handoff-2026-12-07.md) ngày 07/12 và [đánh giá ổn định](evidence/TV2-stability-audit-2026-12-08.md) ngày 08/12 thuộc các lượt chạy khác nhau. Thời gian ngắt kết nối và thời gian hệ thống cần để hoạt động lại được ghi riêng.

| Sự cố | Hành vi mong đợi | Quan sát thực tế | Thời gian phục hồi |
|---|---|---|---|
| Dịch vụ Agent bị kết thúc | Windows khởi động lại dịch vụ và tiến trình hỗ trợ, giữ bộ đếm | Dịch vụ chạy lại, tiến trình cũ thoát, số giây không giảm. Không tính bù khoảng thiếu mẫu. | 52,363 giây trong một lần thử |
| Mất mạng | Tiếp tục áp luật cục bộ và đồng bộ khi có mạng | Hai lượt ngày 08/12 dừng vì thiếu dữ liệu trạng thái khi tắt card mạng. Công cụ giám sát đã bật lại card. API dùng loopback. | Chưa đo được thời điểm đồng bộ lại |
| Máy chủ ngừng | Dùng luật đã ký, giữ hàng đợi rồi gửi lại đúng một lần | Lượt ngắn vẫn chặn ứng dụng đổi tên theo mã băm và kết nối lại khi API chạy. Hai lượt dài dừng trước pha tắt API. | Đã thấy kết nối lại, chưa có số giây |
| Khởi động lại máy | Dịch vụ chạy trong Session 0, tiến trình hỗ trợ đúng phiên trẻ | Lệnh khởi động lại bị kẹt trước đăng nhập. Dịch vụ tự chạy sau khi tắt và bật máy ảo. | Chưa xác nhận khởi động lại tự động |

### Cách đo bổ sung

Thử riêng từng sự cố. Ghi phiên bản luật, tổng thời lượng, ID sự kiện và trạng thái hàng đợi trước khi ngắt. Khi thử mất mạng, đặt API ở máy khác để đường mạng bị ngắt thực sự. Khi thử dừng API, giữ kết nối mạng hoạt động.

Lấy mốc đầu khi đường mạng hoặc API sẵn sàng trở lại. Lấy mốc cuối khi Agent kết nối, báo đúng phiên bản và nhận xác nhận cho các sự kiện tồn đọng. Đo khoảng cách bằng đồng hồ đơn điệu. So sánh từng UUID trước và sau để phát hiện mất hoặc trùng sự kiện. Nếu phép thử bị ngắt, ghi bước cuối quan sát được.

### Kết luận về phục hồi

Hiện chỉ sự cố kết thúc dịch vụ có số đo phục hồi. Việc bật lại card mạng chưa chứng minh hàng đợi đã đồng bộ. Lượt chẩn đoán 605,029 giây bắt đầu khi API đã ngoại tuyến và không đối chiếu UUID nên không dùng làm thời gian phục hồi.

## M6. Đồng bộ thời gian

### Hai nguồn thời gian

UTC có múi giờ xác định lịch, ngày và hạn dùng. Đồng hồ đơn điệu đo khoảng thời gian trong cùng tiến trình. SQLite lưu tổng giây nguyên và mốc UTC cao nhất đã thấy. Ngày sử dụng theo múi giờ của chính sách. Sau khi tiến trình khởi động lại, bộ đếm bắt đầu từ mẫu mới.

Chỉ cộng thời lượng khi đúng phiên trẻ, máy thức, đã mở khóa và thời gian không tương tác dưới ngưỡng mặc định 300 giây. Nếu khoảng cách hai mẫu lớn hơn 30 giây, đồng hồ bị lùi hoặc thời gian không đáng tin cậy, bộ đếm ngắt chuỗi. Khi chưa rõ thời điểm đổi ứng dụng, hệ thống chỉ ghi thời lượng máy có đủ căn cứ.

### Đối chiếu máy chủ

Mỗi nhịp tim, thông thường 60 giây, Agent nhận giờ máy chủ qua HTTPS đã kiểm tra CA, tên máy và khóa ghim. ServerTimeGuard cộng thời gian đơn điệu đã trôi vào mốc UTC tin cậy gần nhất rồi so sánh với giờ hệ thống.

| Điều kiện | Phản ứng |
|---|---|
| Độ lệch tuyệt đối trên 60 giây | Đánh dấu giờ đáng ngờ và ngừng cộng các khoảng không đáng tin cậy. |
| Đồng hồ bị lùi 3 giờ trong VM | Đã quan sát CLOCK_SUSPECT, thời lượng không tăng. Sau đó nhóm phục hồi giờ và kết nối máy chủ. |
| Đồng hồ được sửa sau khi nhảy tới tương lai | Mốc máy chủ mới hợp lệ cho phép khôi phục bộ đếm. Không dùng mốc chưa xác thực để bỏ kiểm tra lùi giờ. |
| Khởi động lại trong thời gian được cấp thêm | Giữ hạn đã cấp. Gửi lại cùng yêu cầu không được kéo dài hạn. |

### Sai số và giới hạn

[Lượt trước sửa WTS](evidence/TV2-extended-before-wts-fix-2026-12-08.json) ghi 535 giây sử dụng trong 577,315 giây. [Lượt sau sửa WTS](evidence/TV2-extended-wts-failure-2026-12-08.json) ghi 264 giây trong 273,655 giây. Cả hai dừng trong pha mất mạng khi tiến trình hỗ trợ thay đổi và trạng thái quá cũ. Chưa thể suy ra sai số sau một giờ hoặc khi máy ngủ rồi thức.

[Chẩn đoán 08/12](evidence/TV2-clock-and-profile-findings-2026-12-08.md) ghi đồng hồ hiệu năng và UTC trên máy chủ vật lý lần lượt tăng 60,117 và 60,116 giây. Trong máy ảo hai giá trị là 60,148 và 65,497 giây. Chưa xác định nguyên nhân. Lượt đo lại cần đủ 3.600 giây, phiên trẻ mở khóa và có tương tác đều, đồng thời ghi các lần thay tiến trình và khoảng thiếu mẫu.

Máy Windows 11 ngày 14/12 [ghi nhận 526 giây sử dụng](evidence/E2E-fixes-2026-12-15.md). Đây là giá trị bộ đếm trong một lượt ngắn. [Đợt rà soát ngày 17/12](evidence/E2E-review-2026-12-17.md) vẫn để mở phép đo một giờ, ngủ/thức, khởi động lại và hai ca mất kết nối 10 phút.

Để đánh giá F1, ghi số giây sử dụng đầu và cuối phiên là U0 và U1. Đo độc lập thời gian hoạt động hợp lệ T bằng đồng hồ đơn điệu. Sai số tuyệt đối bằng `|(U1 − U0) − T|`. Với T = 3.600 giây, F1 đạt khi sai số không quá 30 giây. Hiện chưa đủ dữ liệu để kết luận.

## Kết luận chung

Các lượt thử xác nhận Agent có thể chặn miền, áp dụng luật và ngừng cộng thời lượng khi phát hiện lùi giờ. Truy vấn DNS trực tiếp, DoH, DoT và truy cập bằng IP cho thấy giới hạn của DNS proxy. Các số đo độ trễ hiện có bắt đầu tại API. Trong ba ca phục hồi chính, chỉ ca kết thúc dịch vụ có thời gian phục hồi đo được. Cần bổ sung các bằng chứng ở bảng đầu báo cáo trước khi kết luận nghiệm thu M1–M6 và F1.
