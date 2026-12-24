# Báo cáo rà soát tiến độ & sửa lỗi đồ án OpenGuard Kids (22/12/2026 — TV3)

- **Ngày thực hiện**: 22/12/2026 (đối chiếu và cập nhật kiểm thử lần cuối trước PR: 24/12/2026)
- **Người lập báo cáo**: TV3 (Khoa — `FriendlyKh`)
- **Nhánh gốc đối chiếu**: `main` / `khoa` tại commit `fbc9c73` (21/12/2026)
- **Môi trường kiểm thử**: Windows 11, Python 3.13.18 (`pytest`), Node.js (`vitest`, `tsc`, `vite build`), Playwright Firefox E2E

---

## 1. Tổng quan tiến độ từng thành viên (tính đến 24/12/2026)

| Thành viên | Commit trước đợt cập nhật (`fbc9c73`) | Phần việc đã hoàn thành | Phần việc còn mở trước khi nộp |
| :--- | :---: | :--- | :--- |
| **TV1 — Huy Anh** | 17 commits | Hoàn thiện Backend A00–A12 (FastAPI, SQLite/Alembic, Ed25519 signing, RBAC/CSRF, Sync/Commands/Reports/Requests/Audit, DNS Proxy/Rules, TLS/Backup, [BACKEND_GUIDE.md](../BACKEND_GUIDE.md), bổ sung docstring/comment ngày 21/12). | Chạy kiểm thử thật Docker Compose + Nginx TLS, cập nhật phần Backend vào [BaoCao.docx](../BaoCao.docx). |
| **TV2 — Khiêm** | 30 commits | Hoàn thiện Agent Core B01–B10 (engine, Windows Service/Helper, DNS lifecycle/adapter, SQLite outbox/sync, PyInstaller/Inno Setup) + sửa lỗi E2E và lập bằng chứng [E2E-fixes-2026-12-15.md](E2E-fixes-2026-12-15.md), [E2E-review-2026-12-17.md](E2E-review-2026-12-17.md). | Hoàn tất các ca lab Windows còn mở: độ chính xác 1 giờ (F1/M6), mất mạng/dừng Server 2×10 phút (M5), Sleep S3/Reboot, bắt gói Wireshark (M1). |
| **TV3 — Khoa** | 2 commits trên remote (PR #9) + đợt rà soát/vá lỗi 22–24/12 | Hoàn thiện C01–C10 (Dashboard React/TS, PySide6 Tray, 24 Playwright E2E tests), kiểm thử thủ công [TongHop_KiemThu_OGK_2026-12-14.docx](../TongHop_KiemThu_OGK_2026-12-14.docx), rà soát toàn hệ thống, vá 13 lỗi Backend/Agent/Dashboard và nâng cấp bộ cài Windows DNS/DoH. | Tổng hợp/chỉnh sửa [BaoCao.docx](../BaoCao.docx) đủ 20–30 trang theo [KE_HOACH_VIET_BAO_CAO.md](../KE_HOACH_VIET_BAO_CAO.md), xuất PDF, cùng nhóm quay `demo/video.mp4` (5–7 phút). |

---

## 2. Đánh giá chức năng theo góc nhìn khách hàng sử dụng thật

* **Backend & Đồng bộ chính sách**: Kiến trúc chặt chẽ (ký Ed25519, CSRF/RBAC, không thu thập dữ liệu nhạy cảm NT2). Sau khi sửa các lỗi phê duyệt xin thêm giờ (BUG-03), phân quyền `child-view` (BUG-01), múi giờ UTC+7 (BUG-02) và xóa dữ liệu lặp lại (BUG-07), luồng Phụ huynh ↔ Trẻ em chạy đúng nghiệp vụ.
* **Windows Agent, DNS & Tray**: Cơ chế fail-closed, outbox offline và chống tua ngược đồng hồ hoạt động tốt. Sau khi sửa ghi nhận sự kiện chặn (BUG-06, BUG-13) và xử lý hàng đợi `400`/`422` (BUG-05), thống kê `block_counts` và gửi yêu cầu offline không còn bị 0 hoặc tắc hàng đợi. Thông báo thoát trên Tray đã được cập nhật rõ ràng theo chính sách bảo vệ B05.
* **Dashboard (Phụ huynh & Trẻ em)**: Giao diện tiếng Việt đầy đủ cho cả chế độ Mock và API thật. Các lỗi ảnh hưởng trải nghiệm thật (khung giờ kết thúc `23:59`, thiếu nút xóa domain/app rule, chế độ "Hạn chế" thiếu UI khung giờ, xóa trống hạn mức danh mục vô tình lưu `0s`, biểu đồ 7 ngày bị co khi đổi lọc ngày, trạng thái xóa dữ liệu không lên `completed`, ghi chú mặc định catalog 6–11 tuổi) đã được xử lý đồng bộ.

---

## 3. Danh sách 13 lỗi đã phát hiện & sửa cùng cải tiến bộ cài trên nhánh `khoa` (22/12/2026)

| Mã | Mức độ | Thành phần | Mô tả lỗi | Cách khắc phục |
| :--- | :--- | :--- | :--- | :--- |
| **BUG-01** | Cao | `server/app/api/requests.py` | `GET /api/v1/requests` lọc theo `Child.owner_id == user.id` cho cả `child-view`, khiến tài khoản trẻ luôn nhận `[]` (vi phạm NT5/F3.2). | Lọc theo `Child.id == user.child_id` khi người dùng có vai trò `child-view`. |
| **BUG-02** | Cao | `server/app/api/requests.py`, `reports.py` | Gọi `.astimezone()` trên `datetime` naive gây lệch ngày trong khung 00:00–07:00 giờ VN (`422 LOCAL_DATE_MISMATCH`); `_db_now`/`_utc_iso` strip `tzinfo` chưa quy đổi UTC. | Chuẩn hóa `_local_date_for_child` và quy đổi sang UTC trước khi strip `tzinfo`. |
| **BUG-03** | Nghiêm trọng | `server/app/api/requests.py` | Duyệt `time_extension`/`app_exception` kiểm tra `quota - used - grants >= duration`, làm phụ huynh **không bao giờ duyệt được xin thêm giờ khi trẻ đã hết giờ** (`409 QUOTA_EXCEEDED`). | Áp trần tổng gia hạn trong ngày `14400s` (4 giờ/ngày theo schema) và không chặn `app_exception` bởi tổng quota còn lại (giữ nguyên kiểm tra `manual_lock`). |
| **BUG-04** | Cao | `dashboard/src/utils/validation.ts` | Chọn ô `23:30` tạo khung `23:30–23:59` nhưng validator chỉ cho `:00`/`:30` → chặn lưu lịch. | Mở rộng `END_TIME_PATTERN` chấp nhận `23:59`. |
| **BUG-05** | Cao | `agent/sync/requests.py` | `RequestOutbox.flush()` ném `ConnectionError` với mọi mã khác `200`, làm request lỗi vĩnh viễn (`400`/`422`) chặn vĩnh viễn toàn bộ hàng đợi yêu cầu mới. | Log và bỏ qua item bị server từ chối vĩnh viễn (`400`/`422`); giữ retry cho `401`/`403`/`429`/`5xx`. |
| **BUG-06** | Cao | `agent/windows/runtime.py`, `coordinator.py`, `dns_lifecycle.py` | Không phát sự kiện `app.blocked`/`domain.blocked` (`block_counts` luôn = `0`); hạ `applied_version` về `0` khi đang flush DNS; `dns_lifecycle.close()` không reset trạng thái; `remaining_seconds` bỏ qua `EXTRA_TIME` khi ngoài lịch/chặn app. | Thêm `record_app_block`/`record_domain_block` (UUID hợp lệ, NT2-safe), giữ đúng `applied_version`, reset trạng thái trong `close()`, tính đủ `EXTRA_TIME`. |
| **BUG-07** | Trung bình–Cao | `server/app/api/reports.py`, `commands.py` | `delete_dedup_key` tĩnh làm `DELETE_ALL_DATA` chỉ chạy được 1 lần; không reset `applied_policy_version`; không thông báo WebSocket; `ws.send_json` ngoài `try/except` và rò rỉ `_PENDING_NOTIFICATIONS`. | Chỉ deduplicate lệnh `queued`/`delivered` còn hạn, reset `applied_policy_version = None`, gọi `notify_command_created`, bọc `try/except` và dọn `_PENDING_NOTIFICATIONS`. |
| **BUG-08** | Trung bình | `server/app/api/devices.py` | `manual_lock` sai thành `False` khi đồng hồ máy trẻ bị lùi trước `created_at`; `windows_sid=""` không chuẩn hóa thành `None`. | Kiểm tra `or_(resolved_at >= current.created_at, issued_at >= current.created_at)` và chuẩn hóa `windows_sid`. |
| **BUG-09** | Trung bình | `server/app/api/sync.py` | `AppCatalog.category` không cập nhật lại khi phụ huynh đổi danh mục ứng dụng trong policy. | Cập nhật `AppCatalog.category` theo policy đã ký (vẫn chặn category tự khai từ agent cho ứng dụng ngoài policy). |
| **BUG-10** | Trung bình | [KHOI_DONG_NHOM.md](../KHOI_DONG_NHOM.md) | Link chết tới `TV2_TUAN_1_COT_LOI.md` làm `scripts/check_structure.py` thất bại. | Gỡ liên kết chết. |
| **BUG-11** | Trung bình | `dashboard/src/` (`App.tsx`, `api/client.ts`, `WebFilterPage.tsx`, `AppsSchedulePage.tsx`, `ProfilesTransparencyPage.tsx`, `ChildrenDevicesPage.tsx`) + `agent/tray/app.py` | Thiếu nút xóa domain/app rule; thiếu kiểm tra subdomain NT6; "Hạn chế" không có UI khung giờ; xóa trống hạn mức danh mục lưu `0s`; biểu đồ 7 ngày Tổng quan co về 1 cột khi lọc ngày ở Báo cáo; `getDeleteAllStatus` kẹt ở `pending`; thiếu xử lý lỗi/xác nhận 2 bước khi thu hồi thiết bị; ghi chú mặc định catalog DNS & hộp thoại thoát Tray B05 chưa rõ. | Sửa toàn bộ luồng UI/UX, cập nhật thông báo rõ ràng trên `WebFilterPage` & Tray, thêm bộ test hồi quy `dashboard/src/utils/regressions.test.ts`. |
| **BUG-12** | Thấp–TB | `server/app/api/children.py`, `server/app/services/policy.py` | Audit log ghi `before_json=None` khi cập nhật trẻ và policy v2+. | Ghi đầy đủ snapshot `before_json` trước khi cập nhật (đảm bảo F4.3). |
| **BUG-13** | Cao (phát hiện khi chạy live) | `agent/windows/coordinator.py` | `DNSProxy` gọi `on_block=coordinator.record_domain_block` từ luồng UDP/TCP worker, chạm vào kết nối SQLite luồng chính gây `sqlite3.ProgrammingError` và rơi mọi sự kiện `domain.blocked` thực tế. | Kiểm tra `self.bridge.deleted` dưới lock và dùng kết nối `EventOutbox` cục bộ theo luồng kèm `self._event_lock` (giống `submit_request`). |

* **Cải tiến bộ cài & đóng gói Windows (commit `84daf29`, 22/12/2026):** Bổ sung `-PreferPrimary` cho `scripts/detect_dns.ps1` để tự chọn adapter tuyến chính khi máy có nhiều NIC; thêm cờ `-DisableBrowserDoh` (sao lưu `doh-policy-backup.json` và khôi phục hoàn nguyên khi gỡ trong `scripts/uninstall_agent.ps1`) cho `scripts/install_agent.ps1`; bật mặc định DNS/DoH trong `scripts/quick_install_agent.ps1` (có `-SkipDns`/`-SkipBrowserDoh` để bỏ qua); đóng gói kèm `detect_dns.ps1` và `quick_install_agent.ps1` vào ZIP release (`scripts/package_windows_agent.py`) và bổ sung 3 test tự động trong `server/tests/test_lab_tools.py`.

---

## 4. Kết quả kiểm thử tự động & chạy thử live sau khi sửa

* `python scripts/check_structure.py`: **PASS** (đủ 15 thư mục, 6 tài liệu bắt buộc, 9 ảnh tham chiếu và toàn bộ liên kết Markdown nội bộ).
* `python -m compileall -q server agent contracts scripts` & `alembic -c server/alembic.ini upgrade head`: **PASS** (nâng cấp sạch `001` → `005` trên SQLite mới).
* `pytest server/tests agent/tests`: **320 passed, 0 failed** (`server/tests`: 93, `agent/tests`: 227; gồm 9 test hồi quy/công cụ mới sau commit `84daf29`, kiểm chứng lại ngày 24/12/2026).
* `dashboard` `npm test` (`vitest`): **22 passed, 0 failed** (gồm 3 test hồi quy mới, kiểm chứng lại ngày 24/12/2026).
* `dashboard` `npm run typecheck` (`tsc --noEmit`) & `npm run build`: **0 lỗi, build thành công** (`330.54 kB`, kiểm chứng lại ngày 24/12/2026).
* `dashboard` Playwright Firefox E2E Demo (`npx playwright test`, chạy ngày 22/12): **24 passed, 0 failed**.
* `dashboard` Playwright Firefox E2E **Live API thật** (`VITE_API_MODE=api`, `08-live-api.spec.ts` kết nối trực tiếp FastAPI + SQLite + Ed25519 + CSRF, chạy ngày 22/12): **1/1 PASS (4.4s)**.
* Chạy thử live toàn bộ 10 nhóm tính năng (FastAPI thật + Agent Sync/Policy/Enforcement + Local UDP DNS Proxy + SafeSearch/NT6 + Child Request khi hết giờ + Remote Lock/Unlock lệch giờ + Delete-all lặp lại + PySide6 Tray UI, chạy ngày 22/12): **10/10 PASS**.

---

## 5. Danh sách việc cần hoàn tất tiếp theo trước khi nộp bài

1. **Merge PR nhánh `khoa` → `main`** sau khi TV1 và TV2 rà soát diff.
2. **Hoàn tất nghiệm thu thực địa Windows & Docker (TV1 + TV2 + TV3)**:
   - Đo độ chính xác thời gian sử dụng liên tục **1 giờ** (F1 / M6).
   - Thử mất mạng / tắt API Server **2 lần × 10 phút** (M5).
   - Thử **Sleep S3** và khởi động lại Windows không cần can thiệp (**unattended reboot**).
   - Chạy thực tế **Docker Compose + Nginx TLS** và chụp gói **Wireshark** (M1).
3. **Hoàn thiện báo cáo & video nộp bài (cả nhóm, TV3 tổng hợp)**:
   - Mở rộng [BaoCao.docx](../BaoCao.docx) (hiện còn là bản nháp ngày 03/12) đạt 20–30 trang theo [KE_HOACH_VIET_BAO_CAO.md](../KE_HOACH_VIET_BAO_CAO.md) và xuất PDF.
   - Quay và hoàn thiện video demo tiếng Việt `demo/video.mp4` (5–7 phút).
   - Đánh dấu trung thực mọi ca kiểm thử chưa chạy hoặc mới chạy trên bản lab cũ theo quy ước của [docs/evidence/README.md](README.md).
