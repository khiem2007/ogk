# OpenGuard Kids — triển khai và kiểm thử toàn hệ thống

**Cập nhật 11/12/2026.** Tài liệu này bao phủ Backend/SQLite/API/DNS resolver (TV1), Windows Agent/sync/DNS adapter (TV2), Dashboard/Tray (TV3). Giữ đường dẫn cũ để các liên kết hiện có tiếp tục hoạt động. Dùng PowerShell; các lệnh bắt đầu ở thư mục gốc repository, trừ khi ghi khác.

Đây là **hướng dẫn chạy và tiêu chí kiểm tra**, không phải xác nhận hệ thống đã ổn định. Evidence gần nhất 08/12 ghi 278 regression tests đạt nhưng campaign dài thất bại khi mất NIC (`Missing service telemetry`), helper thay PID và VM có UTC/QPC lệch đáng kể. Usage một giờ/M5, native grace/fallback, S3 và reboot không giám sát chưa chốt. Xem [checklist Windows](CHECKLIST.md), [tiến độ](../../docs/PROGRESS.md), [chẩn đoán clock/profile](../../docs/evidence/TV2-clock-and-profile-findings-2026-12-08.md).

Đọc theo thứ tự: phần mềm (2) → Demo (3) → backend/tài khoản/HTTPS (4) → Agent/policy/DNS (5) → vận hành/khôi phục (6) → test tự động (7) → 32 ca nghiệm thu (8) → ổn định (9). Mục 10 phân biệt Docker server; phần cuối giữ chi tiết Agent/harness TV2 cũ.

## 1. Chọn cách chạy và mô hình máy

| Cách chạy | Thành phần | VM | Phạm vi kiểm chứng |
|---|---|---|---|
| A — Demo | Dashboard + fixture trong trình duyệt | Không cần | UI và thao tác mô phỏng; không khóa máy/chặn web thật |
| B — Toàn hệ thống lab | Dashboard API thật → Backend HTTPS/SQLite → service/helper/Tray; DNS bật riêng | Không bắt buộc cho chạy thủ công; nên dùng máy Windows lab/VM riêng | Enrollment, policy, usage, request/command và DNS thật |
| C — Docker/Nginx | Backend/SQLite/HTTPS proxy | Cần Docker, không bắt buộc VM Windows | Hạ tầng server; Compose hiện chưa phục vụ Dashboard |

Quy trình B dưới đây chạy **trên một máy Windows lab**, với Parent quản trị và Child Standard. Backend/Vite chạy trong phiên Parent, vẫn mở khi **Switch user** sang Child; không Sign out Parent. Đây là mô hình test tích hợp một máy, không phải cấu hình LAN có sẵn. `localhost`/`127.0.0.1` luôn chỉ máy hiện tại; nếu server khác máy, cần đổi bind/origin, hostname/SAN, CA/pin, firewall và proxy theo server thật.

Harness tự động TV2 yêu cầu **VM VirtualBox chuyên dụng đã cấu hình**. Không chạy harness đó như một lệnh mở app trên máy cá nhân hoặc lab vừa tạo ở mục 4.

## 2. Phần mềm cần cài thêm

| Phần mềm/điều kiện | Khi nào cần | Cách chuẩn bị |
|---|---|---|
| Windows x64 có GUI và system tray | Bắt buộc cho Windows Agent; UI có thể xem trên OS khác | Dự án nhắm Windows 10/11 x64; chọn bản Windows lab còn được hỗ trợ |
| [CPython 3.13 x64](https://www.python.org/downloads/windows/) + pip/launcher `py` | Backend/build Agent từ source | Chọn CPython, không dùng PyPy; kiểm tra bằng `py -3.13 --version` |
| [Node.js LTS và npm](https://nodejs.org/en/download/) | Chạy/build Dashboard | Dự án yêu cầu Node ≥20; chọn LTS còn hỗ trợ; kiểm tra `node --version`, `npm.cmd --version` |
| PowerShell và Edge/Chrome/Firefox | Chạy lệnh và truy cập UI | Dùng `npm.cmd`/`npx.cmd` để tránh lỗi chặn npm.ps1 |
| Git | Chỉ cần nếu clone source | Có repository/ZIP source rồi thì không bắt buộc để mở app |
| [VirtualBox](https://www.oracle.com/virtualization/technologies/vm/downloads/virtualbox-downloads.html) + Windows guest | Tùy chọn cho B thủ công; bắt buộc với harness TV2 | Guest phải đủ cấu hình Windows, snapshot trước test; Guest Additions nếu dùng shared folder |
| Firefox của Playwright | Chỉ cho E2E tự động | `npx.cmd playwright install firefox` |
| Docker Engine/Desktop có Compose | Chỉ cho C | Không cần cho A/B |
| Wireshark | Tùy chọn để thu evidence M1 | Không phải dependency chạy ứng dụng |

Không phải cài riêng PostgreSQL/MySQL, Redis, Qt Designer, Nginx hoặc OpenSSL CLI để làm B: SQLite đi cùng Python; PySide6, pywin32, cryptography và DNS library được cài qua requirements. Bản Agent đóng gói trên máy Child riêng không cần Python/Node, nhưng phải mang **cả bundle**, cấu hình HTTPS và CA/public policy key đúng.

Nếu dùng VM, dành đủ CPU/RAM cho cả guest và host; không lặp cấu hình một vCPU đã gặp bất thường clock/scheduling. VM không thay phép thử S3 phần cứng. Giữ nguyên bảo mật host. Kiểm tra ổ source, TEMP, lab còn chỗ bằng `Get-PSDrive -PSProvider FileSystem`; cần dung lượng cho venv, node_modules, PyInstaller và Windows guest. Không xóa DB/key/DNS backup để lấy chỗ.

## 3. Lấy vị trí source và chạy Demo (A)

### 3.1. Mở PowerShell và đặt đường dẫn

```powershell
$repo = 'D:\ĐẠI HỌC\Mạng Máy Tính\Đồ Án\ogk'
Set-Location -LiteralPath $repo
node --version
npm.cmd --version
```

Thay `$repo` nếu source ở nơi khác; nếu chạy trong VM, dùng đường dẫn **trong guest**. Không copy venv từ host vào guest. Mỗi terminal mới phải đặt lại `$repo`.

### 3.2. Chạy giao diện mô phỏng

```powershell
Set-Location -LiteralPath (Join-Path $repo 'dashboard')
npm.cmd ci
$env:VITE_API_MODE = 'demo'
npm.cmd run dev
```

Giữ terminal mở. Truy cập `http://127.0.0.1:5173` (hoặc cổng Vite in ra), bấm **Vào vai trò Phụ huynh (Demo)**. Chọn Bé An/PC-Phòng-học; thử lịch, quota, yêu cầu, lệnh qua nút mô phỏng vòng đời, báo cáo. Đăng xuất, vào **Trẻ xem** để thử quyền đọc. Dữ liệu fixture không phải usage máy hiện tại; không tính Demo là nghiệm thu Agent. Dừng bằng Ctrl+C.

## 4. Tạo backend, tài khoản và HTTPS lab (B)

### 4.1. Chuẩn bị tài khoản Windows

Trong Settings → Accounts → Other users, giữ/tạo **Parent có quyền admin** và tài khoản local **Child loại Standard user**. Đăng nhập Child một lần để có profile, rồi Switch user về Parent. Tên `Child` ở lệnh install phải khớp tài khoản thật. Chỉ một phiên Child active trong lab. Tài khoản Dashboard ở bước 4.3 là tài khoản ứng dụng, khác tài khoản Windows.

Các terminal ghi **Admin** phải mở bằng Run as administrator. Không chạy Child bằng quyền admin.

### 4.2. Cài Python dependencies — Parent

```powershell
Set-Location -LiteralPath $repo
py -3.13 --version
if (-not (Test-Path -LiteralPath '.venv')) { py -3.13 -m venv .venv }
.\.venv\Scripts\python.exe -c "import platform,struct,sys; assert platform.python_implementation()=='CPython' and struct.calcsize('P')*8==64 and sys.version_info[:2]==(3,13), 'Can CPython 3.13 x64'; print('CPython 64')"
if ($LASTEXITCODE) { throw 'Venv khong phu hop: dung venv CPython 3.13 x64 moi, khong ghi de venv cu' }
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

Nếu `.venv` cũ là PyPy, không ghi đè nó: dừng chương trình đang dùng, chọn môi trường mới (ví dụ `.venv-lab`) rồi thay đường dẫn Python trong các lệnh tương ứng. Không cần activate venv. Nếu PowerShell chặn script repo đã kiểm tra, chỉ dùng `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` ở terminal lab hiện tại.

### 4.3. Khởi tạo lab mới — Parent Admin, chỉ một lần

Tạo lab tách source, ACL chỉ SYSTEM/Administrators. Đoạn dưới tạo CA/cert riêng 30 ngày cho localhost/loopback, key Ed25519, pepper, migration SQLite, một Parent, một child-view và hồ sơ Child Lab. Không cài service, không cấp device, không thay DNS. Chỉ chạy trên thư mục lab mới; không xóa lab cũ để ép chạy lại.

```powershell
Set-Location -LiteralPath $repo
$lab = Join-Path $env:ProgramData 'OpenGuardKidsProjectLab'
if (Test-Path -LiteralPath $lab) { throw 'Lab da ton tai: dung muc 6 de chay lai, khong tao lai key/DB.' }
New-Item -ItemType Directory -Path $lab | Out-Null
icacls.exe $lab /inheritance:r /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F'
if ($LASTEXITCODE) { throw 'Khong thiet lap duoc ACL lab' }
$env:OGK_LAB_DIR = $lab
@'
import base64, ipaddress, json, os, secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ed25519, rsa
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

lab = Path(os.environ['OGK_LAB_DIR']).resolve()
if any(lab.iterdir()):
    raise SystemExit('Lab must be empty; existing material was not changed.')
now = datetime.now(timezone.utc)
ca_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
leaf_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
ca_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'OGK Project Lab CA')])
ca = (x509.CertificateBuilder().subject_name(ca_name).issuer_name(ca_name)
      .public_key(ca_key.public_key()).serial_number(x509.random_serial_number())
      .not_valid_before(now-timedelta(minutes=5)).not_valid_after(now+timedelta(days=30))
      .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
      .add_extension(x509.KeyUsage(False,False,False,False,False,True,True,None,None), critical=True)
      .add_extension(x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key()), critical=False)
      .sign(ca_key, hashes.SHA256()))
leaf = (x509.CertificateBuilder()
        .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'localhost')]))
        .issuer_name(ca_name).public_key(leaf_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now-timedelta(minutes=5)).not_valid_after(now+timedelta(days=30))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()), critical=False)
        .add_extension(x509.SubjectAlternativeName([
            x509.DNSName('localhost'), x509.IPAddress(ipaddress.ip_address('127.0.0.1')),
            x509.IPAddress(ipaddress.ip_address('::1'))]), critical=False)
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
        .sign(ca_key, hashes.SHA256()))
(lab/'ca.pem').write_bytes(ca.public_bytes(serialization.Encoding.PEM))
(lab/'server.pem').write_bytes(leaf.public_bytes(serialization.Encoding.PEM))
(lab/'server-key.pem').write_bytes(leaf_key.private_bytes(serialization.Encoding.PEM,
    serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
signer = ed25519.Ed25519PrivateKey.generate()
public = base64.b64encode(signer.public_key().public_bytes_raw()).decode()
settings = {
    'OGK_ENV': 'development',
    'OGK_DATABASE_URL': 'sqlite:///'+(lab/'server.db').as_posix(),
    'OGK_ENROLLMENT_PEPPER': secrets.token_urlsafe(48),
    'OGK_POLICY_SIGNING_KEY_ID': 'project-lab',
    'OGK_POLICY_SIGNING_PRIVATE_KEY': base64.b64encode(signer.private_bytes_raw()).decode(),
}
(lab/'server.env.json').write_text(json.dumps(settings, indent=2), encoding='utf-8')
os.environ.update(settings)
from alembic import command
from alembic.config import Config
command.upgrade(Config('server/alembic.ini'), 'head')
from server.app.auth.security import hash_password, utc_now
from server.app.db.session import SessionLocal
from server.app.models.entities import User, Child
accounts = {'parent_email': 'lab-parent@ogk.local', 'parent_password': secrets.token_urlsafe(18),
            'child_email': 'lab-child@ogk.local', 'child_password': secrets.token_urlsafe(18)}
parent_id, child_id = str(uuid4()), str(uuid4())
with SessionLocal() as db:
    db.add(User(id=parent_id, email=accounts['parent_email'],
                password_hash=hash_password(accounts['parent_password']), role='parent', created_at=utc_now()))
    db.flush()
    db.add(Child(id=child_id, owner_id=parent_id, display_name='Child Lab',
                 age_band='9-11', timezone='Asia/Ho_Chi_Minh'))
    db.flush()
    db.add(User(id=str(uuid4()), email=accounts['child_email'], child_id=child_id,
                password_hash=hash_password(accounts['child_password']), role='child-view', created_at=utc_now()))
    db.commit()
(lab/'accounts.json').write_text(json.dumps(accounts, indent=2), encoding='utf-8')
from agent.net.https import spki_sha256_pin
network = {'server': {'url': 'https://127.0.0.1:8443',
           'pins': [spki_sha256_pin(leaf.public_bytes(serialization.Encoding.DER))],
           'ca_bundle': str(lab/'ca.pem'), 'policy_keys': {'project-lab': public}},
           'dns': {'enabled': False}}
(lab/'network.json').write_text(json.dumps(network, indent=2), encoding='utf-8')
print('Lab initialized. Read accounts.json locally; do not share secrets.')
'@ | .\.venv\Scripts\python.exe -
if ($LASTEXITCODE) { throw 'Khoi tao that bai: kiem tra loi, khong xoa DB/key cu.' }
```

Lấy mật khẩu ngẫu nhiên trong Parent Admin:

```powershell
notepad.exe (Join-Path $lab 'accounts.json')
```

Không có mật khẩu mặc định dùng chung. Không đưa `accounts.json`, `server.env.json`, private key hay device credentials vào Git/evidence/video. CA/key lab không dùng production. Nếu khởi tạo lỗi giữa chừng, giữ nguyên dữ liệu để kiểm tra; guard chống ghi đè lab đã có.

### 4.4. Backend HTTPS — cửa sổ A, Parent Admin

Trong mỗi terminal mới, đặt lại `$repo` theo 3.1 rồi chạy:

```powershell
Set-Location -LiteralPath $repo
$lab = Join-Path $env:ProgramData 'OpenGuardKidsProjectLab'
$settings = Get-Content -LiteralPath (Join-Path $lab 'server.env.json') -Raw | ConvertFrom-Json
foreach ($setting in $settings.PSObject.Properties) {
    [Environment]::SetEnvironmentVariable($setting.Name, [string]$setting.Value, 'Process')
}
.\.venv\Scripts\python.exe -m uvicorn server.app.main:app --host 127.0.0.1 --port 8443 --workers 1 --no-access-log --ssl-certfile "$lab\server.pem" --ssl-keyfile "$lab\server-key.pem"
```

Giữ cửa sổ A mở. Một backend/một worker SQLite. Lab dùng development cookies vì UI ở HTTP loopback; production cần HTTPS cùng origin và secure cookies. Không tạo thêm backend HTTP cùng DB để làm proxy.

### 4.5. Dashboard API thật — cửa sổ B, Parent Admin

```powershell
Set-Location -LiteralPath (Join-Path $repo 'dashboard')
npm.cmd ci
$env:VITE_API_MODE = 'api'
$env:OGK_DEV_API_TARGET = 'https://127.0.0.1:8443'
$env:NODE_EXTRA_CA_CERTS = Join-Path $env:ProgramData 'OpenGuardKidsProjectLab\ca.pem'
npm.cmd run dev
```

Đặt CA **trước** lúc chạy Node. Vite proxy `/api` giữ TLS verification; nếu không đặt `OGK_DEV_API_TARGET`, mặc định vẫn HTTP8000. Không dùng `secure:false`, `verify=False`, `NODE_TLS_REJECT_UNAUTHORIZED=0` hoặc bypass cảnh báo cert.

Mở `http://127.0.0.1:5173/api/v1/health`: cần `status: ok`, foreign_keys=1, journal_mode=wal. Mở UI `http://127.0.0.1:5173`, chọn API Server thật, đăng nhập Parent từ accounts.json: thấy **Child Lab**, chưa có device là bình thường. API docs ở `https://127.0.0.1:8443/docs`, trình duyệt chỉ mở trực tiếp khi đã tin CA lab; dùng UI qua Vite không cần import CA vào kho toàn máy. IP origin khớp bind và SAN, tránh thử IPv6 trước khi server chỉ listen IPv4.

## 5. Build/cài Agent, ghép thiết bị, tạo policy và thử thật

### 5.1. Build — Parent, từ root

```powershell
Set-Location -LiteralPath $repo
$python = (Resolve-Path -LiteralPath '.\.venv\Scripts\python.exe').Path
.\scripts\build_windows_agent.ps1 -PythonExe $python
Get-FileHash -LiteralPath '.\runtime\dist\OpenGuardKids\OpenGuardKids.exe' -Algorithm SHA256
```

Giữ **cả thư mục** `runtime/dist/OpenGuardKids` gồm `.exe` và `_internal`. Có ZIP sẵn thì giải nén đầy đủ, kiểm tra manifest/hash và thay AgentDirectory bằng thư mục đó. Không chạy riêng exe để thay install service.

### 5.2. Install/enroll — cửa sổ C, Parent Admin

```powershell
Set-Location -LiteralPath $repo
$lab = Join-Path $env:ProgramData 'OpenGuardKidsProjectLab'
Get-Service OpenGuardKidsB05 -ErrorAction SilentlyContinue
.\scripts\install_agent.ps1 -AgentDirectory .\runtime\dist\OpenGuardKids -ChildAccount Child -NetworkConfig "$lab\network.json"
```

Đổi Child theo account thật. Installer yêu cầu cài sạch; nếu service/thư mục state đã có, theo mục 6 trước, không xóa state để ép cài. Service còn stopped sau install. Trong UI Parent → **Trẻ & Thiết bị**, chọn Child Lab → **Tạo mã ghép**; mã 8 ký tự, 10 phút, dùng một lần. Trong cửa sổ C:

```powershell
.\scripts\enroll_agent.ps1
Get-Service OpenGuardKidsB05
```

Nhập mã ở protected prompt, không đặt code/token vào argv. Service cần Running. Reload UI thấy device; online cập nhật theo heartbeat (thường 60s). Chưa có Child active/policy thì chưa coi measurement sẵn sàng.

### 5.3. Tạo policy đầu tiên — Parent Admin

Device mới chưa có policy sẽ trả 404 POLICY_NOT_FOUND; UI hiện chưa tự tạo snapshot đầu tiên. Chạy API sau trước khi chuyển Child, chỉ khi đúng một device lab. Policy khởi đầu: 7 ngày `00:00–23:59`, quota 8 giờ, không chặn app, rule miền thử vô hại. Interval nửa mở, tránh thử quanh phút 23:59. Không dùng fixture ID/signature cũ.

```powershell
Set-Location -LiteralPath $repo
$env:OGK_LAB_DIR = Join-Path $env:ProgramData 'OpenGuardKidsProjectLab'
@'
import json, os, ssl
from pathlib import Path
import httpx
lab = Path(os.environ['OGK_LAB_DIR'])
accounts = json.loads((lab/'accounts.json').read_text(encoding='utf-8'))
context = ssl.create_default_context(cafile=str(lab/'ca.pem'))
with httpx.Client(base_url='https://127.0.0.1:8443', verify=context, trust_env=False, timeout=15) as client:
    login = client.post('/api/v1/auth/login', json={
        'email': accounts['parent_email'], 'password': accounts['parent_password']})
    login.raise_for_status()
    client.headers['X-CSRF-Token'] = login.headers['X-CSRF-Token']
    devices = client.get('/api/v1/devices')
    devices.raise_for_status()
    rows = devices.json()
    if len(rows) != 1:
        raise SystemExit('Expected exactly one lab device; select the intended device manually.')
    device_id = rows[0]['id']
    existing = client.get(f'/api/v1/devices/{device_id}/policy')
    if existing.status_code != 404:
        existing.raise_for_status()
        raise SystemExit('Policy already exists; it was not overwritten.')
    policy = {'timezone': 'Asia/Ho_Chi_Minh', 'idle_threshold_seconds': 300, 'manual_lock': False,
              'schedule': [{'day_of_week': day, 'start': '00:00', 'end': '23:59'} for day in range(7)],
              'quotas': {'total_daily_seconds': 28800, 'category_daily_seconds': {}}, 'apps': [],
              'domains': {'mode': 'blocklist', 'hard_block': ['blocked.example.test'],
                          'explicit_allow': [], 'category_rules': [], 'safesearch_enabled': True}}
    result = client.put(f'/api/v1/devices/{device_id}/policy',
                        json={'expected_version': 0, 'policy': policy}, headers={'If-Match': '"0"'})
    result.raise_for_status()
    print('Initial signed policy version:', result.json()['policy_version'])
'@ | .\.venv\Scripts\python.exe -
if ($LASTEXITCODE) { throw 'Policy that bai: kiem tra API truoc khi chuyen Child' }
```

Reload UI, chọn device → **Ứng dụng & Khung giờ**: cần policy v1 có Ed25519; từ đây sửa bằng UI. Server version là đã lưu, applied version là Agent báo đã áp; không đánh đồng hai trạng thái.

### 5.4. Thử toàn luồng trong Child

1. Giữ terminal A/B trong Parent; **Switch user**, không Sign out, sang Child Standard.
2. Kiểm tra Tray công khai, cả vùng icon ẩn, đúng quota/lý do/người đặt luật. Service tự launch helper/Tray; không mở thêm `python -m agent.tray.app` khi dùng service.
3. Hoạt động vài phút, usage tăng. Win+L rồi mở lại: không cộng khoảng khóa; idle >5 phút ngừng cộng. Source degraded không được giả thành usage=0/bù khoảng thiếu.
4. Child gửi **Xin thêm giờ** từ Tray. Mở UI cùng máy và đăng nhập Parent để duyệt một lần, kiểm tra grant đúng scope/expiry và Tray cập nhật. Không lưu mật khẩu Parent trong browser Child; đăng xuất sau thao tác. Có thể dùng cửa sổ khác đăng nhập child-view để xem dữ liệu.
5. Gửi **Khóa máy ngay**; chuẩn bị mật khẩu Windows Child để mở lại. Phải có xác nhận native trước executed ACK; delivered chưa là thành công. Sau unlock, Parent gửi **hủy khóa thủ công** để bỏ intent còn hiệu lực, tránh khóa lại.
6. Sửa lịch/quota, lưu, chờ applied version. Thử hết quota/ngoài lịch; khôi phục cấu hình rộng sau ca. Kiểm tra Báo cáo & Audit bằng Parent và child-view: cùng dữ liệu đúng Child/device, trẻ không sửa.

### 5.5. Thử chặn app vô hại

Build fixture trong Parent; không dùng app có dữ liệu chưa lưu hay browser đang quản trị:

```powershell
Set-Location -LiteralPath $repo
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --onedir --console --name OGKDemo --distpath runtime/lab-dist --workpath runtime/demo-build --specpath runtime scripts/windows_demo_app.py
Get-FileHash -LiteralPath '.\runtime\lab-dist\OGKDemo\OGKDemo.exe' -Algorithm SHA256
```

Đặt **cả thư mục OGKDemo** ở nơi Child đọc/chạy được (ví dụ Public Documents chỉ chứa fixture). Trong UI thêm app tên `OGKDemo.exe`, SHA-256 vừa đo, category games, decision block; lưu, chờ applied. Chạy bằng Child: bị đóng. Đổi tên bản sao exe trong cùng bundle: vẫn chặn theo hash. Gỡ rule: app sống đến khi tự thoát. App của Parent/System không được bị đóng.

### 5.6. Bật và thử DNS sau khi luồng cơ bản đạt — Parent Admin

Baseline để DNS disabled. DNS adapter áp toàn máy, không riêng Child. Ghi cấu hình trước và kiểm tra cổng:

```powershell
$lab = Join-Path $env:ProgramData 'OpenGuardKidsProjectLab'
Get-NetAdapter | Select-Object Name, Status, InterfaceGuid
Get-DnsClientServerAddress | Format-Table -AutoSize
Get-DnsClientServerAddress | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath "$lab\dns-before.json" -Encoding UTF8
Get-NetUDPEndpoint -LocalPort 53 -ErrorAction SilentlyContinue
Get-NetTCPConnection -LocalPort 53 -State Listen -ErrorAction SilentlyContinue
```

Ghi thêm DHCP/static và thứ tự DNS IPv4/IPv6 của adapter. Chọn đúng GUID đang dùng, upstream **không loopback và truy cập được**; không chép IP `10.0.2.3` của VirtualBox NAT nếu mạng khác. Giải quyết xung đột port 53 trước. Thay hai placeholder theo máy:

```powershell
$adapterGuid = 'THAY_BANG_GUID_ADAPTER'
$upstreamDns = 'THAY_BANG_IP_DNS_TRUY_CAP_DUOC'
Stop-Service OpenGuardKidsB05
$configPath = Join-Path $env:ProgramData 'OpenGuardKidsB05\config.json'
$config = Get-Content -LiteralPath $configPath -Raw | ConvertFrom-Json
$config.dns = [pscustomobject]@{ enabled = $true; upstream = $upstreamDns; adapter_guids = @($adapterGuid) }
$config | ConvertTo-Json -Depth 16 | Set-Content -LiteralPath $configPath -Encoding UTF8
Start-Service OpenGuardKidsB05
```

Quay lại Child, giữ Tray hiện, đợi applied. Kiểm tra proxy và Windows resolver (lệnh Python tại máy/phiên đọc được venv):

```powershell
nslookup blocked.example.test 127.0.0.1
nslookup www.google.com 127.0.0.1
.\.venv\Scripts\python.exe -c "import socket; print(socket.getaddrinfo('www.google.com',443))"
```

NXDOMAIN của miền giả `.test` đơn lẻ không chứng minh chặn: cần đối chiếu rule/response/notice. Google cần forced CNAME **và địa chỉ cuối**, Windows stub resolve được, browser SafeSearch hiện bật/khóa cho www.google.com. Ghi rõ browser resolver; chỉ tắt Secure DNS/DoH trong browser lab khi kiểm tra DNS hệ điều hành. DoH/VPN/IP trực tiếp là giới hạn cần kiểm tra riêng.

Sau ca, Stop-Service và đối chiếu restore với DNS/DHCP/static/v4/v6 gốc. Muốn tắt DNS lâu dài: stop, xác nhận restore, sửa `config.dns.enabled=false`, rồi start. Không xóa backup nếu recovery lỗi.

## 6. Chạy lại, quan sát, backup và gỡ

### 6.1. Chạy lại hôm sau

Không lặp bootstrap 4.3 hoặc tạo key/pepper/DB mới. Mở A theo 4.4, B theo 4.5; Parent Admin Start-Service nếu stopped, rồi Switch user Child. Cert lab 30 ngày; cấp lại cần cập nhật CA/pin có kiểm soát, không bỏ verify. Khi refresh mơ hồ/ReenrollmentRequired: stop service, tạo mã Parent mới cùng Child/SID và enroll lại; không xóa marker/replay refresh token.

### 6.2. Quan sát — Parent Admin

```powershell
Get-Service OpenGuardKidsB05
$agentState = Join-Path $env:ProgramData 'OpenGuardKidsB05'
Get-Content -LiteralPath "$agentState\status.json" -Raw
Get-Content -LiteralPath "$agentState\service.log" -Tail 80
```

Kiểm tra PID/session/SID, source measured/degraded, tuổi telemetry, server/applied version và lỗi sync; Running chưa đủ. Code ở `%ProgramFiles%\OpenGuardKidsB05\bin`, state/DPAPI credentials ở `%ProgramData%\OpenGuardKidsB05`, retry queue Child ở `%LOCALAPPDATA%\OpenGuardKidsB05\requests.sqlite`. Che secret/token trước chia sẻ evidence.

### 6.3. Dừng và gỡ — Parent Admin, từ root

```powershell
Stop-Service OpenGuardKidsB05
& "$env:ProgramFiles\OpenGuardKidsB05\bin\OpenGuardKids.exe" restore-dns
if ($LASTEXITCODE) { throw 'DNS restore that bai: giu backup de phuc hoi' }
Get-DnsClientServerAddress | Format-Table -AutoSize
.\scripts\uninstall_agent.ps1
```

Đối chiếu DNS gốc trước coi hoàn tất. Uninstall mặc định giữ state; chỉ `-PurgeData` khi chủ động bỏ dữ liệu lab, đã backup/restore DNS. Installer từ chối state cũ: quyết định giữ phục hồi hay purge trước clean reinstall. Không xóa DNS backup thủ công. Khi Agent đã dừng/gỡ, Ctrl+C Vite/backend. Dừng backend không đồng nghĩa dừng Agent: policy offline vẫn thi hành.

### 6.4. Backup/restore SQLite

Trong terminal nạp server.env.json, dùng backup API (không copy riêng `.db` khi WAL đang hoạt động):

```powershell
$lab = Join-Path $env:ProgramData 'OpenGuardKidsProjectLab'
$backupPath = Join-Path $lab ('backup-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.sqlite3')
.\.venv\Scripts\python.exe -m server.app.db.backup backup --database "$lab\server.db" --destination $backupPath
```

Restore **sau khi dừng backend A**, dùng đúng file backup đã tạo:

```powershell
.\.venv\Scripts\python.exe -m server.app.db.backup restore --source $backupPath --database "$lab\server.db"
```

Khởi động lại, kiểm tra health/login/count dữ liệu. Restore DB cũ có thể lệch credential rotation với Agent: đối chiếu identity/re-enroll nếu cần, không replay token. Giữ ACL và bảo vệ backup như dữ liệu gia đình.

## 7. Test tự động trước đo ổn định

Từ root, không chạy đồng thời benchmark. Dừng Vite cũ để Playwright không reuse server sai chế độ/cổng. Lưu log và exit code, không lấy số test lịch sử thay kết quả mới.

```powershell
Set-Location -LiteralPath $repo
.\.venv\Scripts\python.exe scripts/check_structure.py
$env:QT_QPA_PLATFORM = 'offscreen'
.\.venv\Scripts\python.exe -m pytest server/tests agent/tests -q
Remove-Item Env:QT_QPA_PLATFORM -ErrorAction SilentlyContinue
Set-Location dashboard
npm.cmd test
npm.cmd run typecheck
npm.cmd run build
npx.cmd playwright install firefox
$env:VITE_API_MODE = 'demo'
Remove-Item Env:OGK_DEV_API_TARGET -ErrorAction SilentlyContinue
Remove-Item Env:NODE_EXTRA_CA_CERTS -ErrorAction SilentlyContinue
npx.cmd playwright test --reporter=list
```

Offscreen chỉ dùng test; bỏ trước chạy Tray thật. Mỗi lệnh phải exit 0; pytest in passed nhưng crash khi thoát vẫn FAIL. Khi quay lại app API, khởi động Vite theo 4.5.

**Live E2E có fixture riêng:** `dashboard/e2e/08-live-api.spec.ts` đòi `parent@ogk.local`, `child@ogk.local`, key ID `live-e2e-key-1`, Bé Minh (Live API), request/report cố định và kết thúc bằng delete-all. DB mục 4 không phải fixture đó. Không chạy `VITE_API_MODE=api npx playwright test` trên dữ liệu cần giữ hoặc hứa tự pass trên DB trống. Chuẩn bị DB tách biệt đúng fixture, hoặc làm thủ công mục 8; thiếu fixture ghi BLOCKED. Demo E2E không thay live integration/native acceptance.

## 8. Test case nghiệm thu toàn dự án

Mỗi ca ghi **PASS/FAIL/BLOCKED/NOT RUN**, expected/actual, ngày giờ, commit, SHA-256 binary, Windows build, CPU/RAM/VM, SID/session, adapter và evidence. Bảng là **kỳ vọng**, không phải danh sách đã đạt. Ca test cần dữ liệu phụ/fault injection thực hiện trong lab và DB có thể bỏ; ca xóa dữ liệu làm cuối cùng.

| ID / người chính | Bước kiểm tra | Tiêu chí cần đạt |
|---|---|---|
| DEP-01 / TV1+TV3 | Lab rỗng → migration → health qua Vite → Parent login | Health/WAL/foreign_keys đúng; thấy Child Lab, không lỗi proxy/API |
| DEP-02 / TV1 | Tài khoản thử phụ nhập sai 5 lần, thử trong 15 phút | Lockout đúng hạn; không tự khóa tài khoản quản trị duy nhất |
| DEP-03 / TV1+TV3 | Logout, dùng session cũ; mutation thiếu CSRF | API từ chối, UI không báo thành công giả |
| DEP-04 / TV1 | Fixture hai gia đình cùng test DB; session B đọc/sửa device A | Ownership từ chối; không đọc chéo. Chưa tạo fixture thì BLOCKED |
| DEP-05 / TV1+TV2 | Mã ghép hợp lệ, dùng lại, quá 10 phút | Một lần dùng, đúng device/Child/SID, không nhân device |
| DEP-06 / TV2 | Install/enroll, Child active, xem service/Tray/status | LocalSystem Session 0, helper đúng Child, Tray công khai, telemetry mới |
| DEP-07 / TV1+TV3 | Policy hợp lệ; hai tab lưu cùng version; lịch sai/trùng | Ed25519 hợp lệ, conflict stale update, không ghi dữ liệu sai |
| DEP-08 / TV1+TV2 | 30 lần đổi policy, đo save API → Agent applied | Tất cả ≤60s; raw samples/p50/p95/max; Saved không là Applied |
| DEP-09 / TV2 | Active, idle >300s, Win+L/unlock, đổi foreground | Chỉ active/unlocked/fresh được cộng; gap minh bạch, không title/URL |
| DEP-10 / TV2+TV3 | Quota ngắn/lịch sắp hết; xem cảnh báo/grace | Cảnh báo theo ngưỡng; grace 60s cho lịch/quota, khóa ≤5s sau grace; manual/app block không grace |
| DEP-11 / TV2 | Chặn fixture tên/hash, đổi tên exe, chạy đối chứng Parent | Child bị chặn theo hash; Parent/System không bị đóng |
| DEP-12 / TV1+TV3 | Child xin thêm giờ, Parent approve hai lần | Một quyết định/grant, đúng scope/expiry; không vượt manual lock/quota ngoài scope |
| DEP-13 / TV2+TV3 | Request offline, restart helper, reconnect | Queue bền vững, cùng UUID, không mất/nhân; hiển thị chưa gửi |
| DEP-14 / TV1+TV2 | 30 lệnh online đến native ACK; integration expiry/replay/lost ACK | Mỗi lệnh khẩn <5s; delivered khác executed; replay không nhân effect/kéo dài grant |
| DEP-15 / TV2 | Native fallback qua harness xác thực Child/helper | Guard SID/session; WTS DISCONNECTED trước ACK SESSION_DISCONNECTED; không suy từ unit tests |
| DEP-16 / TV2 | Kết thúc helper của Child, chờ phục hồi | Degraded rõ; restart bounded, không đoán/bù usage; đúng phiên khi phục hồi |
| DEP-17 / TV1+TV2 | DNS UDP/TCP IPv4/IPv6, block/allow, domain boundary | Listener loopback/rule đúng; không forward vào chính proxy |
| DEP-18 / TV1+TV2 | Google qua proxy, Windows stub, browser SafeSearch | Forced CNAME + địa chỉ cuối; browser bật/khóa cho www.google.com |
| DEP-19 / TV1+TV3 | Protected allowlist, 6 nhóm, ≥200 mục; bộ mẫu có provenance | Protected rule giữ ưu tiên; ≥95%/50 mẫu phân loại và 0 false positive/20 mẫu giáo dục |
| DEP-20 / TV2 | Stop/crash recovery/uninstall DNS DHCP/static/v4/v6 | Restore đúng mode/thứ tự/GUID; lỗi giữ backup/rollback, không sót loopback khi proxy đã gỡ |
| DEP-21 / TV2 | Online preflight, ngắt riêng NIC ≥600s, bật lại | Local policy còn áp, không mất telemetry kéo dài/helper thay bất thường; không giả DNS/online |
| DEP-22 / TV1+TV2 | NIC còn chạy, API dừng ≥600s; tạo event/request rồi reconnect | Cache đúng, queue bền; đối chiếu UUID/ACK local/server không mất/nhân |
| DEP-23 / TV2 | Active ≥3600s với input xác định, clock ổn định | Sai số ≤±30s/giờ; ghi elapsed/credited/degraded/PID/clock; probe ngắn không thay đủ giờ |
| DEP-24 / TV2 | Restart service, reboot Windows bình thường, Child login | Checkpoint không giảm, autostart/helper/Tray đúng; cold start cưỡng bức không là unattended reboot PASS |
| DEP-25 / TV2 | Sleep/resume S3 trên phần cứng hỗ trợ | Không cộng sleep, resume đo đúng; VM thiếu S3 ghi BLOCKED/cần máy đối chứng |
| DEP-26 / TV2 | Lùi UTC 3h trong lab riêng, sau đó phục hồi/đối chiếu server | CLOCK_SUSPECT, không tăng usage/quota giả hoặc kéo dài grant; không thử trên máy đang dùng |
| DEP-27 / TV1+TV2 | Sai pin/public policy key trong config lab đã backup, rồi phục hồi | TLS/policy sai bị từ chối; không HTTP fallback/tắt verify; không log secret |
| DEP-28 / TV1+TV3 | Parent/child-view report so DB/event UUID/audit | Đúng Child/timezone/top 10/ngày/tuần; không cộng đôi; trẻ không sửa/xóa |
| DEP-29 / TV1 | DB test có hàng >90 ngày/mới; retention và backup/restore | Xóa đúng tuổi/phạm vi, giữ dữ liệu mới; integrity/migration/ownership sau restore đúng |
| DEP-30 / cả nhóm | Cuối cùng: delete-all, chờ Agent ACK, kiểm tra restart | Server + agent/Child cache purge đúng, tombstone/ACK idempotent; DNS restore |
| DEP-31 / TV2+TV3 | Xem log/telemetry/IPC; đóng/thiếu Tray trong lab | Không title/URL/screenshot/keylog/secret; thiếu Tray dừng measurement/enforcement, báo degraded |
| DEP-32 / TV1+TV2 | DNS độc lập/DoH/DoT/IP trực tiếp; VPN nếu có lab | Báo đúng đường vòng/giới hạn quan sát; không hứa chặn tuyệt đối admin/VPN/DoH |

Đối chiếu [PROJECT_BRIEF T01–T23](../../docs/PROJECT_BRIEF.md), [traceability](../../docs/REQUIREMENTS_TRACEABILITY.md), [UI test plan](../../docs/UI_UX_TEST_PLAN.md), [M1–M6](../../docs/BaoCaoKyThuatMang.md). Mỗi người viết module tự kiểm thử module: TV1 API/DB/resolver, TV2 Windows/counter/sync/adapter, TV3 Dashboard/Tray, rồi review chéo. Không tự bỏ ca bắt buộc khi thiếu môi trường.

## 9. Kết luận ổn định và bằng chứng

Thứ tự chạy: **smoke 4–5 → regression 7 → clock/stability ngắn → functional/native → campaign ≥1 giờ/hai outage → lifecycle/DNS restore → delete-all**. Không build/pytest/profiler hoặc để host sleep trong cửa sổ đo.

1. Chạy `python scripts/tv2_clock_probe.py > clock-probe.jsonl` bằng CPython trên Windows lab và host nếu VM. Probe chỉ đọc; UTC/QPC lệch lớn/clock correction chưa rõ thì điều tra môi trường trước campaign dài, không nới freshness/sai số.
2. Probe 300s: service/helper PID ổn định ngoài fault injection, source measured, telemetry/effective status age ≤5000ms, đủ timing stage, không timeout/hang lặp chưa giải thích. Ghi CPU/RAM và lỗi HTTPS theo phase. Probe này không thay usage một giờ.
3. Campaign: đủ active duration ≥3600s, sai số ≤±30s, NIC/API outage riêng ≥600s mỗi pha, đủ latency samples/UUID/ACK, không helper replacement bất thường. Backend loopback vẫn có thể chạy khi NIC mất: không đánh đồng hai outage.
4. M4 lấy ≥30 mẫu mỗi pha, mean/p50/p95/max và đường cache/forwarding rõ. CPU/RAM chưa có budget sản phẩm thống nhất thì báo số đo, không tự đặt ngưỡng PASS mới; theo dõi không tăng bộ nhớ vô hạn qua pha.
5. Evidence dưới `docs/evidence/`: `ID | environment | steps | expected | actual | status | log/raw JSON/CSV | reviewer`, kèm commit/binary hash, thời lượng, số mẫu, trace/profiler có bật không. Che secret; source tests không thay native binary evidence.
6. Chỉ kết luận **ổn định trong phạm vi lab đã đo** khi regression exit 0, mọi ca bắt buộc phù hợp môi trường đạt trên cùng candidate, không còn lỗi telemetry/usage/offline và lifecycle/DNS recovery đạt. Ca bắt buộc FAIL/BLOCKED nghĩa là chưa nghiệm thu đủ; video/UI chạy được không thay kết luận này.

`setup_tv2_vm_lab.ps1`/watcher bên dưới chỉ dành cho VM OGK-TV2-Win11 đã có Child/ogklab, shared source, CPython và C:\lab. Có ngắt NIC, khóa phiên, delete/uninstall; không chạy trên host hoặc lab mục 4 như lệnh mở app thường. Sau agent đổi mã phải build/cài đúng binary và đo lại, không gán kết quả bản cũ cho bản mới.

## 10. Docker/Nginx và triển khai ngoài lab

[deploy/README.md](../../deploy/README.md) mô tả `.env`, cert hostname, Compose, SQLite volume, backup/restore và pin/key rotation. Stack hiện chỉ copy/build server + contracts; Nginx chuyển toàn bộ request tới FastAPI, **chưa host Dashboard static**. `npm run build` chỉ sinh dashboard/dist, chưa publish nó vào Compose. Muốn public toàn hệ thống cần cấu hình host frontend và route API/WebSocket cùng origin, không coi backend healthy là hoàn tất web app.

Không dùng CA/key/account lab cho production. Cần Parent/child-view riêng (hiện chưa có CLI bootstrap production), HTTPS/SAN/firewall đúng, secure cookies, key/pin/CA hợp lệ, retention/backup. Không phân phối server private key, DB/password/pepper sang máy Child; network.json chỉ mang CA/public policy key/pin cần thiết. Hướng dẫn localhost không tự dùng cho server LAN.

## 11. Xử lý lỗi thường gặp

| Lỗi | Hướng xử lý |
|---|---|
| npm.ps1 bị chặn | Dùng npm.cmd/npx.cmd, không đổi policy toàn máy |
| ENOSPC/no space/venv không copy launcher | Kiểm tra ổ source/TEMP/lab, giải phóng/chọn ổ khác rồi cài lại; không xóa DB/key/backup |
| Python/PySide6/pywin32 import lỗi | CPython 3.13 x64, đúng venv, không PyPy/copy venv giữa máy |
| UI sai Demo/API | Dừng Vite, đặt biến rồi mở lại; tránh Playwright reuse server cũ |
| Proxy 502/ECONNREFUSED | A còn chạy, target HTTPS8443 đúng, bind loopback không phải địa chỉ LAN |
| CA/pin/hostname/expiry lỗi | NODE_EXTRA_CA_CERTS trước Node, cert/SAN/clock/pin đúng; không tắt verify |
| Login thật thất bại | Account đúng accounts.json/DB, không dùng fixture Demo; kiểm tra lockout |
| Enrollment/signing 503 | Nạp server.env.json trước start; giữ nguyên pepper/key qua lần chạy |
| POLICY_NOT_FOUND | Tạo policy đầu tiên theo 5.3 rồi reload, không suy là Agent đã áp |
| Running nhưng không Tray/usage | Child Standard active, SID đúng, tray khả dụng, telemetry/status mới; không mở thêm helper |
| Windows unlock rồi lại khóa | Parent hủy manual-lock intent và đợi ACK |
| ReenrollmentRequired | Stop, Parent cấp mã mới cùng Child/SID, enroll; không xóa marker/replay refresh |
| DNS mất mạng | Stop, restore-dns, đối chiếu DHCP/static/v4/v6; giữ backup nếu lỗi |
| Campaign fail nhưng unit pass | Phạm vi khác nhau; lưu lỗi và điều tra rồi đo lại, không đánh dấu native pass |

## 12. Chi tiết kỹ thuật Windows Agent và harness TV2

Phần tham chiếu giữ từ tài liệu Agent trước đây. Các điều kiện/giới hạn ở mục 1–11 vẫn áp dụng; không phải lệnh phải chạy thêm sau mỗi lần mở Demo.

The entry point is `agent/windows/cli.py`. A single PyInstaller onedir bundle
provides `service`, `helper`, `enroll`, `restore-dns` and `diagnostics` roles.
The existing service and directory identifier `OpenGuardKidsB05` is retained
for compatibility; the enrolled runtime now also implements B06–B10.

## Build

Run from the repository root on Windows with a normal CPython installation:

```powershell
.\scripts\build_windows_agent.ps1 -PythonExe .\.venv\Scripts\python.exe
```

The result is `runtime/dist/OpenGuardKids/OpenGuardKids.exe` plus `_internal`.
Distribute the **entire directory**. The build includes Qt Windows plugins,
pywin32, cryptography, timezones and contract schemas/catalog data.
`scripts/requirements-windows-build.txt` pins the packaging tool.

## Configuration and installation

Create a standard local Child account. Obtain the HTTPS origin, approved SPKI
pins and Ed25519 policy verification keys from the backend administrator.
The backend public signing key must correspond to its configured private key.
An example network JSON shape is:

```json
{
  "server": {
    "url": "https://your-server.example",
    "pins": ["sha256/BASE64_SHA256_OF_SERVER_SPKI"],
    "policy_keys": {"your-key-id": "BASE64_RAW_ED25519_PUBLIC_KEY"}
  },
  "dns": {
    "enabled": true,
    "upstream": "YOUR_NON_LOOPBACK_RESOLVER_IP",
    "adapter_guids": ["YOUR_ADAPTER_GUID"]
  }
}
```

Replace the placeholders. For a private CA, add `server.ca_bundle` containing
the path to its PEM CA file; the installer copies it into protected state.
Get adapter GUIDs with `Get-NetAdapter | Select-Object Name,InterfaceGuid`.
Choose an upstream reachable from that network. DNS listeners bind only to
127.0.0.1 and ::1, UDP/TCP port 53. Another port-53 service prevents activation.
When DNS is deliberately disabled, set `dns.enabled` to false.

In an elevated PowerShell terminal:

```powershell
.\scripts\install_agent.ps1 `
  -AgentDirectory .\runtime\dist\OpenGuardKids `
  -ChildAccount Child -NetworkConfig .\network.json
.\scripts\enroll_agent.ps1
```

Create a fresh enrollment code in the Parent application and enter it at the
protected prompt. Do not put codes or tokens on the command line. The installer
leaves the service stopped until enrollment; the enrollment script starts it.
Sign into Child to see the Tray. A service in Session 0 launches and supervises
the helper inside the actual active Child session; no user-writable autostart
script or scheduled logon task is needed.

Code resides under `%ProgramFiles%\OpenGuardKidsB05\bin`, readable/executable
by users and writable only by SYSTEM/Administrators. State resides under
`%ProgramData%\OpenGuardKidsB05`, accessible only by SYSTEM/Administrators.
Credentials are machine-bound DPAPI ciphertext. Enrollment requires the
service to be stopped. A fresh parent code for the same Child/SID reauthorizes
the existing device and preserves usage and pending queues. A different device
identity or a former deletion tombstone resets device-specific state.

## Runtime behavior

- The service measures fresh Child helper observations. Repeated samples do
  not consume usage or break continuity; stale/locked/idle/sleep samples do not
  earn usage. Whole-second event intervals do not overlap. App transitions with
  unknown ownership remain unattributed. SQLite checkpoints survive restart.
  The helper also reads the native WTSINFOEX session lock flag: this Windows 11
  lab can report the `Default` input desktop while WTS already reports a locked
  session. Only the validated session/state prefix is read; user/domain names
  from that API are not stored. See Microsoft's [session flag definitions](https://learn.microsoft.com/en-us/windows/win32/api/wtsapi32/ns-wtsapi32-wtsinfoex_level1_w).
- The verified signed policy drives app hash/name rules, daily/category quotas,
  schedules, grace, manual lock, grants and domain rules. Clock rollback/skew
  prevents granting exemptions or executing new commands and emits a gap event.
- Heartbeats run every 60 seconds. A separate policy reconciliation interval
  defaults to 15 seconds, bounded at 1–30 seconds. Network calls and reconnect
  backoff run outside the enforcement loop. WSS notifications wake durable
  command polling; normal polling continues when WSS is unavailable.
  Verified HTTP keep-alive connections reduce handshake overhead and are renewed
  within 60 seconds with CA/hostname/SPKI checks; implicit unverified reconnect
  and automatic mutation replay are disabled. Polling falls back every second,
  commands and authenticated helper samples wake enforcement immediately.
  A dedicated command thread owns its SQLite inbox and ACKs independently of
  ordinary uploads; the WSS thread wakes that command thread. Slow event uploads
  or policy/grant requests cannot hold urgent delivery behind their network I/O.
- Intent/effect/result persistence prevents command replay from extending a
  grant. LOCK_SESSION is acknowledged only after the supervised helper reports
  the session locked, or the guarded Session 0 fallback observes the configured
  Child session disconnected. After two seconds without lock confirmation the
  service requests a nonblocking WTS disconnect, rechecking SID/session and
  standard-account membership. Its API return is not an ACK. Native disconnect
  confirmation persists manual-lock intent with result `SESSION_DISCONNECTED`,
  distinct from `SESSION_LOCKED`; Parent command responses expose `result_code`.
  Expired commands cannot start fallback. Recovery observes an already
  disconnected Child without repeating the native action. These additions still
  require native acceptance on the rebuilt executable.
  Server approval grants and child requests persist offline.
- Tray display uses service usage/grace, rather than another local countdown.
  Missing/invisible Tray means degraded telemetry and stops process enforcement
  and measurement. Supervised restart has a bounded budget. The helper never
  receives device credentials and collects no window title, URL or screenshot.
  A helper superseded after service recovery exits when the trusted service
  rejects its old PID. Offline requests remain in SQLite until service acceptance;
  a lost acknowledgment retries the same request UUID.
- DNS activates only after a verified policy exists. Adapter work and Windows
  DNS cache flushing run outside enforcement. Applied-version reporting waits
  for DNS activation/cache flushing when enabled. Failed activation rolls back;
  startup recovers retained backups before creating new ones. DHCP is restored
  as DHCP, while static address order is preserved. DNS filtering cannot close
  existing web connections or override a browser's independent resolver/cache.
  Blocked-domain notices reach the active Child Tray through a bounded queue;
  query names are not uploaded as browsing history.
  SafeSearch replies contain the forced CNAME and its resolved terminal A/AAAA
  records: a CNAME alone can display in nslookup while Windows getaddrinfo and
  browsers fail. Target lookups use the upstream cache; target failures return
  SERVFAIL rather than an unfiltered search address. The configured search
  hostname is currently www.google.com; country-specific Google domains are
  not automatically covered.

Logs and `status.json` are in protected state. Child request retry state is in
`%LOCALAPPDATA%\OpenGuardKidsB05\requests.sqlite`. DELETE_ALL_DATA clears device
usage/events/requests/policy, the Child cache and logs, persists a deletion
tombstone, retries the command ACK, then stops and restores DNS. Minimal command
results remain for idempotence until administrative data purge/re-enrollment.
DPAPI credentials and pending-refresh markers are removed only after the server
acknowledges deletion. Operational configuration remains for administrative recovery.

## Stop, DNS recovery and uninstall

Use an elevated terminal:

```powershell
Stop-Service OpenGuardKidsB05
& "$env:ProgramFiles\OpenGuardKidsB05\bin\OpenGuardKids.exe" restore-dns
.\scripts\uninstall_agent.ps1
```

Normal stop restores DNS while the proxy still answers. Recovery also restores
retained `dns-backups/*.json` after an unclean stop. Uninstall refuses to remove
code while DNS recovery fails or backups remain. Data is kept by default; use
`-PurgeData` only when intentionally removing the device's local data. Do not
delete recovery JSON manually while an adapter still points at loopback.
The installer rejects an existing installation/state: review retained state
before a clean reinstall. A lost refresh response may require re-enrollment;
the agent avoids replaying a potentially consumed refresh token.

## Reproducible disposable VM acceptance

`scripts/setup_tv2_vm_lab.ps1` and `scripts/tv2_vm_acceptance.py` are lab tools,
not production installers. They assume the dedicated Windows VM, Child/ogklab
accounts and local `C:\lab` layout. Run setup elevated after copying the source
locally under `C:\lab\tv2-source`. The temporary acceptance task and local lab backend run protected local
code; the acceptance task removes itself after success. Lab credentials/TLS
private keys/database remain in protected `C:\lab\tv2-lab`, outside Git.

The harness preserves the old B05 install, exercises DHCP/static restore,
installs/enrolls the frozen agent, checks live DNS/SafeSearch/hash enforcement,
collects 30 latency/resource samples, confirms native session lock, restarts the
service and VM, tests local data deletion, uninstalls and verifies DNS, then
reinstalls the tested bundle using a fresh parent code for the same device.
The host watcher launches only the fixed benign renamed-app fixture as Child
when cross-session process creation is denied. It requires Child sign-in/unlock at
the corresponding steps. Inspect `C:\lab\tv2-progress.json` and
`C:\lab\tv2-acceptance.json`; an assertion or missing observation is a failure.
Consult repository evidence for actual results and explicitly unrun cases.

For the longer, separate performance/network/usage campaign, run setup with
`-ExtendedOnly` and start `scripts/watch_tv2_extended_acceptance.ps1` on the host.
This collects 30 samples per baseline/resource/DNS mode, disconnects only the
dedicated VM NIC for ten minutes, stops only the lab backend for ten minutes,
and measures one hour of active usage. The backend is loopback, so NIC loss
and API outage are distinct phases. The watcher sends a visible Child-session
Shift press/release every 30 seconds to maintain the defined active-input
condition and restores the VM NIC in `finally`. Do not run other test workloads
or switch/log out Child during this measurement. Results are written to
`C:\lab\tv2-extended-acceptance.json`; these scripts alone do not prove a pass.

Before rerunning the long campaign, diagnose stability with an elevated VM
PowerShell terminal and the lab Child signed in:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "\\VBOXSVR\ogk\scripts\setup_tv2_vm_lab.ps1" -Rebuild -StabilityOnly
```

This copies source to the protected local lab directory, builds/upgrades the
candidate, and starts a five-minute SYSTEM timing task. Switch to Child after
starting it. `C:\lab\tv2-stability.json` records PID continuity, telemetry age,
CPU, timing samples for collection/IPC/counter/enforcement/HTTPS, and error
counts. Slow operations (>=500ms) are always logged; `timing_trace` enables all
timings only during this short probe and is restored afterward. No request
bodies, tokens, query names or Python locals are exported. The 5-second
freshness limit remains unchanged. Do not run pytest/build/profilers during the
timed window. The probe rejects missing timing stages and does not replace the
one-hour +/-30-second acceptance run.

The final native checks now also suspend only the verified lab Child helper,
require WTS `DISCONNECTED` and `SESSION_DISCONNECTED` ACK in under 5 seconds,
then clear the manual lock. Child sign-in is required after that test. Physical
S3 sleep and a fully unattended reboot are separate acceptance items.

For one continuous acceptance sequence after an agent change, run setup with
`-Rebuild -CampaignOnly` elevated in the dedicated VM, then sign into Child.
On the host use `scripts/watch_tv2_extended_acceptance.ps1 -Campaign campaign
-TimeoutSeconds 7800`. The fixed protected SYSTEM runner performs stability,
30 policy/command latency samples, the existing one-hour/two-outage campaign,
then native grace/disconnect checks. It stops on a failed phase. Results are in
`C:\lab\tv2-campaign-acceptance.json`, with binary SHA-256 checked again at the
end. Child unlock/sign-in is required at the final native checks; the watcher
does not authenticate users. S3, unattended reboot and final lifecycle/release
remain separate items. Do not copy sources or rebuild while this task runs.

Discovery hashing now has a bounded five-second per-process cache, keyed by
PID/creation time/SID/session/path and file metadata. New identities, changed
metadata, expiration and a backward clock require a new digest. A file changed
during hashing is rejected. This only avoids repeated discovery reads: the
native executor still holds a process handle and independently rehashes and
revalidates the target immediately before terminating it.

WTS RPC calls use explicit `ctypes.WinDLL` bindings so they release the GIL.
The service reuses only its authenticated live helper on the same active
console; discovery and helper launch still validate Child identity and token.
The helper reads native lock notifications immediately and runs WTS lock-state
cross-checks on a separate thread. An unknown lock state or an unavailable
input desktop stops usage credit and cannot create a successful locked ACK.
These changes require rebuilding the frozen executable; copying lab scripts
alone does not update the installed runtime. Their acceptance remains pending
until the new binary completes the timed and native checks.

Before repeating a long timed run on a replacement lab machine, collect a
read-only Windows clock comparison with CPython:
`python scripts/tv2_clock_probe.py > clock-probe.jsonl`.
It compares native QPC, tick count and both Windows UTC APIs, and records the
current time-adjustment state without changing it. This diagnostic does not
replace the acceptance tests or change their thresholds. The current one-vCPU
VM showed substantial UTC/QPC disagreement even with its NIC connected and the
stack profiler stopped; see the 2026-12-08 clock/profile findings. No sole root
cause has been confirmed. Do not treat its 605-second diagnostic NIC outage as
M5 acceptance: the API was already offline before that diagnostic.
