# Backend OpenGuard Kids

Backend cung cấp API cho Dashboard và Windows Agent: xác thực, ghép thiết bị, phát hành chính sách, tiếp nhận sự kiện, xử lý yêu cầu/lệnh và tổng hợp báo cáo. TV1 phụ trách phần server, phối hợp với TV2 ở luồng đồng bộ và TV3 ở giao diện/API.

Server dùng FastAPI, SQLAlchemy và Alembic; SQLite WAL với một worker cho môi trường lab.

## Cấu trúc

- `server/app/api/`: router `/api/v1` và kiểm tra ownership.
- `server/app/auth/`: session, CSRF, token thiết bị và enrollment.
- `contracts/schemas/`: schema dữ liệu dùng chung; router và service kiểm tra thêm quyền, thời hạn và trạng thái nghiệp vụ.
- `server/app/services/`: policy, ingest và retention; luồng yêu cầu/lệnh/báo cáo nằm trong các router tương ứng ở `server/app/api/`.

## Cài đặt

```powershell
python -m pip install -r requirements-dev.txt
```

## Database

- URL mặc định: `sqlite:///./runtime/ogk.db`.
- Ghi đè bằng environment `OGK_DATABASE_URL`, ví dụ `OGK_DATABASE_URL=sqlite:///./runtime/ogk.db`.
- Mỗi connection SQLite bật `PRAGMA foreign_keys=ON`, `PRAGMA journal_mode=WAL` và `PRAGMA busy_timeout=5000`.
- Alembic là nguồn tạo schema. Không chạy `Base.metadata.create_all()` ngoài migration/test.
- Enrollment API yêu cầu `OGK_ENROLLMENT_PEPPER` ổn định, bí mật, tối thiểu 32 bytes. Tạo một giá trị riêng cho môi trường bằng `python -c "import secrets; print(secrets.token_urlsafe(32))"` và lưu trong secret manager/environment, không commit vào file.
- Mọi môi trường cũng cần `OGK_DATA_ENCRYPTION_KEYS` (JSON key ID → base64 AES key 32 bytes), `OGK_ACTIVE_DATA_ENCRYPTION_KEY_ID`, `OGK_LOOKUP_HMAC_KEY` (base64 32 bytes) và `OGK_LOOKUP_HMAC_KEY_ID`. Giữ data key cũ trong key ring đến khi không còn ciphertext dùng key ID đó; giữ lookup key ổn định để chỉ mục đăng nhập tiếp tục khớp. Blind index che email/SID/IP nhưng vẫn cho biết các bản ghi có cùng giá trị.

Tạo vật liệu khóa mới tại terminal an toàn, chuyển từng dòng vào secret manager/environment, rồi xóa khỏi clipboard/output history theo chính sách vận hành:

```powershell
python -c "import base64,json,secrets; kid='ogk-data-v1'; print('OGK_DATA_ENCRYPTION_KEYS='+json.dumps({kid:base64.b64encode(secrets.token_bytes(32)).decode()},separators=(',',':'))); print('OGK_ACTIVE_DATA_ENCRYPTION_KEY_ID='+kid); print('OGK_LOOKUP_HMAC_KEY='+base64.b64encode(secrets.token_bytes(32)).decode()); print('OGK_LOOKUP_HMAC_KEY_ID=ogk-lookup-v1')"
```

```powershell
python -m alembic -c server/alembic.ini upgrade head
python -m uvicorn server.app.main:app --host 127.0.0.1 --port 8000
```

Với database đã có dữ liệu từ bản cũ, dừng API, nâng schema trước rồi chạy migration dữ liệu có backup bắt buộc. Không khởi động API production cho tới khi migration kết thúc thành công; startup sẽ từ chối schema chưa mã hóa:

```powershell
python -m alembic -c server/alembic.ini upgrade head
python -m server.app.db.encrypt --database runtime/ogk.db --backup runtime/backups/ogk-pre-aes.sqlite3 --confirm
```

Giữ backup trên volume được mã hóa và hạn chế quyền đọc; backup pre-migration chứa plaintext cũ. Khóa AES-GCM và lookup HMAC không được lưu cùng file database hoặc commit vào repository.

## Kiểm thử

```powershell
python -m pytest server/tests/test_db_config.py server/tests/test_db_foreign_keys.py server/tests/test_migrations.py server/tests/test_db_concurrency.py -q
python -m pytest server/tests -q
python scripts/check_structure.py
```

## Production and database recovery

Production startup validates `OGK_DATABASE_URL`, the enrollment pepper, and the Ed25519 signing key. Do not run with a development fallback or commit deployment secrets. The Compose/Nginx setup, TLS 1.2+ policy, agent certificate pins, and certificate rotation steps are documented in [deploy/README.md](../deploy/README.md).

Use the SQLite online backup command to include committed WAL data and verify the Alembic revision:

```powershell
python -m server.app.db.backup backup --database runtime/ogk.db --destination runtime/backups/ogk-unique.sqlite3
python -m server.app.db.backup restore --source runtime/backups/ogk-unique.sqlite3 --database runtime/ogk.db
```

Stop the app before restore. Restore stages and checks the backup, retains a pre-restore copy, and only then replaces the target database. Store backups outside the repository with restricted access and encryption at rest.

Các luồng auth, enrollment, policy, events, requests, commands, reports và retention đã có mã và kiểm thử. Xem [API v1](../docs/API.md), [bằng chứng review Backend](../docs/evidence/A12-backend-review.md) và [tiến độ chung](../docs/PROGRESS.md) để biết phạm vi từng lần kiểm chứng. Cách khởi tạo tài khoản, nối Dashboard và Agent qua HTTPS nằm trong [hướng dẫn triển khai toàn hệ thống](../agent/windows/DEPLOYMENT.md).
