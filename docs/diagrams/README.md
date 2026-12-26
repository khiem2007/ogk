# Class diagrams

Các file `.mmd` bên dưới là sơ đồ Mermaid độc lập, được lập từ mã nguồn chạy thực tế. Các mũi tên giữa hai file khác nhau không được nối; xem phần ghi chú đầu mỗi sơ đồ để biết phạm vi. Sơ đồ tập trung vào class, kiểu dữ liệu, kế thừa và quan hệ sử dụng của ứng dụng; không bao gồm test, migration, tài liệu, cấu hình triển khai hay class nội bộ của script chẩn đoán/lab.

| File | Phạm vi |
|---|---|
| [class-diagram-server-domain-contracts.mmd](./class-diagram-server-domain-contracts.mmd) | Entity/ORM của server và contract Python dùng chung |
| [class-diagram-server-api-services.mmd](./class-diagram-server-api-services.mmd) | API, DTO, auth, service, database và khởi tạo ứng dụng |
| [class-diagram-agent-core-sync.mmd](./class-diagram-agent-core-sync.mmd) | Core policy/usage/enforcement, đồng bộ, outbox, credentials và network |
| [class-diagram-agent-windows-tray-dns.mmd](./class-diagram-agent-windows-tray-dns.mmd) | Windows service/helper/IPC, Tray, DNS resolver và luật lọc |
| [class-diagram-dashboard-contracts.mmd](./class-diagram-dashboard-contracts.mmd) | Dashboard React, API client, kiểu dữ liệu và contract liên quan |

## Render thành SVG

Từ thư mục gốc repo, dùng PowerShell và Node.js/npm. Lệnh dùng Mermaid CLI qua `npx`; SVG được tạo cạnh file nguồn:

```powershell
$diagrams = Get-ChildItem docs\diagrams\class-diagram-*.mmd
foreach ($diagram in $diagrams) {
    $svg = [System.IO.Path]::ChangeExtension($diagram.FullName, ".svg")
    npx --yes --package @mermaid-js/mermaid-cli mmdc -i $diagram.FullName -o $svg
}
```

Chỉ cần render một phần thì thay `$diagrams` bằng đường dẫn `.mmd` cần vẽ. Không cần thêm dependency vào dự án.
