# agent/core

Core đánh giá chính sách và tính thời gian từ dữ liệu đã được kiểm tra. Module do TV2 phụ trách, dùng policy contract chung với Backend và trả trạng thái/lý do để Tray hiển thị.

Thư mục này chứa logic Python thuần, không import Windows API:

- `clock.py`: `Clock`, `SystemClock`, `FakeClock`; tách UTC wall-clock dùng cho lịch khỏi monotonic dùng để đo thời lượng.
- `models.py`: mã lý do, `Decision` và các model policy bất biến.
- `engine.py`: đánh giá precedence manual lock, app, lịch và quota; tính cảnh báo 10/5/1 phút.
- `simulator.py`: chạy policy, counter và grace theo từng giây bằng fake clock; in các mốc cảnh báo, hết quota và hết grace.
- `counter.py`: ghi nhận usage đo được theo monotonic và checkpoint SQLite, chia interval tại local midnight; không cộng gap khi restart/sleep hoặc đồng hồ bất thường.
- `enforcement.py`: state machine cảnh báo và grace 60 giây cho lịch/quota, manual lock áp dụng ngay.
- `server_time.py`: đối chiếu wall clock với server time đã nhận từ heartbeat bằng monotonic.

Chạy kiểm thử từ thư mục gốc repo:

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest agent/tests -q
python -m agent.core.simulator
```

Các module Windows nằm ngoài `agent/core`. `agent/windows/coordinator.py` chuyển signed policy đã xác minh thành `PolicySnapshot`, nối engine/counter/grace với service, helper và sync worker. Xem [hướng dẫn triển khai Windows](../windows/DEPLOYMENT.md).
