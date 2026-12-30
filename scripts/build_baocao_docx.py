"""Generate docs/BaoCao.docx (20-30 pages) using pure Python stdlib OOXML + headless browser PNG diagrams.

Usage:
    py -3.13 scripts/build_baocao_docx.py
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import struct
import subprocess
import tempfile
from xml.sax.saxutils import escape as xml_escape
import zipfile


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DOCX = ROOT / "docs" / "BaoCao.docx"
SAFESEARCH_PNG = ROOT / "docs" / "evidence" / "TV2-SafeSearch-Edge-2026-12-07.png"


# ---------------------------------------------------------------------------
# Crisp vector SVG diagrams rendered to PNG via headless Edge/Chrome
# ---------------------------------------------------------------------------

SVG_ARCH = """<svg viewBox="0 0 1100 540" xmlns="http://www.w3.org/2000/svg" style="background:#ffffff;font-family:'Segoe UI',Arial,sans-serif;">
  <defs>
    <marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#1e293b"/>
    </marker>
    <marker id="arr-b" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#1d4ed8"/>
    </marker>
    <marker id="arr-o" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#c2410c"/>
    </marker>
  </defs>

  <text x="550" y="30" text-anchor="middle" font-size="18" font-weight="700" fill="#0f172a">KIẾN TRÚC TỔNG THỂ HỆ THỐNG PHÂN TÁN OPENGUARD KIDS &amp; 3 RANH GIỚI TIN CẬY</text>

  <!-- Box 1: Child Windows PC -->
  <rect x="24" y="52" width="446" height="464" rx="12" fill="#f8fafc" stroke="#1e40af" stroke-width="2.2"/>
  <rect x="24" y="52" width="446" height="36" rx="12" fill="#1e3a8a"/>
  <text x="247" y="75" text-anchor="middle" font-size="13.5" font-weight="700" fill="#ffffff">MÁY TÍNH CỦA TRẺ (Windows 10/11 x64)</text>

  <!-- Session 0 Service -->
  <rect x="44" y="104" width="406" height="170" rx="9" fill="#eff6ff" stroke="#2563eb" stroke-width="1.8"/>
  <text x="247" y="126" text-anchor="middle" font-size="13" font-weight="700" fill="#1e3a8a">OGK-Agent Service (Session 0 · LocalSystem)</text>
  <rect x="58" y="138" width="184" height="54" rx="6" fill="#ffffff" stroke="#93c5fd" stroke-width="1.2"/>
  <text x="150" y="158" text-anchor="middle" font-size="11" font-weight="700" fill="#0f172a">Agent Core (Pure Python)</text>
  <text x="150" y="174" text-anchor="middle" font-size="10" fill="#475569">Policy Engine · UsageCounter</text>
  <text x="150" y="187" text-anchor="middle" font-size="10" fill="#475569">Grace 60s · Monotonic Clock</text>

  <rect x="254" y="138" width="182" height="54" rx="6" fill="#ffffff" stroke="#93c5fd" stroke-width="1.2"/>
  <text x="345" y="158" text-anchor="middle" font-size="11" font-weight="700" fill="#0f172a">Sync &amp; Enforcement</text>
  <text x="345" y="174" text-anchor="middle" font-size="10" fill="#475569">Ed25519 Verify · EventOutbox</text>
  <text x="345" y="187" text-anchor="middle" font-size="10" fill="#475569">Process SHA-256 · WTS Lock</text>

  <rect x="58" y="204" width="184" height="56" rx="6" fill="#fefce8" stroke="#ca8a04" stroke-width="1.3"/>
  <text x="150" y="224" text-anchor="middle" font-size="11" font-weight="700" fill="#854d0e">Loopback DNS Proxy</text>
  <text x="150" y="240" text-anchor="middle" font-size="10" fill="#334155">127.0.0.1:53 &amp; [::1]:53</text>
  <text x="150" y="253" text-anchor="middle" font-size="9.5" fill="#713f12">UDP/TCP · SafeSearch · Child-only</text>

  <rect x="254" y="204" width="182" height="56" rx="6" fill="#f0fdf4" stroke="#16a34a" stroke-width="1.3"/>
  <text x="345" y="224" text-anchor="middle" font-size="11" font-weight="700" fill="#166534">Local State (ProgramData)</text>
  <text x="345" y="240" text-anchor="middle" font-size="10" fill="#334155">SQLite WAL · DPAPI Creds</text>
  <text x="345" y="253" text-anchor="middle" font-size="9.5" fill="#15803d">ACL: SYSTEM / Admin only</text>

  <!-- Trust Boundary 3: Named Pipe -->
  <line x1="247" y1="274" x2="247" y2="338" stroke="#c2410c" stroke-width="2" stroke-dasharray="5,3" marker-start="url(#arr-o)" marker-end="url(#arr-o)"/>
  <rect x="74" y="292" width="346" height="32" rx="5" fill="#fff7ed" stroke="#ea580c" stroke-width="1.2"/>
  <text x="247" y="306" text-anchor="middle" font-size="10.2" font-weight="700" fill="#9a3412">Ranh giới tin cậy #3 — Named Pipe (DACL SYSTEM + Child SID)</text>
  <text x="247" y="319" text-anchor="middle" font-size="9.5" fill="#7c2d12">Xác thực PID/SID/Session · ≤4096B · Chặn đệ quy NT2</text>

  <!-- Interactive Session -->
  <rect x="44" y="342" width="406" height="92" rx="9" fill="#fdf2f8" stroke="#be185d" stroke-width="1.6"/>
  <text x="247" y="364" text-anchor="middle" font-size="12.5" font-weight="700" fill="#9d174d">Phiên tương tác của trẻ (Standard User · Không Admin)</text>
  <rect x="58" y="376" width="184" height="46" rx="6" fill="#ffffff" stroke="#f9a8d4" stroke-width="1.2"/>
  <text x="150" y="396" text-anchor="middle" font-size="11" font-weight="700" fill="#0f172a">PySide6 Tray &amp; Helper</text>
  <text x="150" y="411" text-anchor="middle" font-size="9.5" fill="#475569">Luôn hiện (NT1) · Xin giờ · Lý do NT4</text>

  <rect x="254" y="376" width="182" height="46" rx="6" fill="#ffffff" stroke="#f9a8d4" stroke-width="1.2"/>
  <text x="345" y="396" text-anchor="middle" font-size="11" font-weight="700" fill="#0f172a">Trình duyệt &amp; Ứng dụng</text>
  <text x="345" y="411" text-anchor="middle" font-size="9.5" fill="#475569">Stub Resolver → 127.0.0.1:53</text>

  <!-- Upstream DNS box -->
  <rect x="44" y="450" width="406" height="50" rx="8" fill="#ecfeff" stroke="#0891b2" stroke-width="1.5"/>
  <text x="247" y="471" text-anchor="middle" font-size="11.5" font-weight="700" fill="#155e75">Upstream DNS Unicast Phi-Loopback (Router / ISP / 1.1.1.1)</text>
  <text x="247" y="488" text-anchor="middle" font-size="9.8" fill="#0e7490">Lưu lượng TCP/HTTPS học tập đi thẳng Internet, không giải mã MITM</text>

  <!-- Arrows Agent <-> Server (Trust Boundary #2) -->
  <line x1="470" y1="168" x2="626" y2="168" stroke="#1d4ed8" stroke-width="2.2" marker-start="url(#arr-b)" marker-end="url(#arr-b)"/>
  <rect x="480" y="114" width="136" height="48" rx="6" fill="#eff6ff" stroke="#2563eb" stroke-width="1.2"/>
  <text x="548" y="130" text-anchor="middle" font-size="9.8" font-weight="700" fill="#1e3a8a">Ranh giới #2</text>
  <text x="548" y="143" text-anchor="middle" font-size="9.2" fill="#1d4ed8">HTTPS TLS 1.2+</text>
  <text x="548" y="156" text-anchor="middle" font-size="9.2" fill="#1d4ed8">SPKI Pin · Bearer 15m</text>

  <line x1="470" y1="224" x2="626" y2="224" stroke="#6d28d9" stroke-width="2" stroke-dasharray="6,3" marker-start="url(#arr)" marker-end="url(#arr)"/>
  <text x="548" y="216" text-anchor="middle" font-size="9.5" font-weight="700" fill="#5b21b6">WSS Notify (&lt; 5s)</text>
  <text x="548" y="238" text-anchor="middle" font-size="9" fill="#475569">Heartbeat 60s · Batch ≤100</text>

  <!-- Box 2: OGK Server -->
  <rect x="630" y="52" width="446" height="256" rx="12" fill="#f8fafc" stroke="#0f766e" stroke-width="2.2"/>
  <rect x="630" y="52" width="446" height="36" rx="12" fill="#0f766e"/>
  <text x="853" y="75" text-anchor="middle" font-size="13.5" font-weight="700" fill="#ffffff">MÁY CHỦ ĐIỀU PHỐI — OGK-SERVER (LAN / Lab HTTPS)</text>

  <rect x="650" y="102" width="406" height="46" rx="7" fill="#f0fdfa" stroke="#14b8a6" stroke-width="1.4"/>
  <text x="853" y="121" text-anchor="middle" font-size="11.5" font-weight="700" fill="#115e59">Nginx Reverse Proxy (TLS 1.2/1.3) hoặc Uvicorn HTTPS Lab</text>
  <text x="853" y="137" text-anchor="middle" font-size="9.8" fill="#334155">Ghi đè X-Forwarded-For · Log tối giản không chứa query nhạy cảm</text>

  <rect x="650" y="160" width="218" height="132" rx="7" fill="#ffffff" stroke="#0d9488" stroke-width="1.4"/>
  <text x="759" y="180" text-anchor="middle" font-size="11.5" font-weight="700" fill="#0f172a">FastAPI API v1 (/api/v1)</text>
  <text x="662" y="199" font-size="10" fill="#334155">• Auth Argon2id · Session 12h · CSRF</text>
  <text x="662" y="215" font-size="10" fill="#334155">• Enrollment 8 ký tự / 10p (HMAC)</text>
  <text x="662" y="231" font-size="10" fill="#334155">• Signed Policy Snapshot (Ed25519)</text>
  <text x="662" y="247" font-size="10" fill="#334155">• Ingest Dedup · Command Queue</text>
  <text x="662" y="263" font-size="10" fill="#334155">• Reports · Audit · Retention 90 ngày</text>
  <text x="662" y="279" font-size="10" fill="#334155">• RBAC: parent / child-view / admin</text>

  <rect x="880" y="160" width="176" height="132" rx="7" fill="#f0fdf4" stroke="#15803d" stroke-width="1.4"/>
  <text x="968" y="182" text-anchor="middle" font-size="11.5" font-weight="700" fill="#166534">SQLite WAL + Alembic</text>
  <text x="968" y="202" text-anchor="middle" font-size="10" fill="#334155">15 bảng · FK ON</text>
  <text x="968" y="218" text-anchor="middle" font-size="10" fill="#334155">busy_timeout = 5000ms</text>
  <text x="968" y="234" text-anchor="middle" font-size="10" fill="#334155">UNIQUE(device, event)</text>
  <text x="968" y="250" text-anchor="middle" font-size="10" fill="#334155">Online Backup/Restore</text>
  <text x="968" y="274" text-anchor="middle" font-size="9.5" font-weight="700" fill="#15803d">Shared Contracts</text>
  <text x="968" y="286" text-anchor="middle" font-size="9.2" fill="#475569">8 JSON Schema + 215 Domains</text>

  <!-- Arrow Dashboard <-> Server (Trust Boundary #1) -->
  <line x1="853" y1="308" x2="853" y2="376" stroke="#1d4ed8" stroke-width="2.2" marker-start="url(#arr-b)" marker-end="url(#arr-b)"/>
  <rect x="676" y="324" width="354" height="34" rx="6" fill="#eff6ff" stroke="#2563eb" stroke-width="1.2"/>
  <text x="853" y="338" text-anchor="middle" font-size="10.2" font-weight="700" fill="#1e3a8a">Ranh giới tin cậy #1 — HTTPS Same-Origin (/api/v1)</text>
  <text x="853" y="352" text-anchor="middle" font-size="9.4" fill="#1d4ed8">Cookie HttpOnly · SameSite=Lax · X-CSRF-Token · Ownership Query</text>

  <!-- Box 3: Web Dashboard -->
  <rect x="630" y="380" width="446" height="136" rx="12" fill="#f8fafc" stroke="#4f46e5" stroke-width="2"/>
  <rect x="630" y="380" width="446" height="34" rx="12" fill="#4338ca"/>
  <text x="853" y="402" text-anchor="middle" font-size="13" font-weight="700" fill="#ffffff">WEB DASHBOARD (React 19 · TypeScript · Vite 6 · Responsive Mobile)</text>

  <rect x="648" y="426" width="200" height="76" rx="7" fill="#ffffff" stroke="#a5b4fc" stroke-width="1.3"/>
  <text x="748" y="445" text-anchor="middle" font-size="11" font-weight="700" fill="#312e81">Vai trò Phụ huynh (parent)</text>
  <text x="748" y="462" text-anchor="middle" font-size="9.8" fill="#334155">Lịch 7×48 · Quota · App SHA-256</text>
  <text x="748" y="476" text-anchor="middle" font-size="9.8" fill="#334155">Lọc web 6 nhóm · Duyệt yêu cầu</text>
  <text x="748" y="490" text-anchor="middle" font-size="9.8" fill="#334155">Lệnh khẩn · Xóa dữ liệu 2 bước</text>

  <rect x="858" y="426" width="200" height="76" rx="7" fill="#ffffff" stroke="#a5b4fc" stroke-width="1.3"/>
  <text x="958" y="445" text-anchor="middle" font-size="11" font-weight="700" fill="#312e81">Vai trò Trẻ xem (child-view · NT5)</text>
  <text x="958" y="462" text-anchor="middle" font-size="9.8" fill="#334155">Xem cùng báo cáo ngày/tuần</text>
  <text x="958" y="476" text-anchor="middle" font-size="9.8" fill="#334155">Xem nhật ký sửa luật (Audit)</text>
  <text x="958" y="490" text-anchor="middle" font-size="9.8" fill="#334155">Chỉ đọc (GET policy · khóa PUT)</text>
</svg>"""


SVG_PROTOCOL = """<svg viewBox="0 0 1100 560" xmlns="http://www.w3.org/2000/svg" style="background:#ffffff;font-family:'Segoe UI',Arial,sans-serif;">
  <defs>
    <marker id="pa" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#1e293b"/>
    </marker>
    <marker id="pb" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#1d4ed8"/>
    </marker>
    <marker id="pr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#b91c1c"/>
    </marker>
  </defs>

  <text x="550" y="28" text-anchor="middle" font-size="17" font-weight="700" fill="#0f172a">SƠ ĐỒ TUẦN TỰ VÒNG ĐỜI GIAO THỨC: ENROLLMENT · SIGNED POLICY · OUTBOX · LỆNH KHẨN</text>

  <!-- Actors -->
  <rect x="30" y="46" width="180" height="40" rx="7" fill="#4338ca"/>
  <text x="120" y="71" text-anchor="middle" font-size="12" font-weight="700" fill="#fff">Parent Dashboard</text>
  <line x1="120" y1="86" x2="120" y2="540" stroke="#94a3b8" stroke-width="1.5" stroke-dasharray="5,4"/>

  <rect x="295" y="46" width="180" height="40" rx="7" fill="#0f766e"/>
  <text x="385" y="71" text-anchor="middle" font-size="12" font-weight="700" fill="#fff">OGK-Server (FastAPI)</text>
  <line x1="385" y1="86" x2="385" y2="540" stroke="#94a3b8" stroke-width="1.5" stroke-dasharray="5,4"/>

  <rect x="575" y="46" width="210" height="40" rx="7" fill="#1e3a8a"/>
  <text x="680" y="71" text-anchor="middle" font-size="12" font-weight="700" fill="#fff">OGK-Agent Service (Session 0)</text>
  <line x1="680" y1="86" x2="680" y2="540" stroke="#94a3b8" stroke-width="1.5" stroke-dasharray="5,4"/>

  <rect x="875" y="46" width="195" height="40" rx="7" fill="#9d174d"/>
  <text x="972" y="71" text-anchor="middle" font-size="12" font-weight="700" fill="#fff">Helper / Tray (Phiên Child)</text>
  <line x1="972" y1="86" x2="972" y2="540" stroke="#94a3b8" stroke-width="1.5" stroke-dasharray="5,4"/>

  <!-- Phase 1 -->
  <rect x="20" y="98" width="1060" height="94" rx="6" fill="#eff6ff" fill-opacity="0.55" stroke="#bfdbfe"/>
  <text x="32" y="114" font-size="10.5" font-weight="700" fill="#1e3a8a">Pha 1 — Ghép đôi thiết bị (Enrollment · Ghi nhận đồng ý Nghị định 13/2023)</text>
  <line x1="120" y1="132" x2="380" y2="132" stroke="#1d4ed8" stroke-width="1.8" marker-end="url(#pb)"/>
  <rect x="132" y="117" width="236" height="13" rx="2" fill="#eff6ff"/>
  <text x="250" y="127" text-anchor="middle" font-size="9.5" fill="#1e3a8a">POST /enrollment-codes → Mã 8 ký tự (10p)</text>
  <line x1="680" y1="156" x2="390" y2="156" stroke="#1e293b" stroke-width="1.8" marker-end="url(#pa)"/>
  <rect x="404" y="141" width="262" height="13" rx="2" fill="#eff6ff"/>
  <text x="535" y="151" text-anchor="middle" font-size="9.5" fill="#0f172a">POST /agent/enroll {code, sid} (HTTPS + SPKI Pin)</text>
  <line x1="385" y1="180" x2="675" y2="180" stroke="#0f766e" stroke-width="1.8" stroke-dasharray="4,3" marker-end="url(#pa)"/>
  <rect x="396" y="165" width="276" height="13" rx="2" fill="#eff6ff"/>
  <text x="535" y="175" text-anchor="middle" font-size="9.5" fill="#0f766e">200 OK: access (15p) + refresh (30d) → Lưu DPAPI</text>

  <!-- Phase 2 -->
  <rect x="20" y="200" width="1060" height="108" rx="6" fill="#f0fdf4" fill-opacity="0.55" stroke="#bbf7d0"/>
  <text x="32" y="216" font-size="10.5" font-weight="700" fill="#166534">Pha 2 — Phát hành chính sách ký số Ed25519 &amp; Áp dụng nguyên tử (Ngưỡng ≤ 60s)</text>
  <line x1="120" y1="236" x2="380" y2="236" stroke="#1d4ed8" stroke-width="1.8" marker-end="url(#pb)"/>
  <rect x="130" y="221" width="240" height="13" rx="2" fill="#f0fdf4"/>
  <text x="250" y="231" text-anchor="middle" font-size="9.5" fill="#1e3a8a">PUT /policy + If-Match → Ký Ed25519 (409 nếu cũ)</text>
  <line x1="680" y1="260" x2="390" y2="260" stroke="#1e293b" stroke-width="1.8" marker-end="url(#pa)"/>
  <rect x="404" y="245" width="262" height="13" rx="2" fill="#f0fdf4"/>
  <text x="535" y="255" text-anchor="middle" font-size="9.5" fill="#0f172a">POST /agent/heartbeat (60s) → server_time + vN+1</text>
  <line x1="680" y1="284" x2="390" y2="284" stroke="#1e293b" stroke-width="1.8" marker-end="url(#pa)"/>
  <rect x="396" y="269" width="278" height="13" rx="2" fill="#f0fdf4"/>
  <text x="535" y="279" text-anchor="middle" font-size="9.5" fill="#0f172a">GET /agent/policy → Verify Ed25519 → Atomic Apply</text>
  <rect x="470" y="290" width="420" height="14" rx="2" fill="#f0fdf4"/>
  <text x="680" y="300" text-anchor="middle" font-size="9.3" font-weight="600" fill="#166534">(Sai chữ ký/schema → Từ chối, giữ nguyên bản hợp lệ vN trước đó)</text>

  <!-- Phase 3 -->
  <rect x="20" y="316" width="1060" height="104" rx="6" fill="#fffbeb" fill-opacity="0.65" stroke="#fde68a"/>
  <text x="32" y="332" font-size="10.5" font-weight="700" fill="#92400e">Pha 3 — Ghi nhận sử dụng tối thiểu (NT2) &amp; Đồng bộ Outbox chống trùng khi mất mạng</text>
  <line x1="972" y1="352" x2="685" y2="352" stroke="#9d174d" stroke-width="1.8" marker-end="url(#pa)"/>
  <rect x="698" y="337" width="260" height="13" rx="2" fill="#fffbeb"/>
  <text x="828" y="347" text-anchor="middle" font-size="9.5" fill="#9d174d">Named Pipe: exe, idle_s, locked (không URL/title)</text>
  <line x1="680" y1="378" x2="390" y2="378" stroke="#1e293b" stroke-width="1.8" marker-end="url(#pa)"/>
  <rect x="398" y="363" width="274" height="13" rx="2" fill="#fffbeb"/>
  <text x="535" y="373" text-anchor="middle" font-size="9.5" fill="#0f172a">POST /agent/events/batch (≤100 event, UUID ổn định)</text>
  <line x1="385" y1="404" x2="675" y2="404" stroke="#0f766e" stroke-width="1.8" stroke-dasharray="4,3" marker-end="url(#pa)"/>
  <rect x="396" y="389" width="278" height="13" rx="2" fill="#fffbeb"/>
  <text x="535" y="399" text-anchor="middle" font-size="9.5" fill="#0f766e">Dedup UNIQUE + Commit → ACK event_ids → Xóa Outbox</text>

  <!-- Phase 4 -->
  <rect x="20" y="428" width="1060" height="106" rx="6" fill="#fef2f2" fill-opacity="0.6" stroke="#fecaca"/>
  <text x="32" y="444" font-size="10.5" font-weight="700" fill="#991b1b">Pha 4 — Lệnh khẩn qua WebSocket Notify &amp; Xác nhận thực thi thật (Ngưỡng &lt; 5s, delivered ≠ executed)</text>
  <line x1="120" y1="464" x2="380" y2="464" stroke="#b91c1c" stroke-width="1.8" marker-end="url(#pr)"/>
  <rect x="132" y="449" width="236" height="13" rx="2" fill="#fef2f2"/>
  <text x="250" y="459" text-anchor="middle" font-size="9.5" fill="#991b1b">POST /commands (LOCK_SESSION) → queued</text>
  <line x1="385" y1="486" x2="675" y2="486" stroke="#b91c1c" stroke-width="1.8" stroke-dasharray="5,3" marker-end="url(#pr)"/>
  <rect x="396" y="471" width="278" height="13" rx="2" fill="#fef2f2"/>
  <text x="535" y="481" text-anchor="middle" font-size="9.5" fill="#991b1b">WS /commands/notify (Bearer): command.created (+ poll 1s)</text>
  <line x1="680" y1="506" x2="967" y2="506" stroke="#1e293b" stroke-width="1.6" marker-end="url(#pa)"/>
  <rect x="706" y="491" width="244" height="13" rx="2" fill="#fef2f2"/>
  <text x="828" y="501" text-anchor="middle" font-size="9.5" fill="#0f172a">Khóa phiên &amp; xác nhận WTSINFOEX locked</text>
  <line x1="680" y1="526" x2="390" y2="526" stroke="#166534" stroke-width="1.8" marker-end="url(#pa)"/>
  <rect x="396" y="511" width="278" height="13" rx="2" fill="#fef2f2"/>
  <text x="535" y="521" text-anchor="middle" font-size="9.5" font-weight="600" fill="#166534">POST /commands/{id}/ack {executed} → UI hiện thành công</text>
</svg>"""


SVG_ERD = """<svg viewBox="0 0 1100 540" xmlns="http://www.w3.org/2000/svg" style="background:#ffffff;font-family:'Segoe UI',Arial,sans-serif;">
  <text x="550" y="28" text-anchor="middle" font-size="17" font-weight="700" fill="#0f172a">MÔ HÌNH THỰC THỂ QUAN HỆ (ERD) — SERVER SQLITE WAL (15 BẢNG) &amp; KHO CỤC BỘ AGENT</text>

  <!-- Server Group -->
  <rect x="18" y="44" width="764" height="478" rx="10" fill="#f8fafc" stroke="#0f766e" stroke-width="2"/>
  <text x="34" y="66" font-size="12.5" font-weight="700" fill="#0f766e">OGK-SERVER DATABASE (SQLite WAL · foreign_keys=ON · 5 Alembic Migrations)</text>

  <!-- Entity cards helper style -->
  <!-- Row 1: USERS, AUTH_SESSIONS, LOGIN_ATTEMPTS, CHILDREN -->
  <rect x="34" y="80" width="166" height="94" rx="6" fill="#ffffff" stroke="#1e3a8a" stroke-width="1.5"/>
  <rect x="34" y="80" width="166" height="22" rx="6" fill="#1e3a8a"/>
  <text x="117" y="95" text-anchor="middle" font-size="10.5" font-weight="700" fill="#fff">users</text>
  <text x="42" y="116" font-size="9.4" fill="#1e293b">PK id (UUID)</text>
  <text x="42" y="130" font-size="9.4" fill="#1e293b">UQ email, password_hash</text>
  <text x="42" y="144" font-size="9.4" fill="#1e293b">role: parent|child-view|admin</text>
  <text x="42" y="158" font-size="9.4" fill="#1e293b">FK child_id, created_at</text>

  <rect x="218" y="80" width="170" height="94" rx="6" fill="#ffffff" stroke="#475569" stroke-width="1.3"/>
  <rect x="218" y="80" width="170" height="22" rx="6" fill="#334155"/>
  <text x="303" y="95" text-anchor="middle" font-size="10.5" font-weight="700" fill="#fff">auth_sessions &amp; login_attempts</text>
  <text x="226" y="116" font-size="9.4" fill="#1e293b">FK user_id, csrf_token_hash</text>
  <text x="226" y="130" font-size="9.4" fill="#1e293b">expires_at (12h), revoked_at</text>
  <text x="226" y="144" font-size="9.4" fill="#1e293b">UQ(email, ip_address)</text>
  <text x="226" y="158" font-size="9.4" fill="#1e293b">failed_count, locked_until (15m)</text>

  <rect x="406" y="80" width="172" height="94" rx="6" fill="#ffffff" stroke="#1e3a8a" stroke-width="1.5"/>
  <rect x="406" y="80" width="172" height="22" rx="6" fill="#1e3a8a"/>
  <text x="492" y="95" text-anchor="middle" font-size="10.5" font-weight="700" fill="#fff">children</text>
  <text x="414" y="116" font-size="9.4" fill="#1e293b">PK id (UUID)</text>
  <text x="414" y="130" font-size="9.4" fill="#1e293b">FK owner_id → users.id</text>
  <text x="414" y="144" font-size="9.4" fill="#1e293b">display_name, age_band</text>
  <text x="414" y="158" font-size="9.4" fill="#1e293b">timezone (Asia/Ho_Chi_Minh)</text>

  <rect x="596" y="80" width="172" height="94" rx="6" fill="#ffffff" stroke="#475569" stroke-width="1.3"/>
  <rect x="596" y="80" width="172" height="22" rx="6" fill="#334155"/>
  <text x="682" y="95" text-anchor="middle" font-size="10.5" font-weight="700" fill="#fff">enrollment_codes &amp; attempts</text>
  <text x="604" y="116" font-size="9.4" fill="#1e293b">FK owner_id, child_id</text>
  <text x="604" y="130" font-size="9.4" fill="#1e293b">code_hash (HMAC-SHA256)</text>
  <text x="604" y="144" font-size="9.4" fill="#1e293b">expires_at (10m), consumed_at</text>
  <text x="604" y="158" font-size="9.4" fill="#1e293b">PK ip_address, locked_until</text>

  <!-- Row 2: DEVICES (center hub) + Credentials + Policies + AppCatalog -->
  <rect x="34" y="200" width="176" height="104" rx="6" fill="#eff6ff" stroke="#1d4ed8" stroke-width="2"/>
  <rect x="34" y="200" width="176" height="22" rx="6" fill="#1d4ed8"/>
  <text x="122" y="215" text-anchor="middle" font-size="10.5" font-weight="700" fill="#fff">devices (Trung tâm)</text>
  <text x="42" y="236" font-size="9.4" fill="#1e293b">PK id (UUID)</text>
  <text x="42" y="250" font-size="9.4" fill="#1e293b">FK child_id → children.id</text>
  <text x="42" y="264" font-size="9.4" fill="#1e293b">UQ windows_sid, name</text>
  <text x="42" y="278" font-size="9.4" fill="#1e293b">applied_policy_version</text>
  <text x="42" y="292" font-size="9.4" fill="#1e293b">last_seen_at, revoked_at</text>

  <rect x="228" y="200" width="172" height="104" rx="6" fill="#ffffff" stroke="#0f766e" stroke-width="1.4"/>
  <rect x="228" y="200" width="172" height="22" rx="6" fill="#0f766e"/>
  <text x="314" y="215" text-anchor="middle" font-size="10.2" font-weight="700" fill="#fff">device_auth_creds &amp; refresh</text>
  <text x="236" y="236" font-size="9.4" fill="#1e293b">UQ FK device_id → devices</text>
  <text x="236" y="250" font-size="9.4" fill="#1e293b">access_expires_at (15m)</text>
  <text x="236" y="264" font-size="9.4" fill="#1e293b">refresh_expires_at (30d)</text>
  <text x="236" y="278" font-size="9.4" fill="#1e293b">UQ token_hash, consumed_at</text>
  <text x="236" y="292" font-size="9.4" fill="#0f766e">Replay cũ → Revoke toàn family</text>

  <rect x="418" y="200" width="168" height="104" rx="6" fill="#ffffff" stroke="#0f766e" stroke-width="1.4"/>
  <rect x="418" y="200" width="168" height="22" rx="6" fill="#0f766e"/>
  <text x="502" y="215" text-anchor="middle" font-size="10.5" font-weight="700" fill="#fff">policies (Bất biến)</text>
  <text x="426" y="236" font-size="9.4" fill="#1e293b">PK id, FK device_id</text>
  <text x="426" y="250" font-size="9.4" fill="#1e293b">UQ(device_id, version)</text>
  <text x="426" y="264" font-size="9.4" fill="#1e293b">document_json (Ed25519)</text>
  <text x="426" y="278" font-size="9.4" fill="#1e293b">FK created_by, created_at</text>
  <text x="426" y="292" font-size="9.4" fill="#0f766e">If-Match → 409 nếu stale</text>

  <rect x="604" y="200" width="164" height="104" rx="6" fill="#ffffff" stroke="#475569" stroke-width="1.3"/>
  <rect x="604" y="200" width="164" height="22" rx="6" fill="#334155"/>
  <text x="686" y="215" text-anchor="middle" font-size="10.5" font-weight="700" fill="#fff">app_catalog &amp; transparency</text>
  <text x="612" y="236" font-size="9.4" fill="#1e293b">PK id, FK owner_id</text>
  <text x="612" y="250" font-size="9.4" fill="#1e293b">display_name, exe_name</text>
  <text x="612" y="264" font-size="9.4" fill="#1e293b">category (games/edu/...)</text>
  <text x="612" y="278" font-size="9.4" fill="#1e293b">transparency_records:</text>
  <text x="612" y="292" font-size="9.4" fill="#1e293b">child_id, acknowledged_at</text>

  <!-- Row 3: Telemetry & Workflow Tables -->
  <rect x="34" y="332" width="176" height="108" rx="6" fill="#ffffff" stroke="#b45309" stroke-width="1.5"/>
  <rect x="34" y="332" width="176" height="22" rx="6" fill="#b45309"/>
  <text x="122" y="347" text-anchor="middle" font-size="10.5" font-weight="700" fill="#fff">usage_intervals</text>
  <text x="42" y="368" font-size="9.4" fill="#1e293b">UQ(device_id, event_id)</text>
  <text x="42" y="382" font-size="9.4" fill="#1e293b">start_utc &lt; end_utc</text>
  <text x="42" y="396" font-size="9.4" fill="#1e293b">active_seconds ≥ 0</text>
  <text x="42" y="410" font-size="9.4" fill="#1e293b">FK app_id, boot_id, seq</text>
  <text x="42" y="424" font-size="9.4" fill="#b45309">Retention tự động 90 ngày</text>

  <rect x="224" y="332" width="172" height="108" rx="6" fill="#ffffff" stroke="#b45309" stroke-width="1.5"/>
  <rect x="224" y="332" width="172" height="22" rx="6" fill="#b45309"/>
  <text x="310" y="347" text-anchor="middle" font-size="10.5" font-weight="700" fill="#fff">device_events</text>
  <text x="232" y="368" font-size="9.4" fill="#1e293b">UQ(device_id, event_id)</text>
  <text x="232" y="382" font-size="9.4" fill="#1e293b">event_type (app/domain/</text>
  <text x="232" y="396" font-size="9.4" fill="#1e293b">telemetry.gap)</text>
  <text x="232" y="410" font-size="9.4" fill="#1e293b">observed_at, reason_code</text>
  <text x="232" y="424" font-size="9.4" fill="#b45309">Không URL/title (NT2)</text>

  <rect x="410" y="332" width="174" height="108" rx="6" fill="#ffffff" stroke="#7c3aed" stroke-width="1.5"/>
  <rect x="410" y="332" width="174" height="22" rx="6" fill="#7c3aed"/>
  <text x="497" y="347" text-anchor="middle" font-size="10.5" font-weight="700" fill="#fff">requests &amp; grants</text>
  <text x="418" y="368" font-size="9.4" fill="#1e293b">FK device_id, request_type</text>
  <text x="418" y="382" font-size="9.4" fill="#1e293b">pending→approved|rejected</text>
  <text x="418" y="396" font-size="9.4" fill="#1e293b">UQ request_id → 1 grant</text>
  <text x="418" y="410" font-size="9.4" fill="#1e293b">scope_json, valid_until</text>
  <text x="418" y="424" font-size="9.4" fill="#6d28d9">Transition atomic 1 lần</text>

  <rect x="598" y="332" width="170" height="108" rx="6" fill="#ffffff" stroke="#be123c" stroke-width="1.5"/>
  <rect x="598" y="332" width="170" height="22" rx="6" fill="#be123c"/>
  <text x="683" y="347" text-anchor="middle" font-size="10.5" font-weight="700" fill="#fff">commands &amp; audit_logs</text>
  <text x="606" y="368" font-size="9.4" fill="#1e293b">UQ(device_id, dedup_key)</text>
  <text x="606" y="382" font-size="9.4" fill="#1e293b">queued→delivered→executed</text>
  <text x="606" y="396" font-size="9.4" fill="#1e293b">audit: actor, device, action</text>
  <text x="606" y="410" font-size="9.4" fill="#1e293b">before/after (redacted)</text>
  <text x="606" y="424" font-size="9.4" fill="#be123c">Child-view đọc được (NT5)</text>

  <!-- Ownership note bar -->
  <rect x="34" y="456" width="734" height="50" rx="6" fill="#eef2ff" stroke="#6366f1"/>
  <text x="401" y="476" text-anchor="middle" font-size="10.5" font-weight="700" fill="#312e81">Bất biến toàn vẹn &amp; Chống IDOR: Mọi truy vấn Parent bắt buộc lọc child.owner_id = current_user.id</text>
  <text x="401" y="494" text-anchor="middle" font-size="10" fill="#475569">Mọi API Agent suy ra device_id từ Bearer Token đã xác thực; tuyệt đối không nhận device_id do payload gửi lên.</text>

  <!-- Agent Local DB Group -->
  <rect x="800" y="44" width="282" height="478" rx="10" fill="#fff7ed" stroke="#c2410c" stroke-width="2"/>
  <text x="941" y="66" text-anchor="middle" font-size="12" font-weight="700" fill="#9a3412">KHO CỤC BỘ AGENT (ProgramData)</text>
  <text x="941" y="82" text-anchor="middle" font-size="9.5" fill="#7c2d12">ACL: SYSTEM &amp; Administrators only</text>

  <rect x="816" y="96" width="250" height="62" rx="6" fill="#ffffff" stroke="#fb923c"/>
  <text x="941" y="114" text-anchor="middle" font-size="10.5" font-weight="700" fill="#9a3412">policy_cache (SignedPolicyCache)</text>
  <text x="941" y="130" text-anchor="middle" font-size="9.3" fill="#334155">Bản snapshot Ed25519 hợp lệ gần nhất</text>
  <text x="941" y="144" text-anchor="middle" font-size="9.3" fill="#475569">Đọc khi offline · Từ chối bản sai chữ ký</text>

  <rect x="816" y="168" width="250" height="62" rx="6" fill="#ffffff" stroke="#fb923c"/>
  <text x="941" y="186" text-anchor="middle" font-size="10.5" font-weight="700" fill="#9a3412">usage.sqlite (UsageCounter)</text>
  <text x="941" y="202" text-anchor="middle" font-size="9.3" fill="#334155">Tổng giây nguyên theo local_date</text>
  <text x="941" y="216" text-anchor="middle" font-size="9.3" fill="#475569">Wall-clock high-water · boot_id</text>

  <rect x="816" y="240" width="250" height="62" rx="6" fill="#ffffff" stroke="#fb923c"/>
  <text x="941" y="258" text-anchor="middle" font-size="10.5" font-weight="700" fill="#9a3412">events.sqlite (EventOutbox)</text>
  <text x="941" y="274" text-anchor="middle" font-size="9.3" fill="#334155">events(event_id PK, body JSON)</text>
  <text x="941" y="288" text-anchor="middle" font-size="9.3" fill="#475569">Gửi lô ≤100 · Chỉ xóa sau ACK commit</text>

  <rect x="816" y="312" width="250" height="62" rx="6" fill="#ffffff" stroke="#fb923c"/>
  <text x="941" y="330" text-anchor="middle" font-size="10.5" font-weight="700" fill="#9a3412">effects.sqlite (CommandInbox/Grants)</text>
  <text x="941" y="346" text-anchor="middle" font-size="9.3" fill="#334155">command_id idempotent · expiry check</text>
  <text x="941" y="360" text-anchor="middle" font-size="9.3" fill="#475569">Grant bền vững qua restart · deleted flag</text>

  <rect x="816" y="384" width="250" height="58" rx="6" fill="#ffffff" stroke="#fb923c"/>
  <text x="941" y="402" text-anchor="middle" font-size="10.5" font-weight="700" fill="#9a3412">requests.sqlite &amp; credentials.dpapi</text>
  <text x="941" y="418" text-anchor="middle" font-size="9.3" fill="#334155">Hàng đợi yêu cầu trẻ · Token mã hóa DPAPI</text>
  <text x="941" y="432" text-anchor="middle" font-size="9.3" fill="#475569">Xóa sạch khi nhận lệnh DELETE_ALL_DATA</text>

  <rect x="816" y="452" width="250" height="54" rx="6" fill="#ffffff" stroke="#0891b2"/>
  <text x="941" y="470" text-anchor="middle" font-size="10.5" font-weight="700" fill="#155e75">dns-backups/{GUID}.json</text>
  <text x="941" y="486" text-anchor="middle" font-size="9.3" fill="#334155">Lưu DNS DHCP/Static IPv4 &amp; IPv6 gốc</text>
  <text x="941" y="499" text-anchor="middle" font-size="9.3" fill="#0e7490">Khôi phục tự động khi dừng/gỡ/crash</text>
</svg>"""


# Reuse the crisp DNS flowchart SVG from export_m1_m6_pdf.py
from export_m1_m6_pdf import M1_FLOWCHART_SVG, find_headless_browser  # type: ignore  # noqa: E402


def _extract_svg_from_div(html_div: str) -> str:
    start = html_div.index("<svg")
    end = html_div.rindex("</svg>") + len("</svg>")
    return html_div[start:end]


def render_svg_to_png(browser: Path, svg_markup: str, out_png: Path, width: int = 1280, height: int = 700) -> None:
    html_content = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"/>
<style>
  html, body {{ margin: 0; padding: 0; background: #ffffff; overflow: hidden; }}
  svg {{ display: block; width: {width}px; height: auto; }}
</style></head>
<body>{svg_markup}</body></html>"""
    with tempfile.TemporaryDirectory() as tmp:
        html_path = Path(tmp) / "diagram.html"
        html_path.write_text(html_content, encoding="utf-8")
        user_data = Path(tmp) / "profile"
        cmd = [
            str(browser),
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--hide-scrollbars",
            f"--user-data-dir={user_data}",
            f"--window-size={width},{height}",
            f"--screenshot={out_png.resolve()}",
            html_path.resolve().as_uri(),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if res.returncode != 0 or not out_png.is_file():
            raise RuntimeError(f"Failed rendering SVG to PNG: {res.stderr}")


def png_dimensions(png_path: Path) -> tuple[int, int]:
    data = png_path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Not a PNG file: {png_path}")
    w, h = struct.unpack(">II", data[16:24])
    return int(w), int(h)


# ---------------------------------------------------------------------------
# Minimal, standards-compliant OOXML (.docx) Builder (stdlib only)
# ---------------------------------------------------------------------------

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
WP_NS = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
PIC_NS = "http://schemas.openxmlformats.org/drawingml/2006/picture"


@dataclass
class _ImageEntry:
    rid: str
    filename: str
    data: bytes


class DocxBuilder:
    def __init__(self, title: str, author: str) -> None:
        self.title = title
        self.author = author
        self.blocks: list[str] = []
        self.images: list[_ImageEntry] = []
        self._docpr_id = 1

    @staticmethod
    def _runs_xml(text: str, *, bold: bool = False, italic: bool = False, size_pt: float | None = None,
                  color: str | None = None, font: str = "Times New Roman", is_code_block: bool = False) -> str:
        import re as _re

        def split_code(s: str, b: bool, it: bool) -> list[tuple[str, bool, bool, bool]]:
            res: list[tuple[str, bool, bool, bool]] = []
            cpos = 0
            for cm in _re.finditer(r"`([^`]+)`", s):
                if cm.start() > cpos:
                    res.append((s[cpos:cm.start()], b, it, False))
                res.append((cm.group(1), b, False, True))
                cpos = cm.end()
            if cpos < len(s):
                res.append((s[cpos:], b, it, False))
            return res

        segments: list[tuple[str, bool, bool, bool]] = []
        if is_code_block:
            segments.append((text, bold, italic, False))
        else:
            pattern = _re.compile(r"(\*\*[^*]+\*\*|`[^`]+`|\*[^*\s][^*]*?\*)")
            pos = 0
            for m in pattern.finditer(text):
                if m.start() > pos:
                    segments.extend(split_code(text[pos:m.start()], bold, italic))
                tok = m.group(0)
                if tok.startswith("**") and tok.endswith("**"):
                    segments.extend(split_code(tok[2:-2], True, italic))
                elif tok.startswith("`") and tok.endswith("`"):
                    segments.append((tok[1:-1], bold, False, True))
                elif tok.startswith("*") and tok.endswith("*"):
                    segments.extend(split_code(tok[1:-1], bold, True))
                pos = m.end()
            if pos < len(text):
                segments.extend(split_code(text[pos:], bold, italic))

        out: list[str] = []
        for chunk, seg_bold, seg_italic, seg_code in segments:
            if not chunk:
                continue
            use_font = "Consolas" if seg_code else font
            rpr = [f'<w:rFonts w:ascii="{use_font}" w:hAnsi="{use_font}" w:cs="{use_font}"/>']
            if seg_bold:
                rpr.append("<w:b/>")
            if seg_italic:
                rpr.append("<w:i/>")
            eff_size = size_pt
            if seg_code and size_pt is not None:
                eff_size = max(8.5, size_pt - 1.2)
            if eff_size is not None:
                half_pt = int(round(eff_size * 2))
                rpr.append(f'<w:sz w:val="{half_pt}"/><w:szCs w:val="{half_pt}"/>')
            if seg_code and color != "FFFFFF":
                rpr.append('<w:color w:val="0F172A"/>')
                rpr.append('<w:shd w:val="clear" w:color="auto" w:fill="F1F5F9"/>')
            elif color:
                rpr.append(f'<w:color w:val="{color}"/>')
            escaped = xml_escape(chunk)
            out.append(f'<w:r><w:rPr>{"".join(rpr)}</w:rPr><w:t xml:space="preserve">{escaped}</w:t></w:r>')
        return "".join(out)

    def add_page_break(self) -> None:
        self.blocks.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')

    def add_paragraph(
        self,
        text: str,
        *,
        bold: bool = False,
        italic: bool = False,
        align: str = "both",
        size_pt: float = 12.0,
        color: str = "1E293B",
        space_before: int = 40,
        space_after: int = 100,
        line_spacing: int = 276,
        first_line_indent: int = 0,
        keep_next: bool = False,
        font: str = "Times New Roman",
    ) -> None:
        ppr = [
            f'<w:jc w:val="{align}"/>',
            f'<w:spacing w:before="{space_before}" w:after="{space_after}" w:line="{line_spacing}" w:lineRule="auto"/>',
        ]
        if first_line_indent:
            ppr.append(f'<w:ind w:firstLine="{first_line_indent}"/>')
        if keep_next:
            ppr.append("<w:keepNext/>")
        runs = self._runs_xml(text, bold=bold, italic=italic, size_pt=size_pt, color=color, font=font)
        self.blocks.append(f'<w:p><w:pPr>{"".join(ppr)}</w:pPr>{runs}</w:p>')

    def add_heading(self, level: int, text: str, *, page_break_before: bool = False) -> None:
        style_map = {1: "Heading1", 2: "Heading2", 3: "Heading3"}
        size_map = {1: 15.0, 2: 13.0, 3: 12.0}
        color_map = {1: "1E3A8A", 2: "1D4ED8", 3: "0F172A"}
        before_map = {1: 220, 2: 180, 3: 120}
        after_map = {1: 120, 2: 80, 3: 60}

        ppr = [
            f'<w:pStyle w:val="{style_map[level]}"/>',
            f'<w:spacing w:before="{before_map[level]}" w:after="{after_map[level]}" w:line="260" w:lineRule="auto"/>',
            "<w:keepNext/>",
        ]
        if page_break_before:
            ppr.append("<w:pageBreakBefore/>")
        if level == 1:
            ppr.append(
                '<w:pBdr><w:bottom w:val="single" w:sz="12" w:space="4" w:color="1D4ED8"/></w:pBdr>'
            )
        runs = self._runs_xml(text, bold=True, size_pt=size_map[level], color=color_map[level])
        self.blocks.append(f'<w:p><w:pPr>{"".join(ppr)}</w:pPr>{runs}</w:p>')

    def add_bullet(self, text: str, *, level: int = 0) -> None:
        left = 420 + level * 280
        bullet_char = "•  " if level == 0 else "▪  "
        ppr = (
            '<w:jc w:val="both"/>'
            '<w:spacing w:before="20" w:after="70" w:line="270" w:lineRule="auto"/>'
            f'<w:ind w:left="{left}" w:hanging="220"/>'
        )
        prefix = self._runs_xml(bullet_char, bold=True, size_pt=11.5, color="1D4ED8")
        body = self._runs_xml(text, size_pt=11.5, color="1E293B")
        self.blocks.append(f"<w:p><w:pPr>{ppr}</w:pPr>{prefix}{body}</w:p>")

    def add_callout(self, title: str, body_lines: list[str], *, fill: str = "EFF6FF", border: str = "1D4ED8") -> None:
        paras = [
            f'<w:p><w:pPr><w:spacing w:before="40" w:after="60" w:line="260" w:lineRule="auto"/></w:pPr>'
            f'{self._runs_xml(title, bold=True, size_pt=11.5, color=border)}</w:p>'
        ]
        for line in body_lines:
            paras.append(
                f'<w:p><w:pPr><w:jc w:val="both"/><w:spacing w:before="20" w:after="50" w:line="260" w:lineRule="auto"/></w:pPr>'
                f'{self._runs_xml(line, size_pt=11.0, color="1E293B")}</w:p>'
            )
        tbl = (
            '<w:tbl>'
            '<w:tblPr>'
            '<w:tblW w:w="9360" w:type="dxa"/>'
            '<w:tblBorders>'
            f'<w:left w:val="single" w:sz="24" w:space="0" w:color="{border}"/>'
            '<w:top w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            '<w:right w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            '</w:tblBorders>'
            '<w:tblCellMar><w:top w:w="100" w:type="dxa"/><w:bottom w:w="100" w:type="dxa"/>'
            '<w:left w:w="160" w:type="dxa"/><w:right w:w="140" w:type="dxa"/></w:tblCellMar>'
            '</w:tblPr>'
            '<w:tblGrid><w:gridCol w:w="9360"/></w:tblGrid>'
            '<w:tr><w:trPr><w:cantSplit/></w:trPr><w:tc>'
            f'<w:tcPr><w:tcW w:w="9360" w:type="dxa"/><w:shd w:val="clear" w:color="auto" w:fill="{fill}"/></w:tcPr>'
            f'{"".join(paras)}'
            '</w:tc></w:tr></w:tbl>'
            '<w:p><w:pPr><w:spacing w:before="0" w:after="80"/></w:pPr></w:p>'
        )
        self.blocks.append(tbl)

    def add_code_block(self, code: str) -> None:
        lines = code.strip("\n").splitlines()
        paras = []
        for ln in lines:
            paras.append(
                '<w:p><w:pPr><w:spacing w:before="0" w:after="20" w:line="240" w:lineRule="auto"/></w:pPr>'
                + self._runs_xml(ln if ln else " ", size_pt=9.5, color="0F172A", font="Consolas", is_code_block=True)
                + "</w:p>"
            )
        tbl = (
            '<w:tbl>'
            '<w:tblPr><w:tblW w:w="9360" w:type="dxa"/>'
            '<w:tblBorders>'
            '<w:top w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            '<w:left w:val="single" w:sz="12" w:space="0" w:color="64748B"/>'
            '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            '<w:right w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            '</w:tblBorders>'
            '<w:tblCellMar><w:top w:w="80" w:type="dxa"/><w:bottom w:w="80" w:type="dxa"/>'
            '<w:left w:w="140" w:type="dxa"/><w:right w:w="120" w:type="dxa"/></w:tblCellMar>'
            '</w:tblPr>'
            '<w:tblGrid><w:gridCol w:w="9360"/></w:tblGrid>'
            '<w:tr><w:trPr><w:cantSplit/></w:trPr><w:tc>'
            '<w:tcPr><w:tcW w:w="9360" w:type="dxa"/><w:shd w:val="clear" w:color="auto" w:fill="F8FAFC"/></w:tcPr>'
            f'{"".join(paras)}'
            '</w:tc></w:tr></w:tbl>'
            '<w:p><w:pPr><w:spacing w:before="0" w:after="80"/></w:pPr></w:p>'
        )
        self.blocks.append(tbl)

    def add_table(self, headers: list[str], rows: list[list[str]], col_weights: list[float] | None = None,
                  font_pt: float = 10.0) -> None:
        total_w = 9360  # 6.5 inches usable A4 width
        n_cols = len(headers)
        if col_weights is None:
            col_weights = [1.0] * n_cols
        w_sum = sum(col_weights)
        widths = [int(round(total_w * w / w_sum)) for w in col_weights]
        widths[-1] += total_w - sum(widths)

        grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths)
        parts = [
            "<w:tbl><w:tblPr>"
            f'<w:tblW w:w="{total_w}" w:type="dxa"/>'
            '<w:tblLayout w:type="fixed"/>'
            '<w:tblBorders>'
            '<w:top w:val="single" w:sz="6" w:space="0" w:color="94A3B8"/>'
            '<w:left w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            '<w:bottom w:val="single" w:sz="6" w:space="0" w:color="94A3B8"/>'
            '<w:right w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            '</w:tblBorders>'
            '<w:tblCellMar><w:top w:w="70" w:type="dxa"/><w:bottom w:w="70" w:type="dxa"/>'
            '<w:left w:w="95" w:type="dxa"/><w:right w:w="95" w:type="dxa"/></w:tblCellMar>'
            f"</w:tblPr><w:tblGrid>{grid}</w:tblGrid>"
        ]

        # Header row
        parts.append("<w:tr><w:trPr><w:tblHeader/><w:cantSplit/></w:trPr>")
        for idx, h in enumerate(headers):
            parts.append(
                f'<w:tc><w:tcPr><w:tcW w:w="{widths[idx]}" w:type="dxa"/>'
                '<w:shd w:val="clear" w:color="auto" w:fill="1E3A8A"/>'
                '<w:vAlign w:val="center"/></w:tcPr>'
                '<w:p><w:pPr><w:spacing w:before="20" w:after="20" w:line="240" w:lineRule="auto"/></w:pPr>'
                + self._runs_xml(h, bold=True, size_pt=font_pt, color="FFFFFF")
                + "</w:p></w:tc>"
            )
        parts.append("</w:tr>")

        # Body rows
        for r_idx, row in enumerate(rows):
            bg = "F8FAFC" if r_idx % 2 == 1 else "FFFFFF"
            parts.append("<w:tr><w:trPr><w:cantSplit/></w:trPr>")
            for idx in range(n_cols):
                val = row[idx] if idx < len(row) else ""
                cell_lines = val.split("\n")
                p_xml = "".join(
                    '<w:p><w:pPr><w:spacing w:before="15" w:after="25" w:line="240" w:lineRule="auto"/></w:pPr>'
                    + self._runs_xml(cl, size_pt=font_pt, color="1E293B")
                    + "</w:p>"
                    for cl in cell_lines
                )
                parts.append(
                    f'<w:tc><w:tcPr><w:tcW w:w="{widths[idx]}" w:type="dxa"/>'
                    f'<w:shd w:val="clear" w:color="auto" w:fill="{bg}"/>'
                    '<w:vAlign w:val="top"/></w:tcPr>'
                    f"{p_xml}</w:tc>"
                )
            parts.append("</w:tr>")

        parts.append("</w:tbl>")
        parts.append('<w:p><w:pPr><w:spacing w:before="0" w:after="90"/></w:pPr></w:p>')
        self.blocks.append("".join(parts))

    def add_image(self, png_path: Path, caption: str, *, max_width_in: float = 6.3, max_height_in: float = 4.4) -> None:
        w_px, h_px = png_dimensions(png_path)
        aspect = h_px / w_px
        width_in = max_width_in
        height_in = width_in * aspect
        if height_in > max_height_in:
            height_in = max_height_in
            width_in = height_in / aspect
        cx = int(round(width_in * 914400))
        cy = int(round(height_in * 914400))

        img_idx = len(self.images) + 1
        rid = f"rIdImg{img_idx}"
        fname = f"image{img_idx}.png"
        self.images.append(_ImageEntry(rid=rid, filename=fname, data=png_path.read_bytes()))
        docpr = self._docpr_id
        self._docpr_id += 1

        drawing = (
            '<w:p><w:pPr><w:jc w:val="center"/><w:spacing w:before="80" w:after="40"/><w:keepNext/></w:pPr>'
            "<w:r><w:drawing>"
            '<wp:inline distT="0" distB="0" distL="0" distR="0">'
            f'<wp:extent cx="{cx}" cy="{cy}"/>'
            '<wp:effectExtent l="0" t="0" r="0" b="0"/>'
            f'<wp:docPr id="{docpr}" name="Picture {docpr}"/>'
            "<wp:cNvGraphicFramePr>"
            '<a:graphicFrameLocks xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" noChangeAspect="1"/>'
            "</wp:cNvGraphicFramePr>"
            '<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
            '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            '<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            "<pic:nvPicPr>"
            f'<pic:cNvPr id="{docpr}" name="{fname}"/>'
            "<pic:cNvPicPr/>"
            "</pic:nvPicPr>"
            "<pic:blipFill>"
            f'<a:blip r:embed="{rid}"/>'
            "<a:stretch><a:fillRect/></a:stretch>"
            "</pic:blipFill>"
            "<pic:spPr>"
            f'<a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
            '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
            "</pic:spPr>"
            "</pic:pic></a:graphicData></a:graphic>"
            "</wp:inline></w:drawing></w:r></w:p>"
        )
        self.blocks.append(drawing)
        self.add_paragraph(caption, italic=True, align="center", size_pt=10.5, color="475569", space_before=20, space_after=120)

    def save(self, out_path: Path) -> None:
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        content_types = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Default Extension="png" ContentType="image/png"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
  <Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
  <Override PartName="/word/header1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/>
  <Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>
  <Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>
  <Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>
</Types>"""

        root_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>
  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>
</Relationships>"""

        doc_rels_items = [
            '<Relationship Id="rIdStyles" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>',
            '<Relationship Id="rIdHeader" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/header" Target="header1.xml"/>',
            '<Relationship Id="rIdFooter" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>',
        ]
        for img in self.images:
            doc_rels_items.append(
                f'<Relationship Id="{img.rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/{img.filename}"/>'
            )
        doc_rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(doc_rels_items)
            + "</Relationships>"
        )

        styles_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:docDefaults>
    <w:rPrDefault><w:rPr>
      <w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/>
      <w:sz w:val="24"/><w:szCs w:val="24"/>
      <w:lang w:val="vi-VN"/>
    </w:rPr></w:rPrDefault>
  </w:docDefaults>
  <w:style w:type="paragraph" w:default="1" w:styleId="Normal">
    <w:name w:val="Normal"/>
    <w:pPr><w:spacing w:after="100" w:line="276" w:lineRule="auto"/></w:pPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading1">
    <w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/>
    <w:pPr><w:keepNext/><w:outlineLvl w:val="0"/></w:pPr>
    <w:rPr><w:b/><w:color w:val="1E3A8A"/><w:sz w:val="30"/></w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading2">
    <w:name w:val="heading 2"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/>
    <w:pPr><w:keepNext/><w:outlineLvl w:val="1"/></w:pPr>
    <w:rPr><w:b/><w:color w:val="1D4ED8"/><w:sz w:val="26"/></w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading3">
    <w:name w:val="heading 3"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/>
    <w:pPr><w:keepNext/><w:outlineLvl w:val="2"/></w:pPr>
    <w:rPr><w:b/><w:color w:val="0F172A"/><w:sz w:val="24"/></w:rPr>
  </w:style>
</w:styles>"""

        header_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:hdr xmlns:w="{W_NS}">
  <w:p>
    <w:pPr>
      <w:pBdr><w:bottom w:val="single" w:sz="4" w:space="4" w:color="CBD5E1"/></w:pBdr>
      <w:jc w:val="right"/>
    </w:pPr>
    <w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/><w:i/><w:sz w:val="19"/><w:color w:val="64748B"/></w:rPr>
      <w:t xml:space="preserve">Đồ án môn học — OpenGuard Kids (OGK) · Khoa CNTT, HCMUS</w:t>
    </w:r>
  </w:p>
</w:hdr>"""

        footer_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:ftr xmlns:w="{W_NS}">
  <w:p>
    <w:pPr>
      <w:pBdr><w:top w:val="single" w:sz="4" w:space="4" w:color="CBD5E1"/></w:pBdr>
      <w:jc w:val="center"/>
    </w:pPr>
    <w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/><w:sz w:val="20"/><w:color w:val="475569"/></w:rPr><w:t xml:space="preserve">Trang </w:t></w:r>
    <w:r><w:fldChar w:fldCharType="begin"/></w:r>
    <w:r><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r>
    <w:r><w:fldChar w:fldCharType="separate"/></w:r>
    <w:r><w:t>1</w:t></w:r>
    <w:r><w:fldChar w:fldCharType="end"/></w:r>
    <w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/><w:sz w:val="20"/><w:color w:val="475569"/></w:rPr><w:t xml:space="preserve"> / </w:t></w:r>
    <w:r><w:fldChar w:fldCharType="begin"/></w:r>
    <w:r><w:instrText xml:space="preserve"> NUMPAGES </w:instrText></w:r>
    <w:r><w:fldChar w:fldCharType="separate"/></w:r>
    <w:r><w:t>25</w:t></w:r>
    <w:r><w:fldChar w:fldCharType="end"/></w:r>
  </w:p>
</w:ftr>"""

        core_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
  xmlns:dc="http://purl.org/dc/elements/1.1/"
  xmlns:dcterms="http://purl.org/dc/terms/"
  xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <dc:title>{xml_escape(self.title)}</dc:title>
  <dc:creator>{xml_escape(self.author)}</dc:creator>
  <dcterms:created xsi:type="dcterms:W3CDTF">{now_iso}</dcterms:created>
  <dcterms:modified xsi:type="dcterms:W3CDTF">{now_iso}</dcterms:modified>
</cp:coreProperties>"""

        app_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">
  <Application>OpenGuard Kids Report Builder</Application>
</Properties>"""

        # A4 page size: 11906 x 16838 twips; margins 1 inch top/bottom, 0.88 inch left/right (usable width = 9360 twips)
        sect_pr = (
            "<w:sectPr>"
            '<w:headerReference w:type="default" r:id="rIdHeader"/>'
            '<w:footerReference w:type="default" r:id="rIdFooter"/>'
            '<w:pgSz w:w="11906" w:h="16838"/>'
            '<w:pgMar w:top="1300" w:right="1273" w:bottom="1300" w:left="1273" w:header="700" w:footer="700" w:gutter="0"/>'
            "<w:titlePg/>"
            "</w:sectPr>"
        )

        document_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<w:document xmlns:w="{W_NS}" xmlns:r="{R_NS}" xmlns:wp="{WP_NS}" xmlns:a="{A_NS}" xmlns:pic="{PIC_NS}">'
            f'<w:body>{"".join(self.blocks)}{sect_pr}</w:body></w:document>'
        )

        out_path.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("[Content_Types].xml", content_types)
            zf.writestr("_rels/.rels", root_rels)
            zf.writestr("word/_rels/document.xml.rels", doc_rels)
            zf.writestr("word/styles.xml", styles_xml)
            zf.writestr("word/header1.xml", header_xml)
            zf.writestr("word/footer1.xml", footer_xml)
            zf.writestr("word/document.xml", document_xml)
            zf.writestr("docProps/core.xml", core_xml)
            zf.writestr("docProps/app.xml", app_xml)
            for img in self.images:
                zf.writestr(f"word/media/{img.filename}", img.data)


# ---------------------------------------------------------------------------
# Full 20-30 Page Academic Report Content
# ---------------------------------------------------------------------------

def build_report(diagrams_dir: Path) -> DocxBuilder:
    doc = DocxBuilder(
        title="Báo cáo đồ án môn học — OpenGuard Kids (OGK)",
        author="Nhóm sinh viên TV1, TV2, TV3 — Khoa CNTT, HCMUS",
    )

    # =========================================================================
    # TRANG BÌA (PAGE 1)
    # =========================================================================
    doc.add_paragraph("ĐẠI HỌC QUỐC GIA THÀNH PHỐ HỒ CHÍ MINH", bold=True, align="center", size_pt=13, color="1E3A8A", space_before=60, space_after=30)
    doc.add_paragraph("TRƯỜNG ĐẠI HỌC KHOA HỌC TỰ NHIÊN", bold=True, align="center", size_pt=13.5, color="1E3A8A", space_before=0, space_after=30)
    doc.add_paragraph("KHOA CÔNG NGHỆ THÔNG TIN", bold=True, align="center", size_pt=13, color="0F172A", space_before=0, space_after=240)

    doc.add_paragraph("BÁO CÁO ĐỒ ÁN MÔN HỌC", bold=True, align="center", size_pt=16, color="1D4ED8", space_before=160, space_after=80)
    doc.add_paragraph(
        "XÂY DỰNG ỨNG DỤNG HỖ TRỢ QUẢN LÝ VIỆC SỬ DỤNG MÁY TÍNH CỦA TRẺ EM — OPENGUARD KIDS (OGK)",
        bold=True, align="center", size_pt=18, color="0F172A", space_before=40, space_after=100, line_spacing=300,
    )
    doc.add_paragraph(
        "“Công cụ đồng hành minh bạch, không phải phần mềm theo dõi lén”",
        italic=True, align="center", size_pt=13, color="475569", space_before=20, space_after=320,
    )

    doc.add_table(
        ["Hạng mục", "Thông tin chi tiết"],
        [
            ["Tên sản phẩm", "OpenGuard Kids (OGK — Người Bạn Đồng Hành)"],
            ["Nguồn yêu cầu chính thức", "docs/DoAn_UD_QL_SD_PC_TreEm.pdf (Khoa CNTT, HCMUS — 12 trang, 05/11/2026)"],
            ["Nền tảng mục tiêu", "Windows 10/11 (x64) · Web Dashboard hỗ trợ cả trình duyệt di động"],
            ["Công nghệ sử dụng", "Python 3.13 · FastAPI · SQLAlchemy · Alembic · SQLite WAL · pywin32 · psutil · dnslib · PySide6 · React 19 · TypeScript · Vite 6 · Playwright"],
            ["Nhóm thực hiện (03 SV)", "TV1: Huy Anh [Điền MSSV] — Backend, API, Bảo mật, DNS Resolver, Deploy\nTV2: Khiêm [Điền MSSV] — Agent Core, Windows Service, Sync, DNS Adapter\nTV3: Khoa [Điền MSSV] — Web Dashboard, Tray PySide6, E2E, Tài liệu"],
            ["Giảng viên hướng dẫn", "[Điền tên Giảng viên hướng dẫn]"],
            ["Phụ lục đi kèm", "docs/BaoCaoKyThuatMang.pdf (M1–M6) · docs/PRIVACY.md · docs/THREATMODEL.md · docs/AI_USAGE.md"],
            ["Ngày cập nhật báo cáo", "27/12/2026 (đồng bộ kiểm chứng thực tế trên Windows 11 VM & máy thật)"],
        ],
        col_weights=[2.6, 5.4],
        font_pt=10.5,
    )

    doc.add_paragraph("THÀNH PHỐ HỒ CHÍ MINH — THÁNG 12/2026", bold=True, align="center", size_pt=12, color="1E3A8A", space_before=420, space_after=0)
    doc.add_page_break()

    # =========================================================================
    # TÓM TẮT & MỤC LỤC (PAGE 2)
    # =========================================================================
    doc.add_heading(1, "TÓM TẮT ĐỒ ÁN (ABSTRACT)")
    doc.add_paragraph(
        "Sự phổ biến của máy tính cá nhân và Internet trong học tập đặt ra nhu cầu cấp thiết cho phụ huynh trong việc định hướng thói quen sử dụng thiết bị lành mạnh cho học sinh tiểu học (6–11 tuổi). Tuy nhiên, nhiều công cụ kiểm soát hiện có trên thị trường lại vận hành theo mô hình giám sát bí mật (chụp màn hình, ghi phím bấm, đọc tin nhắn hoặc giải mã lưu lượng HTTPS), vô tình xâm phạm quyền riêng tư của trẻ em và đi ngược tinh thần giáo dục tự giác.",
        first_line_indent=360,
    )
    doc.add_paragraph(
        "**OpenGuard Kids (OGK)** được thiết kế và hiện thực theo triết lý ngược lại: **công cụ đồng hành minh bạch hai chiều, tuyệt đối không phải phần mềm theo dõi lén (anti-stalkerware)**. Hệ thống gồm ba phân hệ phân tách rõ ranh giới quyền: (1) **OGK-Server** (FastAPI + SQLite WAL + Alembic, ký số chính sách bằng Ed25519, phân quyền `parent` / `child-view` / `admin`), (2) **OGK-Dashboard** (React 19 + TypeScript + Vite responsive cho cả điện thoại và máy tính), và (3) **OGK-Agent** chạy trên Windows 10/11 gồm dịch vụ nền `LocalSystem` (Session 0), bộ lọc DNS cục bộ (`127.0.0.1:53` & `[::1]:53`, hỗ trợ SafeSearch và tách lọc theo phiên Child) cùng ứng dụng khay hệ thống PySide6 công khai trong phiên người dùng của trẻ.",
        first_line_indent=360,
    )
    doc.add_paragraph(
        "Đến thời điểm báo cáo (27/12/2026), toàn bộ mã nguồn của cả ba phân hệ đã hoàn tất, tích hợp và chạy thông suốt end-to-end trên Windows 11 x64 với **320/320 kiểm thử Python (93 server + 227 agent)**, **22/22 Vitest**, **24/24 Playwright E2E Demo**, **1/1 Playwright Live FastAPI E2E (4,4 s)** và **10/10 nhóm tính năng chạy thử live PASS** (kèm 3/3 pha live DNS proxy và tự động tắt DoH Chrome/Edge có hoàn nguyên). Nghiệm thu trên Windows 11 VM (07/12) đã chốt 10 bộ × 30 mẫu hiệu năng/độ trễ M4 (áp dụng chính sách max `4,605 s ≤ 60 s`, lệnh khẩn max `3,251 s < 5 s`, khóa phiên thật `3,620 s`), 9 phép thử đường vòng M3, khôi phục dịch vụ sau `52,363 s` và thực nghiệm chống lùi đồng hồ 3 giờ. Báo cáo này trình bày đầy đủ thiết kế kiến trúc, bảo mật, kết quả kiểm thử, các đợt vá lỗi tích hợp ngày 14–22/12, đồng thời ghi nhận trung thực các hạng mục thực nghiệm bổ sung còn mở (bắt gói Wireshark M1, đo 30 mẫu từ nút Lưu Dashboard M4, đo outage verify UUID M5, đo liên tục 1 giờ F1, Docker/Nginx live và quay video demo).",
        first_line_indent=360,
    )

    doc.add_heading(2, "Mục lục tóm tắt")
    doc.add_table(
        ["Chương / Mục", "Nội dung chính"],
        [
            ["Chương 1", "Tổng quan bài toán, Mục tiêu học tập (LO1–LO6), Triết lý Minh bạch (NT1–NT6) & Khung pháp lý Việt Nam"],
            ["Chương 2", "Kiến trúc hệ thống phân tán, 3 Ranh giới tin cậy & Đặc tả Giao thức đồng bộ"],
            ["Chương 3", "Đặc tả chức năng (F1–F5), Quy tắc đánh giá Chính sách, Mô hình Dữ liệu (ERD) & API v1"],
            ["Chương 4", "Thiết kế & Hiện thực Chi tiết các Phân hệ (Server · Agent/Windows/DNS · Dashboard/Tray)"],
            ["Chương 5", "Kiến trúc Bảo mật (F5), Tối thiểu Dữ liệu & Mô hình Mối đe dọa (STRIDE / ASVS)"],
            ["Chương 6", "Kết quả Kiểm thử Tự động, Nghiệm thu Thực tế Windows 11 & Tóm lược Phụ lục M1–M6"],
            ["Chương 7", "Phân công Nhiệm vụ, Đánh giá Đóng góp theo Phần trăm & Khai báo Sử dụng AI"],
            ["Chương 8", "Hướng dẫn Cài đặt Máy sạch (≤ 15 phút), Kết luận, Hướng phát triển & Tài liệu tham khảo"],
        ],
        col_weights=[1.8, 6.2],
        font_pt=10.0,
    )

    doc.add_heading(2, "Danh mục hình vẽ minh họa trong báo cáo")
    doc.add_bullet("**Hình 2.1:** Kiến trúc tổng thể hệ thống phân tán OpenGuard Kids & 3 ranh giới tin cậy (Chương 2).")
    doc.add_bullet("**Hình 2.2:** Sơ đồ tuần tự vòng đời giao thức: Enrollment → Signed Policy → Outbox → Lệnh khẩn (Chương 2).")
    doc.add_bullet("**Hình 3.1:** Mô hình thực thể quan hệ (ERD) cơ sở dữ liệu Server SQLite WAL và Kho cục bộ Agent (Chương 3).")
    doc.add_bullet("**Hình 4.1:** Sơ đồ luồng gói tin DNS trên Windows với OGK Loopback DNS Proxy `127.0.0.1:53` & `[::1]:53` (Chương 4).")
    doc.add_bullet("**Hình 6.1:** Bằng chứng thực nghiệm SafeSearch `Filtering on` có khóa trên Microsoft Edge ngày 07/12/2026 (Chương 6).")

    doc.add_heading(2, "Danh mục bảng biểu chính")
    doc.add_bullet("**Bảng 1.1 & 1.2:** Ánh xạ 6 mục tiêu học tập (LO1–LO6) và hiện thực hóa 6 nguyên tắc minh bạch bắt buộc (NT1–NT6).")
    doc.add_bullet("**Bảng 2.1:** Phân tách đặc quyền, trách nhiệm và ràng buộc của 6 thành phần hệ thống.")
    doc.add_bullet("**Bảng 3.1, 3.2 & 3.3:** Thứ tự ưu tiên đánh giá chính sách (1→7), bảng chân trị lọc tên miền và đặc tả API v1.")
    doc.add_bullet("**Bảng 5.1 & 5.2:** Kiến trúc bảo mật phòng thủ chiều sâu (F5) và 12 mối đe dọa STRIDE (`TM01–TM12`).")
    doc.add_bullet("**Bảng 6.1, 6.2 & 6.3:** Tổng hợp kiểm thử tự động, 6 lỗi tích hợp đã khắc phục và bảng trung thực các hạng mục còn mở.")
    doc.add_bullet("**Bảng 7.1, 7.2 & 7.3:** Phân công 32 đầu việc kèm tỷ lệ đóng góp phần trăm, lộ trình 5 tuần và tóm tắt khai báo AI.")

    # =========================================================================
    # CHƯƠNG 1
    # =========================================================================
    doc.add_heading(1, "CHƯƠNG 1. TỔNG QUAN BÀI TOÁN, TRIẾT LÝ MINH BẠCH VÀ KHUNG PHÁP LÝ", page_break_before=True)

    doc.add_heading(2, "1.1. Đặt vấn đề và phạm vi giải quyết")
    doc.add_paragraph(
        "Trẻ em trong độ tuổi tiểu học (6–11 tuổi) ngày càng tiếp xúc sớm với máy tính để học trực tuyến, tra cứu tài liệu và giải trí. Nếu không có cơ chế điều tiết phù hợp, trẻ dễ sử dụng máy quá thời lượng khuyến nghị, dùng máy khuya ảnh hưởng sức khỏe mắt và giấc ngủ, hoặc vô tình truy cập vào các trang web không phù hợp lứa tuổi. Ở chiều ngược lại, nếu phụ huynh cài đặt các phần mềm gián điệp chạy ẩn, chụp màn hình hay ghi nhận phím bấm, niềm tin giữa cha mẹ và con cái bị phá vỡ và dữ liệu cá nhân nhạy cảm của trẻ có nguy cơ rò rỉ.",
        first_line_indent=360,
    )
    doc.add_paragraph(
        "Bài toán đặt ra là xây dựng ứng dụng **OpenGuard Kids (OGK)** hoạt động trên máy tính Windows 10/11 (x64) của trẻ, kết nối với máy chủ điều phối và bảng điều khiển web cho phụ huynh (sử dụng tốt trên cả điện thoại di động). Ứng dụng giải quyết đồng thời bốn bài toán kỹ thuật trọng tâm: (i) quản lý thời lượng sử dụng thực theo ngày, khung giờ tuần 7×48 và nhóm ứng dụng; (ii) kiểm soát ứng dụng theo tên tiến trình kết hợp mã băm SHA-256 và lọc website theo 6 nhóm phân loại bằng DNS proxy cục bộ; (iii) duy trì hoạt động bền vững khi mất kết nối mạng mà không làm mất hay nhân đôi sự kiện sử dụng; và (iv) bảo vệ nghiêm ngặt quyền riêng tư, tính minh bạch hai chiều và khả năng chống can thiệp cơ bản từ tài khoản người dùng chuẩn.",
        first_line_indent=360,
    )

    doc.add_heading(2, "1.2. Ánh xạ 6 mục tiêu học tập (Learning Outcomes LO1–LO6)")
    doc.add_table(
        ["Mã LO", "Mục tiêu học tập theo đề bài", "Minh chứng cụ thể trong sản phẩm OpenGuard Kids"],
        [
            ["LO1", "Thiết kế kiến trúc client–server phân tán gồm agent, server và web dashboard; đặc tả giao thức đồng bộ.", "Ba phân hệ độc lập giao tiếp qua hợp đồng `contracts/schemas/` (8 JSON Schema Draft 2020-12); đặc tả đầy đủ vòng đời Enrollment, Heartbeat 60s, Signed Policy, WebSocket Notify và Idempotent Outbox trong `docs/design/ARCHITECTURE.md` & `docs/design/API.md`."],
            ["LO2", "Hiện thực và giải thích cơ chế kiểm soát mạng ở tầng DNS và tầng tiến trình trên Windows.", "Loopback DNS Proxy UDP/TCP IPv4/IPv6 (`agent/dns/proxy.py`) kèm `SO_EXCLUSIVEADDRUSE`, SafeSearch đệ quy, lọc theo phiên Child (`child_session_only`) và `WindowsProcessExecutor` kiểm tra SID/Session/CreationTime + SHA-256."],
            ["LO3", "Phân tích đường vòng (bypass) và đề xuất biện pháp đối phó tương xứng, nêu rõ giới hạn.", "9 phép thử bypass thực tế trên Windows 11 VM (`TV2-bypass-2026-12-07.json`) phân tách rõ kiểm soát của OS vs OGK và trình bày trung thực các đường vòng DoH/DoT/VPN/IP trực tiếp/Safe Mode/USB boot ở Phụ lục M3."],
            ["LO4", "Áp dụng nguyên tắc bảo mật (xác thực, mã hóa, phân quyền, audit) và tối thiểu dữ liệu cho trẻ em.", "Argon2id + lockout 15p, HttpOnly/SameSite/CSRF, TLS 1.2+ & SPKI Pinning, Ed25519 policy signing, DPAPI + ProgramData ACL, RBAC ownership chống IDOR, 12 mối đe dọa STRIDE và `docs/PRIVACY.md`."],
            ["LO5", "Vận dụng khung pháp lý Việt Nam về bảo vệ trẻ em trên không gian mạng vào quyết định thiết kế mã nguồn.", "Ghi nhận sự đồng ý của phụ huynh tại bước ghép mã 8 ký tự (Nghị định 13/2023/NĐ-CP), tối thiểu dữ liệu NT2, quyền xóa toàn bộ dữ liệu server + agent, retention 90 ngày, khóa cứng miễn chặn Tổng đài 111 và cổng giáo dục (Luật Trẻ em 2016)."],
            ["LO6", "Đo lường, kiểm thử và bảo vệ được các lựa chọn kỹ thuật trước phản biện trực tiếp.", "320 kiểm thử Python + 22 Vitest + 24 Playwright E2E + Live API E2E + 10/10 live tests; bộ đo 30 mẫu M4, phân tích sai số VM 1 vCPU, công cụ đo độc lập `scripts/ogk_lab_observer.py` và nguyên tắc báo cáo trung thực không ngụy tạo số liệu."],
        ],
        col_weights=[0.9, 2.8, 4.3],
        font_pt=9.8,
    )

    doc.add_heading(2, "1.3. Hiện thực hóa 6 nguyên tắc minh bạch bắt buộc (NT1–NT6) và Danh mục cấm")
    doc.add_paragraph(
        "Khác với các yêu cầu tính năng thông thường, sáu nguyên tắc NT1–NT6 là ràng buộc kiến trúc bắt buộc xuyên suốt cả tầng cơ sở dữ liệu, API, Agent Windows lẫn giao diện người dùng:",
        first_line_indent=360,
    )
    doc.add_table(
        ["Mã", "Nguyên tắc bắt buộc", "Hiện thực hóa trong mã nguồn & kiểm chứng"],
        [
            ["NT1", "Trẻ biết mình đang được hỗ trợ (không chạy ẩn)", "`agent/tray/app.py` gọi `ensure_tray_available()` kiểm tra `QSystemTrayIcon.isSystemTrayAvailable()` theo cơ chế **fail-stop** (nếu không thể hiển thị biểu tượng khay hệ thống thì agent tự dừng). Khi khởi động phát thông báo công khai; cung cấp tab “Phần mềm này làm gì?” viết bằng ngôn ngữ học sinh tiểu học."],
            ["NT2", "Tối thiểu dữ liệu (Data Minimisation)", "Lược đồ sự kiện chỉ chứa tên ứng dụng/miền cấp hai, thời lượng, dấu thời gian và mã lý do. Cấm tuyệt đối URL đầy đủ, `window_title`, keylog, ảnh chụp màn hình. `agent/tray/ipc_client.py` kiểm tra đệ quy `assert_nt2_clean()` chặn mọi trường cấm ngay tại IPC; `RequestDialog` từ chối nhập URL đầy đủ."],
            ["NT3", "Trẻ có tiếng nói và đối thoại công bằng", "Tray cung cấp nút **Xin thêm giờ**, **Xin mở ứng dụng** và **Em nghĩ trang này bị chặn nhầm**. Khi mất mạng, `OfflineRequestStore` (SQLite) lưu bền vững yêu cầu kèm nhãn “Chưa gửi (N)”. Phụ huynh duyệt một lần nguyên tử trên `RequestsPage` và trẻ nhận phản hồi rõ ràng."],
            ["NT4", "Mọi hành động chặn đều giải thích được", "Không chặn im lặng và không giả vờ lỗi mạng. `explain_reason_code()` và `BlockingDialog` hiển thị mã lý do tiếng Việt thân thiện kèm người đặt luật (`rule_owner = Phụ huynh`). Khi DNS proxy chặn tên miền, dịch vụ đẩy thông báo không chặn qua `domain_notices` lên Tray."],
            ["NT5", "Minh bạch hai chiều giữa cha mẹ và con", "Hệ thống cung cấp vai trò `child-view` được kiểm tra quyền sở hữu ở tầng truy vấn SQL. Trẻ đăng nhập Dashboard xem cùng báo cáo ngày/tuần, cùng chính sách đang áp dụng (chỉ đọc — GET được mở, PUT bị khóa `403`) và toàn bộ nhật ký thay đổi luật (`AuditLog`)."],
            ["NT6", "An toàn có ưu tiên tuyệt đối", "Danh sách **Protected Allowlist** gồm 6 tên miền thiết yếu (Tổng đài quốc gia bảo vệ trẻ em `tongdai111.vn`, cổng học trực tuyến/trường học, dịch vụ cứu hộ) được khóa cứng trong `contracts/data/domain_catalog.json`, `agent/dns/rules.py` và khóa nút sửa trên `WebFilterPage`. Khóa phiên Windows dùng cơ chế chuẩn của OS, không chặn cuộc gọi/chức năng khẩn cấp."],
        ],
        col_weights=[0.8, 2.2, 5.0],
        font_pt=9.6,
    )

    doc.add_callout(
        "TUÂN THỦ DANH MỤC CẤM CỦA ĐỒ ÁN",
        [
            "• Không hiện thực tính năng đọc nội dung tin nhắn, email, tài liệu học tập, nội dung gõ phím (keylogger), tiêu đề cửa sổ (window title), ảnh chụp màn hình hay webcam.",
            "• Không ẩn tiến trình, không ẩn Windows Service, không dùng kỹ thuật rootkit, kernel hook hoặc chống gỡ cài đặt kiểu mã độc.",
            "• Không gửi bất kỳ dữ liệu đo lường nào của trẻ tới dịch vụ phân tích hay máy chủ bên thứ ba; không thử nghiệm trên trẻ em thật hoặc trên máy của người khác khi chưa có sự đồng ý rõ ràng.",
            "• Bộ 215 tên miền kiểm thử và phân loại sử dụng 100% tên miền công khai an toàn hoặc tên miền giả định `.test`; tuyệt đối không đưa tên miền nội dung người lớn thật vào kho mã nguồn.",
        ],
        fill="FEF2F2",
        border="DC2626",
    )

    doc.add_heading(2, "1.4. Vận dụng khung pháp lý Việt Nam vào quyết định thiết kế mã nguồn")
    doc.add_paragraph(
        "Đồ án đối chiếu trực tiếp hai văn bản pháp luật trọng tâm tại Việt Nam là **Nghị định 13/2023/NĐ-CP** về bảo vệ dữ liệu cá nhân (đặc biệt Điều 20 về xử lý dữ liệu cá nhân của trẻ em) và **Luật Trẻ em 2016** (quyền được bảo vệ, tiếp cận thông tin an toàn và bí mật đời sống riêng tư trên môi trường mạng) để chuyển hóa thành bốn cơ chế kỹ thuật cụ thể trong mã nguồn:",
        first_line_indent=360,
    )
    doc.add_bullet("**Ghi nhận sự đồng ý có xác thực của cha mẹ (Điều 20, Nghị định 13/2023):** Thiết bị không thể tự động thu thập dữ liệu khi chưa được ghép đôi. Quá trình ghép đôi buộc phụ huynh đăng nhập phiên đã xác thực, chủ động sinh mã 8 ký tự một lần (hạn 10 phút, băm HMAC-SHA256) gắn với một `child_id` cụ thể và nhập trực tiếp trên máy trẻ. Hệ thống lưu lại `AuditLog` và `TransparencyRecord` làm dấu vết giải trình.")
    doc.add_bullet("**Tối thiểu hóa dữ liệu và giới hạn thời gian lưu trữ:** Không thu thập dữ liệu nhạy cảm vượt quá mục đích quản lý thời lượng; mọi bảng hoạt động (`usage_intervals`, `device_events`, `requests`, `grants`, `commands`, `audit_logs`) áp dụng chính sách **retention 90 ngày** với tác vụ dọn dẹp theo lô (`server/app/services/retention.py`).")
    doc.add_bullet("**Quyền yêu cầu xóa dữ liệu đồng bộ hai đầu:** Phụ huynh có nút **“Xóa toàn bộ dữ liệu của con tôi”** (`POST /api/v1/children/{id}/delete-all`) thực hiện xóa idempotent toàn bộ lịch sử trên server, phát lệnh `DELETE_ALL_DATA` xóa sạch các bảng SQLite cục bộ và `credentials.dpapi` trên Agent (đã xác minh ACK `0,768 s` trên Windows 11 VM), và chỉ giữ một bản ghi tombstone audit đã lược sạch dữ liệu cá nhân.")
    doc.add_bullet("**Bảo đảm kênh trợ giúp khẩn cấp cho trẻ em (Luật Trẻ em 2016):** Tổng đài Quốc gia Bảo vệ Trẻ em **111** (`tongdai111.vn`) và các cổng giáo dục thiết yếu nằm trong Protected Allowlist có độ ưu tiên cao nhất ở tầng DNS (luôn đánh giá trước `hard_block` và không thể bị phụ huynh vô tình chặn nhầm).")

    # =========================================================================
    # CHƯƠNG 2
    # =========================================================================
    doc.add_heading(1, "CHƯƠNG 2. KIẾN TRÚC HỆ THỐNG VÀ ĐẶC TẢ GIAO THỨC ĐỒNG BỘ", page_break_before=True)

    doc.add_heading(2, "2.1. Kiến trúc tổng thể và phân tách trách nhiệm")
    doc.add_paragraph(
        "OpenGuard Kids được kiến trúc theo mô hình client–server phân tán gồm ba phân hệ triển khai độc lập và một kho hợp đồng dữ liệu dùng chung (`contracts/`). Điểm then chốt trong kiến trúc Windows của OGK là **tách biệt ranh giới đặc quyền giữa Session 0 và phiên tương tác người dùng (Interactive Session)**: mọi nghiệp vụ áp đặt luật, ký xác minh chính sách, lưu trạng thái, lắng nghe DNS cổng 53 và giao tiếp HTTPS với server đều nằm trong **Windows Service chạy dưới tài khoản LocalSystem (Session 0)**; trong khi giao diện minh bạch cho trẻ và cảm biến thao tác cục bộ (`GetLastInputInfo`, cửa sổ foreground) chạy trong **tiến trình Helper/Tray thuộc phiên người dùng Standard của trẻ**.",
        first_line_indent=360,
    )

    doc.add_image(
        diagrams_dir / "fig2_1_architecture.png",
        "Hình 2.1 — Kiến trúc tổng thể hệ thống phân tán OpenGuard Kids và ba ranh giới tin cậy (Trust Boundaries).",
        max_width_in=6.4,
        max_height_in=3.8,
    )

    doc.add_table(
        ["Thành phần", "Đặc quyền / Công nghệ", "Trách nhiệm chính", "Ràng buộc không được làm"],
        [
            ["OGK-Server", "FastAPI · SQLAlchemy · Alembic · SQLite WAL · Nginx TLS 1.2/1.3", "Xác thực phụ huynh, kiểm soát quyền sở hữu, phát hành mã ghép đôi, ký số policy Ed25519, nhận sự kiện dedup, hàng đợi lệnh + WebSocket notify, tổng hợp báo cáo, retention 90 ngày.", "Không tin `device_id` do payload agent tự gửi; không lưu plaintext mật khẩu/token; không phát lệnh thực thi shell từ xa."],
            ["OGK-Dashboard", "React 19 · TypeScript 5.7 · Vite 6 · Responsive Mobile", "8 màn hình quản trị cho phụ huynh (lịch 7×48, quota, app SHA-256, lọc web 6 nhóm, duyệt yêu cầu, lệnh khẩn, báo cáo/audit, hồ sơ) và chế độ chỉ đọc `child-view` (NT5).", "Không kết nối trực tiếp tới Agent; không lưu device token; không hiển thị “thành công” cho lệnh khẩn trước khi nhận ACK `executed`."],
            ["Agent Core (`agent/core`)", "Python thuần (không import pywin32/psutil)", "Đánh giá chính sách theo thứ tự ưu tiên, bộ đếm `UsageCounter` checkpoint, tách nửa đêm, `GraceController` 60s, `FakeClock`/`SystemClock` phục vụ kiểm thử đơn vị độc lập OS.", "Không phụ thuộc API Windows; không tự cộng bù mù khi thiếu telemetry; không coi telemetry thiếu là `usage = 0`."],
            ["Agent Service (`agent/windows`)", "Windows Service Session 0 (`LocalSystem`) · PyInstaller onedir", "Giám sát phiên Child qua WTS, khởi chạy/phục hồi Helper, xác thực Named Pipe, thực thi chặn app theo SID/SHA-256, vận hành DNS proxy, đồng bộ HTTPS/WSS & DPAPI.", "Không hiển thị GUI từ Session 0; không tin SID/session khai trong payload IPC; không chạy ở chế độ ẩn khi Tray lỗi."],
            ["Helper & Tray (`agent/tray`)", "PySide6 chạy trong phiên Standard User của trẻ", "Đo foreground/idle trong đúng phiên tương tác, hiển thị thời gian còn lại, cảnh báo 10/5/1 phút, giải thích lý do chặn NT4, gửi yêu cầu (có SQLite offline queue).", "Không chứa device token hay quyền ghi vào `ProgramData`; không cung cấp nút dừng Service; fail-stop nếu mất icon khay."],
            ["Loopback DNS Proxy (`agent/dns`)", "UDP/TCP IPv4 `127.0.0.1:53` & IPv6 `[::1]:53`", "Chuẩn hóa IDNA, lọc tên miền + subdomain theo 6 nhóm & Protected Allowlist NT6, cưỡng chế SafeSearch `CNAME + A/AAAA`, lọc riêng phiên Child, backup/restore adapter.", "Không mở cổng ra LAN (open resolver); không forward vòng lặp loopback; không giải mã HTTPS (MITM) hay ghi full URL history."],
        ],
        col_weights=[1.5, 1.8, 2.7, 2.0],
        font_pt=9.2,
    )

    doc.add_heading(2, "2.2. Ba ranh giới tin cậy (Trust Boundaries)")
    doc.add_bullet("**Ranh giới #1 — Trình duyệt Phụ huynh/Trẻ ↔ OGK-Server:** Kênh HTTPS cùng nguồn gốc (`/api/v1`) bảo vệ bằng cookie phiên `HttpOnly`, `SameSite=Lax` (`Secure` trong production) thời hạn 12 giờ, kết hợp header `X-CSRF-Token` cho mọi thao tác ghi và kiểm tra quyền sở hữu `child.owner_id == current_user.id` ngay trong câu truy vấn cơ sở dữ liệu.")
    doc.add_bullet("**Ranh giới #2 — OGK-Agent Service ↔ OGK-Server:** Agent luôn chủ động mở kết nối ra ngoài (outbound-only, không mở cổng nhận kết nối từ mạng ngoài) qua HTTPS TLS 1.2+ có xác minh CA, hostname và **ghim chứng chỉ lá SPKI SHA-256** (hỗ trợ active pin + backup pin xoay vòng, fail-closed nếu sai pin). Xác thực bằng `access_token` opaque 15 phút và `refresh_token` 30 ngày xoay vòng theo từng thiết bị.")
    doc.add_bullet("**Ranh giới #3 — Windows Service (Session 0) ↔ Helper/Tray (Interactive Session):** Giao tiếp qua Windows Named Pipe (`\\\\.\\pipe\\OpenGuardKidsIpc`) thiết lập DACL chỉ cho phép `LocalSystem` và đúng `child_sid`, từ chối kết nối mạng từ xa (`PIPE_REJECT_REMOTE_CLIENTS`). Service xác minh lại PID, SID và Session ID thực của tiến trình client qua Windows API thay vì tin dữ liệu trong payload, giới hạn gói tin tối đa `4.096 byte`, chống phát lại UUID và kiểm tra đệ quy NT2.")

    doc.add_heading(2, "2.3. Đặc tả vòng đời và giao thức đồng bộ")
    doc.add_paragraph(
        "Toàn bộ luồng trao đổi dữ liệu giữa Dashboard, Server, Service và Helper tuân thủ năm cơ chế giao thức cốt lõi được yêu cầu ở Mục 4.3 của đề bài:",
        first_line_indent=360,
    )

    doc.add_image(
        diagrams_dir / "fig2_2_protocol.png",
        "Hình 2.2 — Sơ đồ tuần tự vòng đời giao thức đồng bộ: Enrollment, Signed Policy, Event Outbox và Lệnh khẩn WebSocket.",
        max_width_in=6.4,
        max_height_in=3.8,
    )

    doc.add_bullet("**1. Ghép đôi thiết bị (Enrollment):** Phụ huynh tạo mã 8 ký tự (bảng chữ cái loại bỏ `I`, `O`, `0`, `1` để tránh đọc nhầm), có hiệu lực **10 phút**, chỉ dùng **một lần**, lưu bằng HMAC-SHA256 kèm `OGK_ENROLLMENT_PEPPER` (≥ 32 bytes). Thử sai 5 lần trong 15 phút từ một IP sẽ khóa IP 15 phút. Khi Agent gọi `POST /api/v1/agent/enroll`, server tiêu thụ mã và tạo thiết bị trong cùng một giao dịch SQLite, cấp cặp access token (15 phút) và refresh token (30 ngày). Dùng lại refresh token cũ (dấu hiệu đánh cắp/replay) sẽ thu hồi ngay toàn bộ family credential của thiết bị.")
    doc.add_bullet("**2. Chính sách bất biến có ký số Ed25519 và kiểm soát tranh chấp:** Mỗi lần phụ huynh lưu chính sách (`PUT /api/v1/devices/{id}/policy`), server kiểm tra `If-Match` / `expected_version` (trả `409 VERSION_CONFLICT` nếu phiên bản cũ), kiểm chứng JSON Schema Draft 2020-12 (`additionalProperties: false`), chuẩn hóa canonical JSON (UTF-8, sắp xếp khóa, không khoảng trắng thừa) và ký bằng khóa riêng **Ed25519**. Agent xác minh chữ ký bằng khóa công khai tin cậy và kiểm tra `device_id` + tính tăng dần của `policy_version` trước khi áp dụng nguyên tử; nếu phát hiện sửa đổi dù chỉ 1 byte, Agent từ chối và giữ nguyên bản chính sách hợp lệ trước đó.")
    doc.add_bullet("**3. Nhịp tim (Heartbeat) 60 giây và đối chiếu giờ máy chủ:** Mỗi 60 giây, Agent gửi `applied_policy_version`, `agent_version` và bản tóm tắt `health` (tối đa 8 trường) tới `POST /api/v1/agent/heartbeat`. Server cập nhật `last_seen_at`, trả về `server_time` (cho `ServerTimeGuard` phát hiện lệch đồng hồ > 60s) và `desired_policy_version`. Nếu vượt quá **180 giây** không nhận heartbeat, Dashboard hiển thị thiết bị mất liên lạc (không suy diễn máy đã tắt). Khi `desired_policy_version > applied_policy_version`, Agent lập tức tải `GET /api/v1/agent/policy`.")
    doc.add_bullet("**4. Lệnh khẩn qua WebSocket (< 5 giây) và nguyên tắc `delivered ≠ executed`:** Các lệnh nằm trong danh sách cho phép cố định (`LOCK_SESSION`, `CLEAR_MANUAL_LOCK`, `TEMPORARY_TIME_EXEMPTION`, `EXEMPT_UNTIL_LOCAL_DAY_END`, `DELETE_ALL_DATA`). Server phát tín hiệu đánh thức tức thời `command.created` qua `WS /api/v1/agent/commands/notify` (xác thực bằng header `Authorization: Bearer`, tuyệt đối không đặt token trên URL query string), song song với luồng polling dự phòng 1 giây tách biệt khỏi luồng upload dữ liệu. Mọi lệnh đi qua máy trạng thái `queued → delivered → executed | failed | expired`. Đặc biệt với `LOCK_SESSION`, Agent chỉ gửi ACK `executed` sau khi đọc trực tiếp `WTSINFOEX` xác nhận phiên Child đã thực sự bị khóa (theo ADR-0002).")
    doc.add_bullet("**5. Chế độ ngoại tuyến, Outbox chống trùng và Chính sách hết hạn sau N ngày mất mạng:** Khi mất kết nối server, Agent tiếp tục áp dụng `SignedPolicyCache` và ghi sự kiện kèm `event_id` (UUID v4 ổn định) vào `events.sqlite`. Khi có mạng trở lại, `EventOutbox` gửi theo lô tối đa 100 sự kiện; server khử trùng nguyên tử theo ràng buộc `UNIQUE(device_id, event_id)` rồi mới trả `acknowledged_event_ids` sau khi commit. Đối với yêu cầu lựa chọn **fail-open hay fail-closed sau N ngày mất kết nối** (Mục 4.3, trang 5 đề bài), nhóm lựa chọn mô hình **Graceful Local Enforcement (duy trì luật ký số cục bộ gần nhất + bảo vệ an toàn NT6)**: không khóa trắng máy (fail-closed) gây cản trở học tập khi gia đình mất Internet dài ngày, đồng thời không tự tắt toàn bộ kiểm soát (fail-open) để tránh việc rút dây mạng nhằm qua mặt hạn mức; sau 180 giây Tray hiển thị rõ trạng thái `offline` và cảnh báo đồng bộ nếu mất kết nối kéo dài nhiều ngày.")

    doc.add_heading(2, "2.4. Hợp đồng tích hợp dùng chung (`contracts/`)")
    doc.add_paragraph(
        "Để ba thành viên phát triển song song mà không lệch cấu trúc dữ liệu (Server không import mã Agent và ngược lại), thư mục `contracts/` đóng vai trò nguồn sự thật duy nhất (Single Source of Truth) gồm **8 tệp JSON Schema Draft 2020-12** (`common`, `policy`, `event`, `command`, `command_ack`, `request`, `grant`, `ipc_message`), bộ fixtures mẫu dùng chung và danh mục **215 tên miền** (`contracts/data/domain_catalog.json`) phân loại thành 6 nhóm nội dung kèm 6 tên miền miễn chặn NT6.",
        first_line_indent=360,
    )

    # =========================================================================
    # CHƯƠNG 3
    # =========================================================================
    doc.add_heading(1, "CHƯƠNG 3. ĐẶC TẢ CHỨC NĂNG, THIẾT KẾ DỮ LIỆU VÀ API", page_break_before=True)

    doc.add_heading(2, "3.1. Đặc tả chức năng F1–F4 và Quy tắc đánh giá chính sách")
    doc.add_paragraph(
        "Lõi `agent/core/engine.py` đánh giá quyền sử dụng tại mọi thời điểm theo một **thứ tự ưu tiên xác định** (từ 1 đến 7) và trả về đối tượng `Decision` bất biến gồm `allowed`, `reason_code`, `rule_id`, `remaining_seconds` và `next_transition_at`. Nhờ tính toán tập trung theo một công thức duy nhất, cả Windows Service, Tray PySide6 và Web Dashboard đều hiển thị nhất quán thời lượng còn lại và lý do chặn.",
        first_line_indent=360,
    )

    doc.add_table(
        ["Ưu tiên", "Điều kiện kiểm tra", "Quyết định & Mã lý do", "Ghi chú nghiệp vụ / Phạm vi ngoại lệ"],
        [
            ["1", "Khóa thủ công (`manual_lock`) đang bật", "Deny — `MANUAL_LOCK`", "Không có khoảng ân hạn 60s; chỉ lệnh `CLEAR_MANUAL_LOCK` của phụ huynh mới mở được."],
            ["2", "Ứng dụng đang chạy nằm trong danh sách chặn (tên hoặc SHA-256) và không có ngoại lệ còn hạn", "Deny — `APP_BLOCKED`", "Kết thúc đúng tiến trình thuộc `child_sid`, giữ nguyên tiến trình Parent/System; hiện hộp thoại giải thích NT4."],
            ["3", "Ứng dụng bị chặn nhưng có `app_exception` còn hạn cho đúng app & thiết bị", "Bỏ qua cổng chặn app, tiếp tục kiểm tra cổng 4–6", "Không được vượt qua `manual_lock` hoặc tổng hạn mức ngày."],
            ["4", "Ngoài khung giờ tuần 7×48 (`[start, end)` nửa mở theo múi giờ trẻ) và không có time exemption", "Deny — `OUTSIDE_SCHEDULE`", "Áp dụng khoảng ân hạn 60 giây bằng monotonic clock để trẻ kịp lưu bài học rồi khóa phiên."],
            ["5", "Hết tổng hạn mức sử dụng trong ngày (`total_daily_seconds`) và không có time exemption", "Deny — `DAILY_QUOTA_EXCEEDED`", "Cảnh báo không chặn tại mốc còn 10, 5 và 1 phút; cộng thêm giờ chỉ tăng hạn mức trong đúng ngày địa phương đó."],
            ["6", "Hết ngân sách riêng theo nhóm ứng dụng (ví dụ: Trò chơi 45 phút, Học tập không giới hạn)", "Deny — `CATEGORY_QUOTA_EXCEEDED`", "Ngân sách nhóm hoạt động độc lập và luôn là tập con của tổng thời gian sử dụng máy."],
            ["7", "Không vướng bất kỳ cổng kiểm soát nào ở trên", "Allow — `ALLOWED`", "Tiếp tục ghi nhận thời lượng sử dụng thực khi phiên active, unlocked, awake và idle < 300s."],
        ],
        col_weights=[0.7, 2.5, 1.9, 2.9],
        font_pt=9.4,
    )

    doc.add_heading(3, "Bảng chân trị lọc tên miền (Domain Filtering Truth Table)")
    doc.add_paragraph(
        "Mọi tên miền trước khi so khớp đều được chuẩn hóa IDNA ASCII, chuyển chữ thường và loại bỏ dấu chấm cuối. Luật cho `example.com` khớp chính xác `example.com` và mọi tên miền con theo ranh giới nhãn (`sub.example.com`), nhưng **không khớp nhầm** `badexample.com`. Thứ tự ưu tiên bất biến như sau:",
        first_line_indent=360,
    )
    doc.add_table(
        ["Protected NT6", "Hard Block", "Explicit Allow", "Luật nhóm (Category)", "Chế độ (Mode)", "Kết quả quyết định"],
        [
            ["Khớp", "Bất kỳ", "Bất kỳ", "Bất kỳ", "Bất kỳ", "**ALLOW** — Khóa cứng NT6, không thể bị ghi đè"],
            ["Không", "Khớp", "Bất kỳ", "Bất kỳ", "Bất kỳ", "**BLOCK** (`NXDOMAIN`) — Ưu tiên cao nhất cho luật phụ huynh"],
            ["Không", "Không", "Khớp", "Bất kỳ", "Blocklist / Allowlist", "**ALLOW** (áp dụng kèm khung giờ nếu cấu hình)"],
            ["Không", "Không", "Không", "Category = `block`", "Blocklist / Allowlist", "**BLOCK** (`NXDOMAIN`)"],
            ["Không", "Không", "Không", "Category = `restrict`", "Blocklist / Allowlist", "Chỉ **ALLOW** trong khung `restricted_schedule`; ngoài giờ **BLOCK**"],
            ["Không", "Không", "Không", "Category = `allow`", "Blocklist / Allowlist", "**ALLOW**"],
            ["Không", "Không", "Không", "Không khớp", "Blocklist / Allowlist", "Blocklist → **ALLOW** · Allowlist → **BLOCK**"],
        ],
        col_weights=[1.1, 0.9, 1.1, 1.5, 1.3, 2.1],
        font_pt=9.3,
    )

    doc.add_heading(2, "3.2. Mô hình dữ liệu (ERD) và lưu trữ hai đầu")
    doc.add_paragraph(
        "Cơ sở dữ liệu máy chủ sử dụng **SQLite bật chế độ WAL (`journal_mode=WAL`)**, `foreign_keys=ON` và `busy_timeout=5000 ms` trên mọi kết nối, quản lý lược đồ bằng **5 bản migration Alembic** tuần tự. Phía Agent lưu trữ cục bộ trong thư mục `%ProgramData%\\OpenGuardKidsB05` (khóa ACL chỉ `SYSTEM` và `Administrators`) với các tệp SQLite chuyên biệt tách trách nhiệm để bảo toàn dữ liệu khi mất điện hoặc khởi động lại đột ngột.",
        first_line_indent=360,
    )

    doc.add_image(
        diagrams_dir / "fig3_1_erd.png",
        "Hình 3.1 — Mô hình thực thể quan hệ (ERD) cơ sở dữ liệu Server SQLite WAL (15 bảng) và Kho dữ liệu cục bộ của Agent.",
        max_width_in=6.4,
        max_height_in=3.8,
    )

    doc.add_heading(2, "3.3. Đặc tả giao diện lập trình ứng dụng (API v1)")
    doc.add_paragraph(
        "Tất cả endpoint nằm dưới tiền tố `/api/v1`, trao đổi JSON UTF-8, dấu thời gian chuẩn RFC 3339 UTC (`Z`) và khóa định danh UUID v4. Các lỗi trả về bao bọc theo cấu trúc thống nhất `{error: {code, message, request_id, details}}` kèm mã trạng thái HTTP chuẩn (`400`, `401`, `403`, `404`, `409`, `422`, `428`, `429`, `503`) và không bao giờ tiết lộ bí mật hay quyền sở hữu tài nguyên của gia đình khác.",
        first_line_indent=360,
    )
    doc.add_table(
        ["Nhóm API", "Các endpoint chính (`/api/v1/...`)", "Cơ chế xác thực & bất biến bảo vệ"],
        [
            ["Xác thực & Hồ sơ (Parent / Child-view)", "`POST /auth/login`, `POST /auth/logout`, `GET /auth/me`, `GET /auth/children`", "Argon2id (mật khẩu ≥ 10 ký tự), khóa 15 phút sau 5 lần sai theo `(email, IP)`. Cookie `HttpOnly`, `SameSite=Lax`, hạn 12 giờ; logout hủy phiên phía server; kiểm tra `X-CSRF-Token`."],
            ["Ghép đôi & Quản lý thiết bị", "`POST /enrollment-codes`, `GET /devices`, `POST /devices/{id}/revoke`", "Parent tạo mã 8 ký tự / 10 phút gắn đúng `child_id` thuộc sở hữu. `GET /devices` trả thêm `windows_sid`, `server_policy_version`, `applied_policy_version`, `manual_lock` (bản vá 14/12)."],
            ["Chính sách ký số Ed25519", "`GET /devices/{id}/policy`, `PUT /devices/{id}/policy`", "`GET` mở quyền chỉ đọc cho `child-view` đúng hồ sơ (NT5), `PUT` khóa `403` với `child-view` và yêu cầu `If-Match` + CSRF với `parent`; trả `409 VERSION_CONFLICT` khi xung đột."],
            ["Yêu cầu & Lệnh khẩn", "`GET /requests`, `POST /requests/{id}/decision`, `POST /devices/{id}/commands`, `GET /devices/{id}/commands`", "Duyệt/từ chối yêu cầu bằng conditional update nguyên tử từ `pending` (chỉ tạo tối đa 1 grant). Lệnh khẩn kiểm tra allowlist, `dedup_key` duy nhất và trả `result_code` sau ACK."],
            ["Báo cáo, Audit & Xóa dữ liệu", "`GET /reports/daily`, `GET /reports/weekly`, `GET /audit`, `POST /children/{id}/delete-all`", "Báo cáo tính theo múi giờ `child.timezone` (mặc định `Asia/Ho_Chi_Minh`, tuần bắt đầu từ Thứ 2), không cộng đôi app/máy. Audit phân trang cursor có redaction. `delete-all` xóa server + phát lệnh `DELETE_ALL_DATA`."],
            ["Giao tiếp Agent", "`POST /agent/enroll`, `POST /agent/refresh`, `GET /agent/me`, `POST /agent/heartbeat`, `GET /agent/policy`, `POST /agent/events/batch`, `POST /agent/requests`, `GET /agent/commands`, `POST /agent/commands/{id}/ack`, `WS /agent/commands/notify`", "HTTPS TLS 1.2+ kèm SPKI Pinning; access token 15p + refresh rotation 30 ngày (replay cũ revoke toàn bộ credential). `device_id` luôn suy ra từ bearer credential; `events/batch` tối đa 100 event/lô, ACK chỉ trả sau commit."],
        ],
        col_weights=[1.6, 3.0, 3.4],
        font_pt=9.3,
    )

    # =========================================================================
    # CHƯƠNG 4
    # =========================================================================
    doc.add_heading(1, "CHƯƠNG 4. THIẾT KẾ VÀ HIỆN THỰC CHI TIẾT CÁC PHÂN HỆ", page_break_before=True)

    doc.add_heading(2, "4.1. Phân hệ Máy chủ điều phối và Triển khai (OGK-Server — TV1)")
    doc.add_paragraph(
        "Phân hệ `server/` xây dựng trên **FastAPI + SQLAlchemy 2 + Alembic** và tổ chức tách lớp rõ ràng giữa `api/` (routing, validation Pydantic `extra='forbid'`), `auth/` (xác thực phiên, CSRF, bearer token thiết bị), `models/` (15 thực thể ORM có CheckConstraint và UniqueConstraint) và `services/` (ký chính sách Ed25519, tổng hợp báo cáo, retention 90 ngày, WebSocket hub).",
        first_line_indent=360,
    )
    doc.add_bullet("**Khởi động an toàn ở chế độ production (`server/app/config.py`):** Bắt buộc phải cấu hình cơ sở dữ liệu SQLite dạng tệp, `OGK_ENROLLMENT_PEPPER` dài tối thiểu 32 bytes và cặp khóa ký Ed25519 hợp lệ (`OGK_POLICY_SIGNING_KEY_ID`, `OGK_POLICY_SIGNING_PRIVATE_KEY`); tuyệt đối không dùng giá trị khóa dự phòng mặc định.")
    doc.add_bullet("**Chống xung đột ghi SQLite WAL (`server/app/services/ingest.py`):** Mọi giao dịch ghi quan trọng gọi `begin_write_transaction()` cùng cấu hình 1 worker Uvicorn và `busy_timeout = 5000 ms`, đảm bảo nguyên tử khi nhiều yêu cầu cập nhật đồng thời (đã kiểm chứng bằng `test_db_concurrency.py`).")
    doc.add_bullet("**Sao lưu và phục hồi nóng (`server/app/db/backup.py`):** Dùng SQLite Online Backup API thay vì sao chép tệp thô khi WAL đang hoạt động; xác minh `PRAGMA integrity_check`, `foreign_key_check` và phiên bản migration Alembic trước khi chấp nhận bản phục hồi, đồng thời giữ bản sao lưu dự phòng trước khi ghi đè.")
    doc.add_bullet("**Triển khai HTTPS & Reverse Proxy (`deploy/`):** Cung cấp `docker-compose.yml` và `nginx.conf` chỉ mở cổng 443 với TLS 1.2/1.3, hỗ trợ nâng cấp WebSocket, ghi đè `X-Forwarded-For` bằng `$remote_addr` chống giả mạo IP khi giới hạn tần suất đăng nhập, và cấu hình access log chỉ ghi phương thức + `$uri` (không ghi query string hay User-Agent). *(Lưu ý trung thực: cấu hình Docker/Nginx đã qua kiểm tra tĩnh nhưng chưa chạy live do môi trường thử nghiệm không cài Docker CLI; quá trình chạy lab sử dụng Uvicorn HTTPS trực tiếp với CA tự ký 30 ngày tại `%ProgramData%\\OpenGuardKidsProjectLab`.)*")

    doc.add_heading(2, "4.2. Phân hệ Agent Windows, Lõi chính sách và Lọc DNS (OGK-Agent — TV2)")
    doc.add_paragraph(
        "Phân hệ `agent/` chia làm năm gói chuyên biệt: `agent/core` (lõi nghiệp vụ Python thuần), `agent/sync` (hàng đợi bền vững và luồng mạng), `agent/net` (HTTPS TLS pinning & WebSocket notify), `agent/dns` (lõi DNS proxy & bảng phân loại 215 miền), và `agent/windows` (Windows Service Session 0, giám sát WTS, Named Pipe, thực thi tiến trình và vòng đời DNS adapter).",
        first_line_indent=360,
    )

    doc.add_heading(3, "4.2.1. Lõi chính sách, bộ đếm sử dụng và cơ chế ân hạn (`agent/core`)")
    doc.add_bullet("**Tách biệt đồng hồ (`agent/core/clock.py`):** `SystemClock` cung cấp cả `now_utc()` (wall-clock cho lịch/ngày) và `monotonic()` (đo thời lượng kháng chỉnh giờ). `FakeClock` cho phép mô phỏng chính xác từng giây (quota 180s → hết hạn ở giây 180 → hết ân hạn ở giây 240 trong `agent/core/simulator.py`) mà không cần `sleep` thật khi chạy unit test.")
    doc.add_bullet("**Bộ đếm `UsageCounter` (`agent/core/counter.py`):** Lưu checkpoint xuống `usage.sqlite` mỗi ~5 giây, tự tách khoảng sử dụng tại ranh giới nửa đêm theo múi giờ trẻ, chỉ cộng khi mẫu telemetry tươi (≤ 30s), đúng `child_sid`, phiên hoạt động, không khóa, không ngủ và thời gian rảnh dưới ngưỡng 300s. Khi đổi cửa sổ ứng dụng giữa hai mẫu, chỉ cộng tổng thời lượng máy mà không gán sai toàn bộ khoảng cho một ứng dụng.")
    doc.add_bullet("**`GraceController` (`agent/core/enforcement.py`):** Khi trạng thái chuyển từ cho phép sang bị chặn do hết hạn mức ngày hoặc hết khung giờ lịch, bộ điều khiển cấp đúng **60 giây ân hạn** đo bằng `monotonic()` để trẻ kịp lưu bài làm; `MANUAL_LOCK` và `APP_BLOCKED` không hưởng ân hạn.")

    doc.add_heading(3, "4.2.2. Dịch vụ Windows Session 0, WTS Helper và Kiểm soát tiến trình (`agent/windows`)")
    doc.add_bullet("**Windows Service `OpenGuardKidsB05` (`runtime.py`):** Kiểm tra nghiêm ngặt khi khởi động phải chạy dưới SID `S-1-5-18` (LocalSystem) tại Session 0; bật các đặc quyền cần thiết để tìm đúng phiên tương tác của `child_sid` qua WTS (từ chối nếu tài khoản Child thuộc nhóm `Administrators` `S-1-5-32-544`) và khởi chạy tiến trình Helper bằng `CreateProcessAsUser` với môi trường đã lọc sạch biến nhạy cảm `OGK_*` / `PYTHON*`.")
    doc.add_bullet("**Khắc phục lỗi nhận diện khóa màn hình bằng `WTSINFOEX` (`wts.py`):** Trong thực nghiệm Windows 11 VM ngày 06–07/12, API desktop truyền thống đôi khi vẫn trả về `Default` khi màn hình đã khóa (`Win+L`). Nhóm bổ sung lời gọi trực tiếp `WTSQuerySessionInformation` (InfoClass 25 — `WTSINFOEX`) qua `ctypes` để đọc chính xác cờ `SessionFlags` (locked/unlocked) trước khi gửi ACK cho lệnh `LOCK_SESSION`.")
    doc.add_bullet("**Tách luồng lệnh khẩn và rào chắn xóa dữ liệu (`coordinator.py`, `sync/worker.py`):** Tách riêng luồng nhận lệnh/ACK khỏi luồng upload sự kiện và heartbeat, kết hợp `enforcement_wake` event để đánh thức vòng lặp thực thi ngay lập tức — giúp kéo độ trễ lệnh khẩn xuống dưới 5 giây (max `3,251 s`). Khi nhận lệnh `DELETE_ALL_DATA`, sử dụng *quiescence barrier* buộc luồng dữ liệu dừng ghi trước khi xóa bảng cục bộ và xóa `credentials.dpapi`.")
    doc.add_bullet("**Kiểm soát ứng dụng theo tên & SHA-256 (`process_rules.py`, `process_executor.py`):** Khi kiểm tra tiến trình trong phiên Child, `WindowsProcessExecutor` giữ handle tiến trình, đối chiếu lại `SID`, `SessionId` và `CreationTime` trước khi gọi `TerminateProcess` nhằm tránh lỗi PID reuse, loại trừ toàn bộ tiến trình hệ thống trong `%SystemRoot%` và tiến trình `helper_pid`. Nhờ `ProcessHashCache` tính mã băm SHA-256 của tệp thực thi, việc trẻ đổi tên `OGKDemo.exe` sang tên khác vẫn bị nhận diện và chặn chính xác.")

    doc.add_heading(3, "4.2.3. Bộ lọc DNS Proxy cục bộ và cải tiến lọc theo phiên Child (`agent/dns`, `dns_lifecycle.py`)")
    doc.add_paragraph(
        "Loopback DNS Proxy được đóng gói cùng Windows Service, lắng nghe song song IPv4 (`127.0.0.1:53`) và IPv6 (`[::1]:53`) trên cả UDP và TCP với `SO_EXCLUSIVEADDRUSE`. Mọi thay đổi DNS trên card mạng đều thực hiện theo giao dịch an toàn: kiểm tra cổng 53 trống → sao lưu DHCP/Static gốc theo GUID vào `dns-backups/` → khởi động listener & kiểm tra sức khỏe → áp đặt DNS loopback; khi dừng dịch vụ, crash hay gỡ cài đặt, `DNSLifecycle.recover()` tự động khôi phục cấu hình gốc. Đặc biệt, bản cải tiến ngày 14–15/12 bật mặc định **`child_session_only = True`** để khi phụ huynh dùng máy trên tài khoản Parent, proxy chuyển tiếp thẳng lên upstream mà không chặn nhầm phụ huynh, đồng thời tự động gọi `ipconfig /flushdns` mỗi khi chuyển phiên `Parent ↔ Child`.",
        first_line_indent=360,
    )

    doc.add_image(
        diagrams_dir / "fig4_1_dns_flow.png",
        "Hình 4.1 — Sơ đồ luồng gói tin DNS chi tiết qua OGK Loopback DNS Proxy (chi tiết phân tích xem Phụ lục M1).",
        max_width_in=6.4,
        max_height_in=4.3,
    )

    doc.add_heading(2, "4.3. Phân hệ Bảng điều khiển Web và Ứng dụng Khay hệ thống (TV3)")
    doc.add_bullet("**Web Dashboard (`dashboard/`):** Phát triển bằng **React 19 + TypeScript 5.7 + Vite 6** (bundle gọn ~323 kB) với 8 trang chức năng đầy đủ: *Đăng nhập*, *Tổng quan*, *Trẻ & Thiết bị*, *Ứng dụng & Khung giờ 7×48* (ma trận 336 ô độ phân giải 30 phút, kiểm tra chống trùng/qua nửa đêm), *Lọc web* (6 nhóm, 215 miền, khóa cứng NT6, cảnh báo minh bạch giới hạn DNS/DoH), *Yêu cầu từ con*, *Điều khiển từ xa* (phân biệt rõ 5 trạng thái `queued/delivered/executed/failed/expired`), *Báo cáo & Audit* (hỗ trợ `child-view` chỉ đọc và xóa dữ liệu 2 bước) và *Hồ sơ & Minh bạch*. Giao diện hỗ trợ đầy đủ màn hình điện thoại di động (`390×844`) và điều hướng bàn phím (`Tab`).")
    doc.add_bullet("**Chế độ Demo và Chế độ API thật (`dashboard/src/api/client.ts`):** Tách biệt hai adapter dùng chung interface `OgkClient`: `DemoOgkClient` (cho phép giảng viên kiểm thử nhanh toàn bộ nghiệp vụ không cần cài server) và `HttpOgkClient` đồng bộ chặt chẽ với FastAPI thật (tự quản lý cookie + `X-CSRF-Token`, chuẩn hóa payload policy tuân thủ `additionalProperties: false`, tính ngày/tuần theo `child.timezone`).")
    doc.add_bullet("**Ứng dụng Khay hệ thống PySide6 (`agent/tray/`):** Giao tiếp với Service qua luồng nền `QThread` (không làm treo giao diện Qt), hỗ trợ Windows Named Pipe và POSIX socket. Thực thi nguyên tắc NT1 bằng `ensure_tray_available()` (fail-stop nếu không hiện được icon), phân biệt rõ trạng thái `online` / `degraded` / `offline` (theo ADR-0001), phát thông báo không chặn ở mốc còn 10/5/1 phút và ân hạn 60 giây, hiển thị giải thích NT4 kèm tên người đặt luật, lưu bền vững yêu cầu của trẻ khi offline qua SQLite (`OfflineRequestStore`) và yêu cầu xác thực phụ huynh khi muốn thoát.")

    # =========================================================================
    # CHƯƠNG 5
    # =========================================================================
    doc.add_heading(1, "CHƯƠNG 5. BẢO MẬT, QUYỀN RIÊNG TƯ VÀ MÔ HÌNH MỐI ĐE DỌA", page_break_before=True)

    doc.add_heading(2, "5.1. Kiến trúc phòng thủ chiều sâu (Defense in Depth — F5)")
    doc.add_table(
        ["Hạng mục F5", "Yêu cầu tối thiểu của đề bài", "Cơ chế đã hiện thực & bằng chứng kiểm chứng"],
        [
            ["Xác thực phụ huynh", "Argon2id/scrypt; mật khẩu ≥ 10 ký tự; khóa 15p sau 5 lần sai; rate limit IP.", "Argon2id qua `argon2-cffi`; tối thiểu 10 ký tự; bảng `login_attempts` khóa 15 phút theo cặp `(email, IP)`; thông báo lỗi chung chống dò email. Đã pass unit/API & Playwright T01."],
            ["Phiên làm việc & CSRF", "Cookie HttpOnly, Secure, SameSite=Lax; hạn 12 giờ; logout server-side; chống CSRF mọi API ghi.", "Bảng `auth_sessions` lưu phiên server-side hạn 12h và `csrf_token_hash`; mọi mutation kiểm tra khớp header `X-CSRF-Token`; logout đánh dấu `revoked_at`. Đã pass backend + Live FastAPI E2E."],
            ["Kênh truyền & Pinning", "TLS 1.2+ (CA tự ký trong lab); agent ghim chứng chỉ và từ chối khi sai.", "`agent/net/https.py` chỉ chấp nhận `https://`, yêu cầu TLS 1.2+, xác minh CA + hostname và đối chiếu leaf **SPKI SHA-256** (hỗ trợ active + backup pin); fail-closed nếu sai pin/CA/hostname."],
            ["Định danh thiết bị", "Access token 15 phút + refresh token gắn `device_id`; thu hồi khi gỡ thiết bị.", "Access token opaque 15p + refresh token 30 ngày lưu dạng hash SHA-256; mỗi lần refresh thực hiện rotation; phát hiện replay refresh cũ lập tức thu hồi toàn bộ credential. Đã pass `test_enrollment.py`."],
            ["Bảo vệ dữ liệu lưu trữ", "Mã hóa trường nhạy cảm bằng AES-GCM / DPAPI; không hardcode khóa; băm bí mật thiết bị.", "Phía Server dùng biến môi trường cho `OGK_ENROLLMENT_PEPPER` (≥ 32B) và private key Ed25519; phía Agent mã hóa credential thiết bị bằng **Windows DPAPI** (`credentials.dpapi`) trong thư mục `ProgramData` có ACL chỉ `SYSTEM/Administrators`."],
            ["Phân quyền & Chống IDOR", "3 vai trò `parent`, `child-view`, `admin`; kiểm tra ownership ở tầng truy vấn.", "Toàn bộ query lọc `Child.owner_id == user.id` (hoặc `child_id` đúng hồ sơ với `child-view`), trả `404` thống nhất để không lộ ID gia đình khác; đã kiểm chứng bằng test chéo 2 gia đình và Live E2E `child-view`."],
            ["Đặc quyền cục bộ & Chống lạm dụng", "Child không thuộc Administrators; không chế độ ẩn; không hiện icon thì tự dừng.", "`install_agent.ps1` từ chối cài nếu tài khoản Child thuộc nhóm `S-1-5-32-544`; kiểm chứng thực tế trên VM 07/12 Child bị từ chối `sc stop` (mã 5), ghi config (`PermissionError`) và chiếm cổng 53 (`WinError 10013`)."],
        ],
        col_weights=[1.5, 2.5, 4.0],
        font_pt=9.3,
    )

    doc.add_heading(2, "5.2. Tóm tắt Mô hình Mối đe dọa STRIDE (12 mối đe dọa TM01–TM12)")
    doc.add_paragraph(
        "Chi tiết đầy đủ bảng STRIDE và checklist OWASP ASVS được lưu tại `docs/THREATMODEL.md` (vượt yêu cầu tối thiểu 8 mối đe dọa của đề bài, bao gồm đầy đủ hai kịch bản bắt buộc là **chính trẻ là người tấn công** và **sản phẩm bị lạm dụng thành stalkerware**):",
        first_line_indent=360,
    )
    doc.add_table(
        ["ID", "STRIDE", "Mối đe dọa cốt lõi & Tác nhân", "Kiểm soát đã triển khai & Trạng thái kiểm chứng"],
        [
            ["TM01", "Spoofing", "Client giả mạo Agent gửi event / poll lệnh cho thiết bị khác.", "Bearer token 15p + refresh rotation + SPKI Pinning + suy `device_id` từ token (đã pass test 2 thiết bị)."],
            ["TM02", "Spoofing / EoP", "**Trẻ (attacker)** giả tiến trình Helper/Tray hoặc khai sai SID trong IPC.", "Named Pipe DACL `LocalSystem + Child SID`, Service xác minh lại PID/SID/Session thực (đã pass live VM B05)."],
            ["TM03", "Tampering", "**Trẻ** sửa tệp policy cache cục bộ để tự nới luật.", "Chữ ký **Ed25519** + ACL `ProgramData` chỉ `SYSTEM/Admin`; sửa 1 byte bị từ chối và giữ bản cũ (đã pass VM)."],
            ["TM04", "Tampering / Replay", "Phát lại lệnh/grant/sự kiện để cộng thêm giờ hoặc đếm đôi.", "UUID cố định, `UNIQUE(device_id, event_id)`, expiry check và `CommandInbox` bền vững (đã pass test lost ACK)."],
            ["TM05", "Repudiation", "Phụ huynh/admin phủ nhận đã thay đổi chính sách.", "`AuditLog` ghi actor, thời điểm, before/after đã redaction; trẻ xem được qua `child-view` (đã pass E2E)."],
            ["TM06", "Info Disclosure", "Tấn công IDOR xem báo cáo trẻ của gia đình khác.", "Ownership enforcement tại tầng truy vấn SQL ở mọi endpoint (đã pass integration test chéo 2 gia đình)."],
            ["TM07", "Info Disclosure", "**Lạm dụng sản phẩm thành stalkerware** theo dõi người lớn.", "Cấm chế độ ẩn (`ensure_tray_available` fail-stop), chỉ thu metadata tối thiểu NT2, minh bạch hai chiều NT5, công bố rõ phạm vi sử dụng hợp pháp."],
            ["TM08", "DoS", "**Trẻ** tắt Tray/Service hoặc bơm rác làm đầy hàng đợi.", "SCM Recovery Options (khôi phục `52,363 s`), `RestartBudget` backoff, giới hạn IPC 4.096B & batch ≤ 100."],
            ["TM09", "EoP", "**Trẻ (Standard User)** dừng Service, sửa DNS hoặc phá cấu hình.", "DACL Service (mã lỗi 5), ACL `ProgramData` (`PermissionError`), `SO_EXCLUSIVEADDRUSE` (mã `10013`) — đã xác minh 07/12."],
            ["TM10", "Spoofing / Tampering", "Tấn công MITM trên mạng LAN nhằm sửa chính sách hoặc đánh cắp token.", "TLS 1.2+ bắt buộc + SPKI Pinning fail-closed + Ed25519 (đã pass test CA/pin mismatch; Nginx live chưa chạy Docker)."],
            ["TM11", "Bypass", "**Trẻ** vượt lọc web bằng DNS thủ công, DoH, DoT, VPN, IP trực tiếp, Safe Mode, USB.", "Catalog chặn 5 endpoint DoH, SafeSearch đệ quy, phân tách rõ giới hạn user-mode và kết quả 9 probe thực tế ở Phụ lục M3."],
            ["TM12", "Safety (NT6)", "Cấu hình sai chặn nhầm cổng trường học hoặc Tổng đài 111.", "Protected Allowlist khóa cứng ưu tiên số 1, đạt **0 dương tính giả** trên 20 tên miền giáo dục & live test `tongdai111.vn`."],
        ],
        col_weights=[0.7, 1.2, 2.5, 3.6],
        font_pt=9.0,
    )

    doc.add_heading(2, "5.3. Quyền riêng tư và tối thiểu dữ liệu (`docs/PRIVACY.md`)")
    doc.add_paragraph(
        "Mọi trường dữ liệu được lưu trữ đều có mục đích rõ ràng, nơi lưu xác định, thời hạn lưu tối đa **90 ngày** (tự động xóa bằng tác vụ retention) và phạm vi người được xem tương xứng. Phiên bản giải thích ngắn gọn bằng ngôn ngữ học sinh tiểu học được tích hợp trực tiếp trong `docs/PRIVACY.md`, trên màn hình Tray (*“Phần mềm này làm gì?”*) và trên trang `ProfilesTransparencyPage` của Dashboard để đảm bảo trẻ hiểu rõ công cụ chỉ ghi nhận tên ứng dụng/nhóm trang web và thời lượng — tuyệt đối không đọc bài tập, tin nhắn hay chụp màn hình.",
        first_line_indent=360,
    )

    # =========================================================================
    # CHƯƠNG 6
    # =========================================================================
    doc.add_heading(1, "CHƯƠNG 6. KIỂM THỬ HỆ THỐNG, NGHIỆM THU THỰC TẾ VÀ PHỤ LỤC M1–M6", page_break_before=True)

    doc.add_heading(2, "6.1. Tổng hợp kết quả kiểm thử tự động qua các mốc phát triển")
    doc.add_paragraph(
        "Hệ thống duy trì bộ kiểm thử tự động quy mô lớn (vượt xa yêu cầu tối thiểu 15 unit test và 5 kịch bản tích hợp của đề bài), được chạy hồi quy liên tục sau mỗi đợt tích hợp từ mốc 03/12/2026 (168 Python tests) → 08/12 (278 tests) → 14–17/12 (282 → 311 tests) đến mốc **24/12/2026 trên nhánh `khoa`**:",
        first_line_indent=360,
    )
    doc.add_table(
        ["Bộ kiểm thử", "Lệnh chạy tiêu chuẩn", "Kết quả mới nhất (24/12/2026)", "Phạm vi kiểm chứng chính"],
        [
            ["Kiểm tra cấu trúc & liên kết", "`python scripts/check_structure.py`", "**PASS** (exit 0)", "15 thư mục bắt buộc, 6 tài liệu cốt lõi, 9 ảnh tham chiếu và toàn bộ liên kết Markdown nội bộ (kiểm chứng lại 27/12/2026: PASS)."],
            ["Backend + Agent + DNS + Tray (Python)", "`pytest server/tests agent/tests -q`", "**320 / 320 passed** (93 server + 227 agent)", "Auth/CSRF/IDOR, Enrollment/Auto Policy v1, Ed25519 Policy, Counter/Clock/Grace, Outbox/Dedup/Replay, Command/WSS, Retention/Delete-all, DNS/SafeSearch/`child_session_only`, TLS Pinning, Tray/IPC, công cụ lab & 13 test hồi quy BUG-01..BUG-13."],
            ["Dashboard Unit & TypeScript & Build", "`npm --prefix dashboard test && npm run typecheck && npm run build`", "**22 / 22 passed** · 0 lỗi TS · Bundle `330,54 kB`", "Validation khung giờ 7×48, danh mục 215 tên miền + NT6, `DemoOgkClient`, `HttpOgkClient`, mốc múi giờ `Asia/Ho_Chi_Minh` và `regressions.test.ts`."],
            ["Playwright E2E — Demo Mode (Firefox)", "`npx playwright test --reporter=list`", "**24 / 24 passed** (0 skipped)", "Toàn bộ luồng T01–T16: Login, Pairing, Schedule 7×48 & 409 Conflict, Requests atomic, Commands ACK, Web Filter/NT6, Child-view, Delete-all, Network recovery, Mobile `390×844`, Keyboard `Tab`."],
            ["Playwright E2E — Live FastAPI API", "`VITE_API_MODE=api npx playwright test 08-live-api.spec.ts`", "**1 / 1 passed** (`4,4 s`)", "Firefox thật ↔ Vite proxy ↔ FastAPI thật + SQLite + Alembic + Ed25519 + CSRF cho cả `parent` và `child-view`."],
            ["Chạy thử Live toàn hệ thống & DNS Proxy", "10 nhóm tính năng live (22/12) + Live DNS 3/3 pha (14/12)", "**10 / 10 nhóm PASS** · **3 / 3 pha DNS PASS**", "FastAPI thật + Agent Sync/Policy/Enforcement + Local UDP DNS Proxy + SafeSearch/NT6 + Xin thêm giờ khi hết giờ + Remote Lock/Unlock + Delete-all lặp lại + PySide6 Tray UI."],
            ["Công cụ đo M1–M6 (`ogk_lab_observer.py`)", "Unit test 4 subcommand (27/12)", "**PASS 100%** (0 lỗi)", "Kiểm chứng `watch`, `snapshot` (kể cả `Empty backlog`), `verify` (pending/missing/duplicate/pass) và `stats` (p50/p95 rank #29)."],
        ],
        col_weights=[1.7, 2.2, 1.5, 2.6],
        font_pt=9.0,
    )

    doc.add_heading(2, "6.2. Nghiệm thu thực tế trên Windows 11 x64 và các đợt vá lỗi tích hợp (14–22/12)")
    doc.add_paragraph(
        "Trong các đợt kiểm thử toàn hệ thống ngày **14–22/12/2026** trên máy Windows 11 x64 thật (2 tài khoản local `Parent` Admin và `Child` Standard), hệ thống đã đóng gói `OpenGuardKids.exe`, chạy Backend HTTPS (`127.0.0.1:8443`), Dashboard API thật, Windows Service Session 0, ghép mã 8 ký tự một lần, áp dụng Policy ký số Ed25519, đo thời gian sử dụng thật (**526 giây** / **515 bản ghi** `usage_intervals`) và vượt qua **10/10 nhóm tính năng chạy thử live**.",
        first_line_indent=360,
    )
    doc.add_paragraph(
        "Hai đợt rà soát thực tế (14–17/12 của TV2 và 22/12 của TV3 — xem `docs/evidence/E2E-fixes-2026-12-15.md` và `TV3-progress-and-bugfix-report-2026-12-22.md`) đã phát hiện và khắc phục triệt để các lỗi tích hợp trọng yếu:",
        first_line_indent=360,
    )
    doc.add_table(
        ["Đợt / Nhóm lỗi", "Phụ trách", "Vấn đề phát hiện khi chạy thật", "Giải pháp đã khắc phục trong mã nguồn"],
        [
            ["14–15/12\nMúi giờ & Quyền `child-view`", "TV3 + TV1 + TV2", "Lệch ngày UTC vs `Asia/Ho_Chi_Minh` khung 00:00–07:00 VN; `GET /devices` thiếu 4 trường phiên bản/SID/khóa; `child-view` không đọc được policy & requests (`BUG-01`, `BUG-02`).", "Chuẩn hóa `_local_date_for_child` và `getLocalDateIso` theo `child.timezone`; bổ sung 4 trường ở `devices.py`; mở quyền chỉ đọc `GET` policy & lọc requests theo `user.child_id`."],
            ["14–15/12\nLọc DNS theo phiên & Hợp đồng", "TV2 + TV3", "Bật DNS chặn nhầm luôn tài khoản Parent; `category_rules[].domains` rỗng làm Agent từ chối policy; `sourceNote` catalog lỗi mã hóa `?`; Top app gom vào `Unattributed`.", "Bật `child_session_only = True` + tự động `ipconfig /flushdns` khi đổi phiên; điền domain từ catalog khi lưu; sửa UTF-8 `domain_catalog.json`; hỗ trợ báo cáo basename `.exe` thực."],
            ["15–17/12\nTriển khai & WebSocket", "TV2 + TV1", "WebSocket đóng-mở mỗi 15s (ngắn hơn ping 20s Uvicorn); thiết bị mới gặp `404 POLICY_NOT_FOUND`; thiếu API tạo/sửa hồ sơ trẻ; Docker/FastAPI chưa phục vụ static Dashboard.", "Tăng timeout đọc WebSocket lên 60s; tự động sinh Policy v1 ký số ngay khi enroll; bổ sung `POST/PATCH /children`; tích hợp phục vụ `dashboard/dist` cùng origin."],
            ["22/12 (`BUG-03`)\nDuyệt xin thêm giờ", "TV3", "Kiểm tra `quota - used - grants >= duration` khiến phụ huynh **không thể duyệt xin thêm giờ khi trẻ đã hết giờ** (`409 QUOTA_EXCEEDED`).", "Chuyển sang áp trần tổng thời gian gia hạn hợp lý trong ngày, cho phép phụ huynh phê duyệt thêm giờ ngay cả khi trẻ đã chạm ngưỡng 0 phút."],
            ["22/12 (`BUG-05`–`BUG-13`)\nTelemetry, Audit & UI", "TV3", "`DNSProxy` ghi `domain.blocked` từ luồng worker chạm kết nối SQLite luồng chính gây `ProgrammingError`; thiếu `before_json` trong audit log; hàng đợi request tắc khi gặp `400/422`; nhiều lỗi nhỏ trên WebFilter/Schedule/Delete-all UI.", "Dùng kết nối `EventOutbox` riêng theo luồng kèm `_event_lock` (`coordinator.py`); ghi đầy đủ `before_json`; hoàn thiện UX xóa rule/lịch hạn chế/trạng thái xóa và thêm `regressions.test.ts`."],
            ["22/12 (`84daf29`)\nAuto-DNS & DoH hoàn nguyên", "TV3", "Máy nhiều card mạng khó chọn đúng adapter chính; trình duyệt Chrome/Edge bật sẵn Secure DNS (DoH) bỏ qua proxy cục bộ.", "Thêm `-PreferPrimary` trong `detect_dns.ps1` và `-DisableBrowserDoh` trong `install_agent.ps1` / `quick_install_agent.ps1` (sao lưu `doh-policy-backup.json` và khôi phục hoàn nguyên khi gỡ)."],
        ],
        col_weights=[1.2, 0.9, 2.9, 3.0],
        font_pt=8.9,
    )

    doc.add_heading(2, "6.3. Tóm lược kết quả Phụ lục kỹ thuật mạng (M1–M6)")
    doc.add_paragraph(
        "Toàn bộ phân tích sâu, sơ đồ gói tin, bảng so sánh 4 phương án, dữ liệu thô 30 mẫu và biên bản đo chịu lỗi/đồng bộ giờ được trình bày đầy đủ trong phụ lục nộp kèm **`docs/BaoCaoKyThuatMang.pdf`** (10 trang). Dưới đây là các kết quả định lượng nổi bật đã được xác minh trên Windows 11 VM (07/12/2026, binary SHA-256 `14bb0f3...`) và máy thật (14–15/12/2026):",
        first_line_indent=360,
    )
    doc.add_bullet("**M1 (Luồng gói tin DNS & SafeSearch):** Hoàn thiện sơ đồ đầy đủ UDP/TCP, IPv4/IPv6, LRU cache 512 mục, timeout `SERVFAIL`, cơ chế `child_session_only` và phản hồi đệ quy `CNAME + A/AAAA` khắc phục lỗi trình duyệt Edge báo `NXDOMAIN`. Ảnh chụp thực tế SafeSearch trình duyệt Edge (Hình 6.1) xác nhận `Filtering on` có khóa.")
    doc.add_bullet("**M2 (So sánh 4 phương án chặn):** Hoàn thiện bảng so sánh `hosts`, `DNS proxy cục bộ`, `HTTP(S) proxy` và `WFP` theo 5 tiêu chí; bảo vệ lựa chọn DNS proxy dựa trên nguyên tắc minh bạch không giải mã HTTPS (NT2), hỗ trợ wildcard/SafeSearch/lọc theo phiên và chi phí phù hợp đồ án 6 tuần.")
    doc.add_bullet("**M3 (Phân tích đường vòng):** 9 phép thử thực tế chứng minh ranh giới quyền Windows hoạt động đúng (Child không thể `sc stop` — mã 5, không ghi được config — `PermissionError`, không chiếm được cổng 53 — `WinError 10013`, kill Helper được phục hồi ≤ 40s), đồng thời ghi nhận trung thực 4 đường vòng tầng DNS user-mode có thể đi qua (UDP DNS trực tiếp, DoH, DoT, IP trực tiếp) và đề xuất biện pháp giảm thiểu.")
    doc.add_bullet("**M4 (Đo hiệu năng — ≥ 30 mẫu/phép đo):** Độ trễ áp dụng chính sách từ Parent HTTPS API đạt **Mean `3,194 s`**, **p50 `3,037 s`**, **p95 `4,111 s`**, **Max `4,605 s`** (đạt sâu dưới ngưỡng `≤ 60 s`); độ trễ lệnh khẩn ACK đạt **Mean `1,309 s`**, **p50 `1,185 s`**, **p95 `2,274 s`**, **Max `3,251 s`** và lệnh khóa thật `LOCK_SESSION` đạt **`3,620 s`** (đạt ngưỡng `< 5 s`). RAM Service+Helper ổn định ở mức **`118,82–119,49 MiB`** (Working Set). Độ trễ DNS `p50` là `1,939 ms` (upstream trực tiếp) so với `6,740 ms` (qua proxy SafeSearch).")
    doc.add_bullet("**M5 & M6 (Chịu lỗi & Đồng bộ giờ):** Khi Service bị kết thúc đột ngột, Windows SCM khôi phục dịch vụ và helper sau **`52,363 giây`** mà không làm giảm thời lượng đã đếm. Khi lùi đồng hồ hệ thống về trước **3 giờ**, `ServerTimeGuard` giữ nguyên hạn mức không tăng và phát sự kiện `CLOCK_SUSPECT`.")

    if SAFESEARCH_PNG.is_file():
        doc.add_image(
            SAFESEARCH_PNG,
            "Hình 6.1 — Bằng chứng thực nghiệm cưỡng chế Google SafeSearch (Filtering on có khóa) trên Microsoft Edge ngày 07/12/2026.",
            max_width_in=5.6,
            max_height_in=3.4,
        )

    doc.add_heading(2, "6.4. Báo cáo trung thực các giới hạn hiện tại và hạng mục còn mở")
    doc.add_paragraph(
        "Tuân thủ nguyên tắc trung thực học thuật của môn học (ca chưa chạy ghi rõ “chưa chạy”, không ngụy tạo số đo), nhóm ghi nhận đầy đủ các hạng mục thực nghiệm bổ sung và điểm cải tiến UX còn mở tại thời điểm 27/12/2026:",
        first_line_indent=360,
    )
    doc.add_table(
        ["Nhóm hạng mục", "Trạng thái thực tế", "Kế hoạch hoàn tất & công cụ đã chuẩn bị"],
        [
            ["M1 — Ảnh bắt gói Wireshark loopback & `.pcapng`", "Chưa chụp gói Wireshark (mới có 42 DNS tests + live DNS 3/3 pha + ảnh SafeSearch Edge)", "Thực hiện theo mục M1 trong `docs/guides/HuongDanThucNghiemM1-M6.md` (~15–30 phút), lưu 4 tệp vào `docs/evidence/M1/` và chạy `scripts/export_m1_m6_pdf.py`."],
            ["M3 — Thử đổi DNS adapter GUI (Child) & VPN lab", "Đã có 9 probe 07/12; chưa chụp hộp thoại UAC đổi DNS GUI và chưa có VPN lab cấp phép", "Chạy ca kiểm tra quyền GUI dưới tài khoản Child để đủ ≥ 7 nhóm kỹ thuật chạy thực tế độc lập; Safe Mode/USB boot giữ nguyên diện chấp nhận rủi ro."],
            ["M4 — 30 mẫu từ nút Lưu trên Dashboard → Agent", "Đã có 30 mẫu từ API (07/12); chưa đo kèm thời gian giao diện nút Lưu trên bản build mới", "Chạy `scripts/ogk_lab_observer.py watch` + `stats` (~20–40 phút), không trộn số với bản build 07/12."],
            ["M5 — Hai lượt outage (API dừng + verify UUID & Mất mạng)", "Campaign 08/12 thất bại trên VM 1 vCPU (`Missing service telemetry` do trôi clock VM)", "Chạy riêng 2 lượt bằng `ogk_lab_observer.py snapshot` & `verify` trên máy Windows ≥ 2 core ổn định."],
            ["M6 & F1 — Phép đo liên tục 1 giờ (≤ ±30 s/giờ) & Sleep S3", "Chưa hoàn tất lượt 3.600s liên tục (VM 1 vCPU bị trôi UTC/QPC tới 5,3s/phút); S3 chưa đo phần cứng thật", "Chạy `ogk_lab_observer.py watch` đủ 60 phút trên máy Windows thật, đối chiếu đồng hồ bấm tay độc lập."],
            ["Video Demo (`demo/video.mp4`) & Docker/Nginx Live", "Đã có kịch bản chi tiết 7 phân cảnh (`demo/README.md`) và cấu hình `deploy/`; chưa quay video cuối & chưa chạy Docker CLI live", "Quay video tiếng Việt 5–7 phút trên hệ thống thật và kiểm chứng `docker compose up` trên máy có Docker Engine."],
            ["Unattended Reboot & Ảnh kết quả test", "Windows `/r` trên VM 1 vCPU bị kẹt trước sign-in (cold start autostart đạt); chưa đính kèm ảnh chụp màn hình chạy test", "Chạy kiểm chứng khởi động lại trên Windows cấu hình chuẩn và chụp ảnh kết quả chạy `pytest`/`vitest`/`playwright` đưa vào gói nộp."],
        ],
        col_weights=[2.1, 2.7, 3.2],
        font_pt=9.1,
    )

    # =========================================================================
    # CHƯƠNG 7
    # =========================================================================
    doc.add_heading(1, "CHƯƠNG 7. PHÂN CÔNG NHIỆM VỤ, ĐÁNH GIÁ ĐÓNG GÓP VÀ KHAI BÁO AI", page_break_before=True)

    doc.add_heading(2, "7.1. Phân công chi tiết và tự đánh giá tỷ lệ đóng góp của 3 thành viên")
    doc.add_paragraph(
        "Dự án được tổ chức cho nhóm **03 sinh viên** theo kế hoạch nội bộ **5 tuần** (26/10/2026 – 29/11/2026, sớm hơn 1 tuần so với khung môn học 6 tuần nhằm dành thời gian kiểm thử tích hợp và đo đạc thực nghiệm trong tháng 12/2026), tổng quỹ thời gian kế hoạch **408 giờ** (136 giờ/người). Cả ba thành viên cùng chịu trách nhiệm review chéo hợp đồng tích hợp (`contracts/`) và bảo vệ kiến trúc tổng thể trước hội đồng.",
        first_line_indent=360,
    )
    doc.add_table(
        ["Thành viên (Điền Họ tên & MSSV)", "Vai trò & Hạng mục đảm nhận", "Đầu ra kiểm chứng chính trong repository", "Giờ kế hoạch", "Tỷ lệ đóng góp"],
        [
            [
                "**TV1 — Huy Anh**\nMSSV: .......................",
                "**Backend, Bảo mật API, DNS Resolver & Triển khai (A01–A12)**\n• Đặc tả SRS, ERD, API v1, 8 JSON Schemas\n• SQLite WAL + 5 Alembic migrations + Online Backup/Restore\n• Auth Argon2id/CSRF/IDOR, Enrollment HMAC, Ed25519 Policy\n• Event Dedup/ACK, Requests/Grants, Commands + WebSocket\n• Reports/Audit/Retention 90 ngày/Delete-all\n• Lõi DNS Proxy A10, TLS Pinning, Docker/Nginx, M1/M2",
                "`server/`, `contracts/`, `deploy/`, `agent/dns/`, `agent/net/`, `docs/design/SRS.md`, `ERD.md`, `API.md`, `POLICY_RULES.md`, `docs/evidence/A12-backend-review.md`",
                "136 giờ\n(110h task + 26h review)",
                "**33,3%**",
            ],
            [
                "**TV2 — Khiêm**\nMSSV: .......................",
                "**Agent Core, Windows Service, Sync & DNS Adapter (B01–B10)**\n• Windows technical spikes (Session 0, WTS, IPC ACL, DNS backup)\n• Lõi Pure Python: Clock, Policy Engine, Counter, Grace, Simulator\n• Hàng đợi bền vững: EventOutbox, SignedPolicyCache, CommandInbox\n• Windows Service `OpenGuardKidsB05`, WTSINFOEX, Process SHA-256\n• DNS Adapter transaction, cải tiến `child_session_only`, PyInstaller\n• Nghiệm thu VM, 30 mẫu M4, 9 probe M3, chẩn đoán clock, DEPLOYMENT.md",
                "`agent/core/`, `agent/sync/`, `agent/windows/`, `agent/spikes/`, `docs/adr/`, `scripts/tv2_*.py`, `scripts/apply_dns_update.ps1`, `docs/evidence/B01*, B05*, TV2-*`",
                "136 giờ\n(108h task + 28h review)",
                "**33,3%**",
            ],
            [
                "**TV3 — Khoa**\nMSSV: .......................",
                "**Web Dashboard, Tray PySide6, E2E & Tài liệu bàn giao (C01–C10)**\n• UI/UX Test Plan (T01–T23), ánh xạ 9 prototype & NT1–NT6\n• React 19 + TS + Vite Dashboard (8 màn hình, mobile `390×844`)\n• Đồng bộ `HttpOgkClient` với FastAPI thật + `DemoOgkClient`\n• PySide6 Tray (`QThread` Named Pipe, SQLite offline queue, NT1/NT4)\n• 15 Vitest + 18 Tray tests + 22 Demo E2E + Live FastAPI E2E\n• Báo cáo chính, Phụ lục M1–M6, PRIVACY/THREATMODEL/AI_USAGE, kịch bản demo",
                "`dashboard/`, `agent/tray/`, `agent/tests/test_tray_state.py`, `dashboard/e2e/`, `docs/guides/UI_UX_TEST_PLAN.md`, `docs/BaoCao.docx`, `docs/BaoCaoKyThuatMang.pdf`, `demo/README.md`, `docs/evidence/C01–C09`",
                "136 giờ\n(108h task + 28h review)",
                "**33,3%**",
            ],
            [
                "**Tổng cộng cả nhóm**",
                "32 đầu việc cốt lõi (A01–A12, B01–B10, C01–C10) + kiểm thử tích hợp & hoàn thiện báo cáo",
                "Toàn bộ repository OpenGuard Kids & bộ tài liệu nộp bài",
                "**408 giờ**",
                "**100,0%**",
            ],
        ],
        col_weights=[1.6, 3.0, 1.9, 0.8, 0.7],
        font_pt=8.9,
    )

    doc.add_heading(2, "7.2. Lộ trình thực hiện theo 5 tuần và giai đoạn kiểm chứng tháng 12")
    doc.add_table(
        ["Giai đoạn", "Thời gian", "Kết quả bàn giao chính đạt được"],
        [
            ["Tuần 1", "26/10 – 01/11/2026", "Chốt khung thư mục, SRS/ERD/API/8 JSON Schemas (A01), nền tảng SQLite WAL + Alembic (A02), 4 spike Windows (B01), lõi model/clock Python thuần (B02), UI/UX Test Plan và khung React/Vite (C01–C02)."],
            ["Tuần 2–3", "02/11 – 26/11/2026", "Đồng bộ đề bài chính thức 05/11; hoàn tất Auth/CSRF/IDOR (A03), Enrollment/Rotation (A04), Signed Policy Ed25519 (A05), Heartbeat/Outbox (A06), Requests/Commands/WSS (A07–A08), Policy Engine/Counter/Grace (B03–B04) và 8 trang Dashboard + Tray PySide6 (C03–C08)."],
            ["Tuần 4–5", "27/11 – 03/12/2026", "Hoàn tất Reports/Retention/Delete-all (A09), DNS Proxy + 215 domains + SafeSearch (A10), TLS Pinning + Docker/Nginx + Security Review (A11–A12), đồng bộ `HttpOgkClient` + sửa 100% Playwright E2E (22 Demo + Live FastAPI), đạt 168 Python tests."],
            ["Nghiệm thu VM", "06/12 – 11/12/2026", "Dựng Windows 11 VM 2 tài khoản (`ogklab`/`Child`), hoàn thiện Windows Service Session 0 + WTSINFOEX + DNS Adapter + PyInstaller (B05–B10); chốt 30 mẫu M4, 9 probe M3, kill recovery `52,363 s`, lùi giờ 3h, Edge SafeSearch; đạt 278 Python tests và biên soạn runbook `DEPLOYMENT.md`."],
            ["Kiểm thử máy thật & Hoàn thiện báo cáo", "14/12 – 27/12/2026", "Chạy end-to-end trên máy Windows 11 x64 thật, vá các lỗi tích hợp 15/12 & 13 lỗi `BUG-01..BUG-13` (22/12), bổ sung Auto-DNS `-PreferPrimary` và chính sách tắt DoH Chrome/Edge có hoàn nguyên, đạt **320 Python tests + 22 Vitest + 24 Playwright E2E + 10/10 live PASS**; bổ sung `ogk_lab_observer.py` và hoàn thiện `BaoCao.docx` + `BaoCaoKyThuatMang.pdf`."],
        ],
        col_weights=[1.3, 1.5, 5.2],
        font_pt=9.3,
    )

    doc.add_heading(2, "7.3. Tóm tắt khai báo sử dụng công cụ AI (`docs/AI_USAGE.md`)")
    doc.add_paragraph(
        "Nhóm tuân thủ nghiêm ngặt quy tắc minh bạch học thuật: mọi phiên làm việc có hỗ trợ từ công cụ AI (OpenAI Codex, Google Antigravity) đều được ghi nhận đầy đủ theo ngày, phần việc/tệp liên quan, người phụ trách đọc kiểm và bằng chứng kiểm thử chạy thật trong `docs/AI_USAGE.md`. Nhóm tuyệt đối không đưa mật khẩu, khóa riêng, token hay dữ liệu cá nhân vào công cụ AI và không bao giờ sử dụng nội dung do AI tạo ra làm bằng chứng thực nghiệm mạng/Windows khi chưa chạy kiểm chứng thực tế.",
        first_line_indent=360,
    )
    doc.add_table(
        ["Giai đoạn", "Công cụ AI", "Phạm vi hỗ trợ chính", "Cách nhóm kiểm chứng độc lập"],
        [
            ["02–05/11/2026", "OpenAI Codex", "Hỗ trợ B01 Windows spikes, B02 models/clock và lập bảng truy vết đề bài PDF 12 trang.", "TV2 đọc duyệt diff, chạy 15 unit tests + smoke-test read-only trên Windows host + `check_structure.py` PASS."],
            ["26/11 – 03/12/2026", "Google Antigravity", "Hỗ trợ TV3 C01–C10: React Dashboard 8 trang, đồng bộ `HttpOgkClient`, nâng cấp PySide6 Tray & Playwright E2E.", "TV3 chạy 168 Python tests (18 Tray), 14 Vitest, `tsc --noEmit`, `vite build`, 22 Demo E2E + 1 Live FastAPI E2E PASS."],
            ["06–11/12/2026", "OpenAI Codex", "Hỗ trợ TV2 tích hợp B05–B10, script nghiệm thu VM (`tv2_*.py`), chẩn đoán clock và biên soạn `DEPLOYMENT.md`.", "TV2 chạy thực tế trên Windows 11 VM: 245 → 278 regression tests, 30 mẫu M4, 9 probe M3, kill recovery, lùi giờ 3h."],
            ["14–27/12/2026", "OpenAI Codex & Google Antigravity", "TV2 vá lỗi tích hợp 15–17/12 (311 tests); TV3 vá 13 lỗi `BUG-01..BUG-13` + bộ cài DNS/DoH hoàn nguyên (22–24/12) và hoàn thiện `BaoCao.docx`, `BaoCaoKyThuatMang.pdf` & `ogk_lab_observer.py` (27/12).", "320/320 Python tests, 22/22 Vitest, 24/24 Playwright E2E, 1/1 Live API E2E, 10/10 live tests, `check_structure.py` PASS & duyệt trực quan từng trang PDF/DOCX."],
        ],
        col_weights=[1.2, 1.3, 2.7, 2.8],
        font_pt=9.0,
    )

    # =========================================================================
    # CHƯƠNG 8
    # =========================================================================
    doc.add_heading(1, "CHƯƠNG 8. HƯỚNG DẪN CÀI ĐẶT MÁY SẠCH, KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN", page_break_before=True)

    doc.add_heading(2, "8.1. Hướng dẫn cài đặt và chạy thử trên máy Windows sạch (≤ 15 phút)")
    doc.add_paragraph(
        "Nhằm hỗ trợ giảng viên kiểm thử nhanh và thuận tiện nhất theo tiêu chí Mục 8 của đề bài, dự án cung cấp hai mức chạy rõ ràng (chi tiết đầy đủ tại `README.md` và `agent/windows/DEPLOYMENT.md`):",
        first_line_indent=360,
    )

    doc.add_heading(3, "Mức 1 — Xem nhanh giao diện Dashboard chế độ Demo (≤ 1 phút, không ảnh hưởng máy)")
    doc.add_code_block(
        "# Chạy trực tiếp tệp 1-click tại thư mục gốc (yêu cầu Node.js 20+):\n"
        ".\\run_demo.bat\n"
        "# Trình duyệt tự mở http://127.0.0.1:5173 — bấm 'Vào vai trò Phụ huynh (Demo)' hoặc 'Trẻ xem (Demo)'."
    )

    doc.add_heading(3, "Mức 2 — Triển khai toàn hệ thống thật (Backend HTTPS + Dashboard API + Windows Agent)")
    doc.add_paragraph(
        "Yêu cầu máy Windows 10/11 x64 có **CPython 3.13 x64**, **Node.js 20+** và một tài khoản Windows local tên `Child` loại **Standard User** (không thuộc Administrators). Mở PowerShell bằng **Run as administrator** tại thư mục gốc `ogk-main`:",
        first_line_indent=360,
    )
    doc.add_code_block(
        "# Cửa sổ A — Tự tạo .venv, cài gói, khởi tạo HTTPS Lab (CA/cert/Ed25519/DB/accounts.json) và bật Backend :8443\n"
        "powershell -ExecutionPolicy Bypass -File .\\scripts\\quick_start_lab.ps1\n\n"
        "# Cửa sổ B — Mở tài khoản lab ngẫu nhiên (không commit Git) và bật Dashboard nối API thật qua TLS verify\n"
        "$lab = Join-Path $env:ProgramData 'OpenGuardKidsProjectLab'\n"
        "notepad.exe \"$lab\\accounts.json\"\n"
        "Set-Location .\\dashboard\n"
        "$env:VITE_API_MODE = 'api'; $env:OGK_DEV_API_TARGET = 'https://127.0.0.1:8443'\n"
        "$env:NODE_EXTRA_CA_CERTS = Join-Path $lab 'ca.pem'\n"
        "npm.cmd run dev -- --host 127.0.0.1\n\n"
        "# Cửa sổ C — Build (nếu chưa có runtime\\dist\\OpenGuardKids) rồi cài & ghép Agent (mặc định bật Auto-DNS & tắt DoH có hoàn nguyên)\n"
        ".\\scripts\\build_windows_agent.ps1 -PythonExe .\\runtime\\agent-build-venv\\Scripts\\python.exe\n"
        "powershell -ExecutionPolicy Bypass -File .\\scripts\\quick_install_agent.ps1 -ChildAccount Child\n"
        "# (Thêm -SkipDns -SkipBrowserDoh nếu chỉ thử khóa phiên/usage không đổi DNS)\n\n"
        "# Khi kết thúc — Khôi phục DNS gốc và gỡ sạch Windows Service (giữ dữ liệu trừ khi thêm -PurgeData):\n"
        "powershell -ExecutionPolicy Bypass -File .\\scripts\\quick_cleanup.ps1"
    )

    doc.add_heading(3, "Chạy toàn bộ bộ kiểm thử tự động")
    doc.add_code_block(
        ".\\.venv\\Scripts\\python.exe scripts/check_structure.py\n"
        "$env:QT_QPA_PLATFORM = 'offscreen'\n"
        ".\\.venv\\Scripts\\python.exe -m pytest server/tests agent/tests -q\n"
        "Set-Location dashboard; npm.cmd test; npm.cmd run typecheck; npm.cmd run build; npx.cmd playwright test"
    )

    doc.add_heading(2, "8.2. Kết luận")
    doc.add_paragraph(
        "Đồ án **OpenGuard Kids (OGK)** đã hoàn thành thiết kế và hiện thực một hệ thống hỗ trợ quản lý sử dụng máy tính của trẻ em đầy đủ ba phân hệ (FastAPI Server, React/TypeScript Dashboard và Windows Agent Service + Tray PySide6 + Loopback DNS Proxy) nhất quán với triết lý **minh bạch hai chiều, không theo dõi lén (NT1–NT6)** và khung pháp lý Việt Nam. Những kết quả nổi bật đạt được gồm:",
        first_line_indent=360,
    )
    doc.add_bullet("Kiến trúc phân tán rõ ba ranh giới tin cậy, ký số chính sách bằng Ed25519, ghim chứng chỉ SPKI SHA-256, chống trùng sự kiện khi mất mạng và tách biệt đặc quyền Windows Session 0 với phiên tương tác Standard User của trẻ.")
    doc.add_bullet("Cơ chế lọc web ở tầng DNS cục bộ đạt 100% trên bộ 50 tên miền kiểm thử, 0 dương tính giả trên 20 tên miền giáo dục, khóa cứng Protected Allowlist NT6, cưỡng chế SafeSearch hoạt động thực tế trên trình duyệt Microsoft Edge và cải tiến `child_session_only` bảo đảm phụ huynh dùng chung máy không bị ảnh hưởng.")
    doc.add_bullet("Hệ thống kiểm thử tự động bao phủ rộng (**320 kiểm thử Python**, **22 Vitest**, **24 Playwright E2E** + **Live FastAPI E2E** + **10/10 nhóm tính năng live PASS**) cùng bộ đo thực nghiệm M3–M6 trên Windows 11 xác nhận ngưỡng áp dụng chính sách `≤ 60 s` (max `4,605 s`), lệnh khẩn `< 5 s` (max `3,251 s`), phục hồi dịch vụ `52,363 s` và khả năng chống lùi đồng hồ 3 giờ.")
    doc.add_bullet("Thái độ báo cáo trung thực, khoa học: chỉ rõ mọi giới hạn kỹ thuật của lọc tầng DNS user-mode (DoH, DoT, VPN, IP trực tiếp), phân tích nguyên nhân trôi đồng hồ trên VM 1 vCPU và xây dựng sẵn công cụ đo `ogk_lab_observer.py` để hoàn tất trọn vẹn các phép đo bổ sung.")

    doc.add_heading(2, "8.3. Hướng phát triển mở rộng")
    doc.add_bullet("**Gia cố phòng thủ tầng mạng (sau MVP):** Bổ sung quy tắc tường lửa egress Windows Filtering Platform (WFP) cho phép chặn outbound cổng 53/UDP và 853/TCP ngoài tiến trình Service nhằm thu hẹp đường vòng DNS trực tiếp/DoT mà vẫn không giải mã HTTPS.")
    doc.add_bullet("**Tính năng đồng hành nâng cao:** Hỗ trợ xác thực hai yếu tố TOTP (2FA) cho phụ huynh, tách hạn mức ngày thường/cuối tuần trực tiếp trong `policy.schema.json`, xuất báo cáo tuần PDF/CSV, cơ chế thưởng thêm giờ khi hoàn thành nhiệm vụ học tập và nhắc nghỉ mắt theo quy tắc 20-20-20 cho học sinh tiểu học.")
    doc.add_bullet("**Đóng gói triển khai cho gia đình:** Ký mã Authenticode hợp lệ cho bộ cài Windows (Inno Setup / PyInstaller), kiểm chứng tự động triển khai Docker Compose + Nginx TLS trên máy chủ thật và hỗ trợ quản lý đa nền tảng.")

    doc.add_heading(2, "8.4. Tài liệu tham khảo")
    doc.add_bullet("[1] Chính phủ nước CHXHCN Việt Nam (2023), *Nghị định số 13/2023/NĐ-CP về bảo vệ dữ liệu cá nhân* (Điều 20 — Xử lý dữ liệu cá nhân của trẻ em).")
    doc.add_bullet("[2] Quốc hội nước CHXHCN Việt Nam (2016), *Luật Trẻ em số 102/2016/QH13* (Chương II & IV — Quyền bí mật đời sống riêng tư và bảo vệ trẻ em trên môi trường mạng).")
    doc.add_bullet("[3] IETF RFC 1035 (*Domain Names — Implementation and Specification*), RFC 8484 (*DNS Queries over HTTPS — DoH*), RFC 7858 (*Specification for DNS over Transport Layer Security — DoT*).")
    doc.add_bullet("[4] Microsoft Learn, *Windows Services, Session 0 Isolation, Remote Desktop Services (WTSINFOEX), Windows Filtering Platform (WFP) & Data Protection API (DPAPI)*.")
    doc.add_bullet("[5] Google Search Help, *Lock SafeSearch for accounts, devices & networks you manage* (`forcesafesearch.google.com`).")
    doc.add_bullet("[6] OWASP Foundation, *Application Security Verification Standard (ASVS) v4.0* & *STRIDE Threat Modeling Methodology*.")
    doc.add_bullet("[7] Khoa Công nghệ Thông tin, Trường Đại học Khoa học Tự nhiên — ĐHQG TP.HCM (2026), *Đề bài đồ án môn học OpenGuard Kids (`DoAn_UD_QL_SD_PC_TreEm.pdf`)*. ")

    return doc


def main() -> int:
    browser = find_headless_browser()
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        print("Rendering 3 crisp vector diagrams to PNG...")
        render_svg_to_png(browser, SVG_ARCH, tmp_dir / "fig2_1_architecture.png", width=1160, height=580)
        render_svg_to_png(browser, SVG_PROTOCOL, tmp_dir / "fig2_2_protocol.png", width=1160, height=600)
        render_svg_to_png(browser, SVG_ERD, tmp_dir / "fig3_1_erd.png", width=1160, height=580)
        render_svg_to_png(browser, _extract_svg_from_div(M1_FLOWCHART_SVG), tmp_dir / "fig4_1_dns_flow.png", width=1100, height=810)

        print("Building docs/BaoCao.docx ...")
        doc = build_report(tmp_dir)
        doc.save(OUTPUT_DOCX)
        print(f"Generated: {OUTPUT_DOCX} ({OUTPUT_DOCX.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
