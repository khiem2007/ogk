"""Export docs/BaoCaoKyThuatMang.md to publication-ready A4 PDF (stdlib + Edge/Chrome headless).

Usage:
    py -3.13 scripts/export_m1_m6_pdf.py
"""

from __future__ import annotations

import base64
import html
import mimetypes
from pathlib import Path
import re
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MD = ROOT / "docs" / "BaoCaoKyThuatMang.md"
DEFAULT_PDF = ROOT / "docs" / "BaoCaoKyThuatMang.pdf"


M1_FLOWCHART_SVG = """
<div class="diagram-box">
  <div class="diagram-title">Hình M1.1 — Sơ đồ luồng gói tin DNS trên Windows với OGK Loopback DNS Proxy (127.0.0.1:53 &amp; [::1]:53)</div>
  <svg viewBox="0 0 920 670" xmlns="http://www.w3.org/2000/svg" style="width:100%;height:auto;font-family:'Segoe UI',Arial,sans-serif;">
    <defs>
      <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="#334155"/>
      </marker>
      <marker id="arrow-red" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="#b91c1c"/>
      </marker>
      <marker id="arrow-green" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="#15803d"/>
      </marker>
    </defs>

    <!-- Row 1: Browser -> Stub -> Proxy -->
    <rect x="20" y="16" width="235" height="64" rx="8" fill="#eff6ff" stroke="#1d4ed8" stroke-width="1.8"/>
    <text x="137" y="39" text-anchor="middle" font-size="12.5" font-weight="700" fill="#1e3a8a">1. Trình duyệt của trẻ</text>
    <text x="137" y="56" text-anchor="middle" font-size="10.5" fill="#334155">Edge / Chrome / Firefox</text>
    <text x="137" y="70" text-anchor="middle" font-size="10" fill="#475569">(dùng DNS hệ thống, tắt DoH)</text>

    <line x1="255" y1="48" x2="310" y2="48" stroke="#334155" stroke-width="1.6" marker-end="url(#arrow)"/>
    <text x="282" y="40" text-anchor="middle" font-size="9.5" fill="#475569">getaddrinfo</text>

    <rect x="315" y="16" width="250" height="64" rx="8" fill="#f8fafc" stroke="#475569" stroke-width="1.6"/>
    <text x="440" y="39" text-anchor="middle" font-size="12.5" font-weight="700" fill="#0f172a">2. Windows Stub Resolver</text>
    <text x="440" y="56" text-anchor="middle" font-size="10.5" fill="#334155">Dnscache (IPv4 &amp; IPv6)</text>
    <text x="440" y="70" text-anchor="middle" font-size="10" fill="#475569">Flush khi đổi policy / phiên</text>

    <line x1="565" y1="48" x2="625" y2="48" stroke="#334155" stroke-width="1.6" marker-end="url(#arrow)"/>
    <text x="595" y="40" text-anchor="middle" font-size="9.5" fill="#475569">UDP/TCP :53</text>

    <rect x="630" y="16" width="270" height="64" rx="8" fill="#eef2ff" stroke="#4338ca" stroke-width="2"/>
    <text x="765" y="38" text-anchor="middle" font-size="12.5" font-weight="700" fill="#312e81">3. OGK Loopback DNS Proxy</text>
    <text x="765" y="55" text-anchor="middle" font-size="10.5" fill="#334155">127.0.0.1:53 &amp; [::1]:53 (LocalSystem)</text>
    <text x="765" y="70" text-anchor="middle" font-size="10" fill="#4338ca">SO_EXCLUSIVEADDRUSE (chống chiếm cổng)</text>

    <!-- Down from Proxy to Validation -->
    <line x1="765" y1="80" x2="765" y2="122" stroke="#334155" stroke-width="1.6" marker-end="url(#arrow)"/>

    <!-- Row 2: Packet validation & Session check -->
    <rect x="615" y="126" width="285" height="58" rx="8" fill="#fff7ed" stroke="#c2410c" stroke-width="1.5"/>
    <text x="757" y="147" text-anchor="middle" font-size="12" font-weight="700" fill="#9a3412">4. Kiểm tra gói &amp; Phiên Child</text>
    <text x="757" y="163" text-anchor="middle" font-size="10.2" fill="#334155">Parse DNS (QR=0, 1 Q) · Chuẩn hóa IDNA</text>
    <text x="757" y="177" text-anchor="middle" font-size="10" fill="#7c2d12">Sai định dạng → FORMERR | Lỗi tên → REFUSED</text>

    <!-- Branch: Parent session bypass -> Cache/Upstream -->
    <line x1="615" y1="155" x2="365" y2="155" stroke="#15803d" stroke-width="1.5" stroke-dasharray="5,3" marker-end="url(#arrow-green)"/>
    <text x="490" y="146" text-anchor="middle" font-size="10" font-weight="600" fill="#15803d">Phiên Parent (child_session_only=True): bỏ qua lọc</text>

    <!-- Down to Rule Evaluator -->
    <line x1="757" y1="184" x2="757" y2="226" stroke="#334155" stroke-width="1.6" marker-end="url(#arrow)"/>
    <text x="822" y="210" text-anchor="middle" font-size="10" fill="#334155">Phiên Child</text>

    <!-- Row 3: DomainRuleEvaluator -->
    <rect x="520" y="230" width="380" height="104" rx="8" fill="#fefce8" stroke="#ca8a04" stroke-width="1.8"/>
    <text x="710" y="252" text-anchor="middle" font-size="12.5" font-weight="700" fill="#854d0e">5. DomainRuleEvaluator (Thứ tự ưu tiên)</text>
    <text x="536" y="272" font-size="10.5" fill="#1e293b">① Protected Allowlist NT6 (tongdai111.vn, trường học — khóa cứng)</text>
    <text x="536" y="289" font-size="10.5" fill="#1e293b">② Hard Block (miền &amp; mọi subdomain) → ③ Explicit Allow</text>
    <text x="536" y="306" font-size="10.5" fill="#1e293b">④ Category Rules (6 nhóm / 215 miền + restricted_schedule)</text>
    <text x="536" y="323" font-size="10.5" fill="#1e293b">⑤ Chế độ mặc định (blocklist / allowlist)</text>

    <!-- Branch BLOCKED (Red, right-bottom) -->
    <line x1="795" y1="334" x2="795" y2="394" stroke="#b91c1c" stroke-width="1.8" marker-end="url(#arrow-red)"/>
    <text x="844" y="368" text-anchor="middle" font-size="10.5" font-weight="700" fill="#b91c1c">BỊ CHẶN</text>

    <rect x="625" y="398" width="275" height="96" rx="8" fill="#fef2f2" stroke="#dc2626" stroke-width="1.8"/>
    <text x="762" y="420" text-anchor="middle" font-size="12" font-weight="700" fill="#991b1b">6a. Phản hồi chặn cục bộ</text>
    <text x="762" y="439" text-anchor="middle" font-size="10.5" fill="#334155">Trả ngay RCODE = 3 (NXDOMAIN, RA=1)</text>
    <text x="762" y="456" text-anchor="middle" font-size="10.5" fill="#334155">Cùng Transaction ID, không gửi ra ngoài</text>
    <text x="762" y="473" text-anchor="middle" font-size="10" fill="#991b1b">+ Đẩy hàng đợi non-blocking → Tray NT4</text>
    <text x="762" y="487" text-anchor="middle" font-size="9.5" fill="#7f1d1d">(hiển thị lý do + người đặt luật)</text>

    <!-- Branch SAFESEARCH (Blue-purple, middle) -->
    <polyline points="585,334 585,362 465,362 465,394" fill="none" stroke="#4338ca" stroke-width="1.6" marker-end="url(#arrow)"/>
    <rect x="448" y="349" width="154" height="17" rx="3" fill="#ffffff"/>
    <text x="525" y="361" text-anchor="middle" font-size="9.8" font-weight="600" fill="#3730a3">www.google.com + SafeSearch</text>

    <rect x="330" y="398" width="270" height="96" rx="8" fill="#f5f3ff" stroke="#6d28d9" stroke-width="1.6"/>
    <text x="465" y="420" text-anchor="middle" font-size="12" font-weight="700" fill="#5b21b6">6b. Cưỡng chế SafeSearch</text>
    <text x="465" y="439" text-anchor="middle" font-size="10.5" fill="#334155">CNAME → forcesafesearch.google.com.</text>
    <text x="465" y="456" text-anchor="middle" font-size="10.5" fill="#334155">+ Truy vấn đệ quy A/AAAA đích qua cache</text>
    <text x="465" y="473" text-anchor="middle" font-size="10" fill="#5b21b6">Đủ địa chỉ cho Windows stub resolver</text>
    <text x="465" y="487" text-anchor="middle" font-size="9.5" fill="#6b21a8">(Không fallback Google thường; lỗi → SERVFAIL)</text>

    <!-- Branch ALLOWED -> Cache -->
    <line x1="520" y1="282" x2="365" y2="282" stroke="#15803d" stroke-width="1.8" marker-end="url(#arrow-green)"/>
    <text x="442" y="274" text-anchor="middle" font-size="10.5" font-weight="700" fill="#15803d">ĐƯỢC PHÉP</text>

    <!-- Left column: Cache -> Upstream -> Response -->
    <rect x="20" y="126" width="340" height="72" rx="8" fill="#f0fdf4" stroke="#16a34a" stroke-width="1.8"/>
    <text x="190" y="149" text-anchor="middle" font-size="12.5" font-weight="700" fill="#166534">6c. DNSResponseCache (LRU)</text>
    <text x="190" y="167" text-anchor="middle" font-size="10.5" fill="#334155">Tối đa 512 mục · TTL trần 300s · Chỉ lưu NOERROR</text>
    <text x="190" y="184" text-anchor="middle" font-size="10" fill="#166534">Cache HIT: gắn lại TXID, trừ TTL đã trôi → Trả ngay</text>

    <!-- Connect Allowed (y=282) up to Cache (y=198) -->
    <polyline points="365,282 190,282 190,202" fill="none" stroke="#15803d" stroke-width="1.6" marker-end="url(#arrow-green)"/>

    <!-- Cache MISS down to Upstream -->
    <line x1="120" y1="198" x2="120" y2="394" stroke="#334155" stroke-width="1.6" marker-end="url(#arrow)"/>
    <text x="72" y="330" text-anchor="middle" font-size="10" font-weight="600" fill="#334155">Cache MISS</text>

    <rect x="20" y="398" width="285" height="96" rx="8" fill="#ecfeff" stroke="#0891b2" stroke-width="1.8"/>
    <text x="162" y="420" text-anchor="middle" font-size="12" font-weight="700" fill="#155e75">7. Chuyển tiếp Upstream DNS</text>
    <text x="162" y="439" text-anchor="middle" font-size="10.5" fill="#334155">IP unicast phi-loopback (timeout 2,0s)</text>
    <text x="162" y="456" text-anchor="middle" font-size="10.5" fill="#334155">UDP bị cờ TC=1 → tự động thử lại TCP</text>
    <text x="162" y="473" text-anchor="middle" font-size="10" fill="#0e7490">Hợp lệ → Lưu Cache &amp; trả Stub Resolver</text>
    <text x="162" y="487" text-anchor="middle" font-size="9.5" fill="#b91c1c">Timeout / lỗi mạng / sai TXID → RCODE=2 (SERVFAIL)</text>

    <!-- Bottom summary bar: Return to Browser -->
    <line x1="162" y1="494" x2="162" y2="554" stroke="#334155" stroke-width="1.6" marker-end="url(#arrow)"/>
    <line x1="465" y1="494" x2="465" y2="554" stroke="#334155" stroke-width="1.6" marker-end="url(#arrow)"/>
    <line x1="762" y1="494" x2="762" y2="554" stroke="#b91c1c" stroke-width="1.6" marker-end="url(#arrow-red)"/>

    <rect x="20" y="558" width="880" height="88" rx="8" fill="#f1f5f9" stroke="#334155" stroke-width="1.6"/>
    <text x="460" y="582" text-anchor="middle" font-size="12.5" font-weight="700" fill="#0f172a">8. Gói phản hồi DNS quay về Windows Stub Resolver → Trình duyệt</text>
    <text x="460" y="603" text-anchor="middle" font-size="10.8" fill="#166534">• Miền được phép (NOERROR + A/AAAA): trình duyệt mở kết nối TCP/TLS trực tiếp tới máy chủ đích (không đi qua proxy).</text>
    <text x="460" y="621" text-anchor="middle" font-size="10.8" fill="#5b21b6">• SafeSearch: trình duyệt kết nối tới IP của forcesafesearch.google.com và bật lọc an toàn có khóa.</text>
    <text x="460" y="639" text-anchor="middle" font-size="10.8" fill="#991b1b">• Miền bị chặn (NXDOMAIN): phân giải dừng ngay trước TLS handshake; Tray hiển thị thông báo giải thích NT4 cho trẻ.</text>
  </svg>
</div>
"""


def _embed_image(base_dir: Path, rel_path: str, alt: str) -> str:
    img_path = (base_dir / rel_path).resolve()
    if not img_path.is_file():
        return (
            f'<div class="missing-img">[Ảnh chờ bổ sung: <code>{html.escape(rel_path)}</code> — '
            f'{html.escape(alt)}]</div>'
        )
    mime, _ = mimetypes.guess_type(img_path.name)
    mime = mime or "image/png"
    encoded = base64.b64encode(img_path.read_bytes()).decode("ascii")
    return (
        f'<figure class="img-fig">'
        f'<img src="data:{mime};base64,{encoded}" alt="{html.escape(alt)}" />'
        f'<figcaption>{html.escape(alt)} (<code>{html.escape(rel_path)}</code>)</figcaption>'
        f"</figure>"
    )


def _format_inline(text: str, base_dir: Path) -> str:
    # Preserve explicit <br/> tags from markdown tables before escaping.
    sentinel = "\x00BR\x00"
    text = text.replace("<br/>", sentinel).replace("<br>", sentinel)
    escaped = html.escape(text)

    # Inline images ![alt](target)
    def repl_img(match: re.Match[str]) -> str:
        alt, target = match.group(1), match.group(2)
        return _embed_image(base_dir, target, alt)

    escaped = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", repl_img, escaped)

    # Links [label](target)
    def repl_link(match: re.Match[str]) -> str:
        label, target = match.group(1), match.group(2)
        if target.startswith(("http://", "https://")):
            return f'<a href="{target}">{label}</a>'
        return f'<span class="file-ref">{label} <span class="file-path">({target})</span></span>'

    escaped = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", repl_link, escaped)

    # Inline code `...`
    escaped = re.sub(r"`([^`]+)`", r"<code>\1</code>", escaped)
    # Bold **...**
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
    # Italic *...*
    escaped = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", escaped)
    escaped = escaped.replace(sentinel, "<br/>")
    return escaped


def _split_table_row(line: str) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [cell.strip() for cell in stripped.split("|")]


def markdown_to_html(md_text: str, base_dir: Path) -> str:
    lines = md_text.splitlines()
    out: list[str] = []
    i = 0
    n = len(lines)

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        # Horizontal rule
        if stripped in {"---", "***", "___"}:
            out.append("<hr/>")
            i += 1
            continue

        # Fenced code block
        if stripped.startswith("```"):
            lang = stripped[3:].strip().lower()
            i += 1
            code_lines: list[str] = []
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1  # consume closing fence
            if lang == "mermaid":
                out.append(M1_FLOWCHART_SVG)
            else:
                out.append(f"<pre><code>{html.escape(chr(10).join(code_lines))}</code></pre>")
            continue

        # Headings
        m_head = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if m_head:
            level = len(m_head.group(1))
            title = m_head.group(2).strip()
            out.append(f"<h{level}>{_format_inline(title, base_dir)}</h{level}>")
            i += 1
            continue

        # Blockquote
        if stripped.startswith(">"):
            quote_lines: list[str] = []
            while i < n and lines[i].strip().startswith(">"):
                quote_lines.append(lines[i].strip().lstrip(">").strip())
                i += 1
            out.append(f"<blockquote>{_format_inline(' '.join(quote_lines), base_dir)}</blockquote>")
            continue

        # Markdown Table
        if "|" in stripped and i + 1 < n and re.match(r"^\|?[\s:\-|]+\|?$", lines[i + 1].strip()) and "-" in lines[i + 1]:
            headers = _split_table_row(lines[i])
            aligns_raw = _split_table_row(lines[i + 1])
            aligns: list[str] = []
            for a in aligns_raw:
                if a.startswith(":") and a.endswith(":"):
                    aligns.append("center")
                elif a.endswith(":"):
                    aligns.append("right")
                else:
                    aligns.append("left")
            i += 2
            rows: list[list[str]] = []
            while i < n and lines[i].strip().startswith("|"):
                rows.append(_split_table_row(lines[i]))
                i += 1
            table_html = ["<table><thead><tr>"]
            for idx, h in enumerate(headers):
                al = aligns[idx] if idx < len(aligns) else "left"
                table_html.append(f'<th style="text-align:{al}">{_format_inline(h, base_dir)}</th>')
            table_html.append("</tr></thead><tbody>")
            for row in rows:
                table_html.append("<tr>")
                for idx in range(len(headers)):
                    cell = row[idx] if idx < len(row) else ""
                    al = aligns[idx] if idx < len(aligns) else "left"
                    table_html.append(f'<td style="text-align:{al}">{_format_inline(cell, base_dir)}</td>')
                table_html.append("</tr>")
            table_html.append("</tbody></table>")
            out.append("".join(table_html))
            continue

        # Unordered list
        if re.match(r"^[-*]\s+", stripped):
            items: list[str] = []
            while i < n and re.match(r"^[-*]\s+", lines[i].strip()):
                items.append(re.sub(r"^[-*]\s+", "", lines[i].strip()))
                i += 1
            out.append("<ul>" + "".join(f"<li>{_format_inline(it, base_dir)}</li>" for it in items) + "</ul>")
            continue

        # Ordered list
        if re.match(r"^\d+\.\s+", stripped):
            items = []
            while i < n and re.match(r"^\d+\.\s+", lines[i].strip()):
                items.append(re.sub(r"^\d+\.\s+", "", lines[i].strip()))
                i += 1
            out.append("<ol>" + "".join(f"<li>{_format_inline(it, base_dir)}</li>" for it in items) + "</ol>")
            continue

        # Paragraph
        para_lines = [stripped]
        i += 1
        while (
            i < n
            and lines[i].strip()
            and not lines[i].strip().startswith(("#", ">", "```", "|", "---"))
            and not re.match(r"^([-*]|\d+\.)\s+", lines[i].strip())
        ):
            para_lines.append(lines[i].strip())
            i += 1
        out.append(f"<p>{_format_inline(' '.join(para_lines), base_dir)}</p>")

    # Append existing SafeSearch screenshot right after M1.3 if present and not already embedded.
    safesearch_img = base_dir / "evidence" / "TV2-SafeSearch-Edge-2026-12-07.png"
    body_html = "\n".join(out)
    if safesearch_img.is_file() and "TV2-SafeSearch-Edge-2026-12-07.png" in body_html and "<img " not in body_html:
        marker = "<strong>Phần thực nghiệm bắt gói Wireshark"
        figure = _embed_image(
            base_dir,
            "evidence/TV2-SafeSearch-Edge-2026-12-07.png",
            "Hình M1.2 — Bằng chứng SafeSearch Filtering on có khóa trên trình duyệt Microsoft Edge (07/12/2026)",
        )
        if marker in body_html:
            body_html = body_html.replace(marker, figure + "\n" + marker, 1)

    return body_html


def find_headless_browser() -> Path:
    candidates = [
        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
        Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
    ]
    for path in candidates:
        if path.is_file():
            return path
    raise SystemExit("Neither Microsoft Edge nor Google Chrome was found for headless PDF export.")


def build_document_html(body_html: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8"/>
<title>OpenGuard Kids — Phụ lục kỹ thuật hệ thống và mạng (M1–M6)</title>
<style>
  @page {{
    size: A4;
    margin: 15mm 14mm 17mm 14mm;
    @bottom-left {{
      content: "OpenGuard Kids (OGK) — Phụ lục kỹ thuật hệ thống và mạng (M1–M6)";
      font-family: 'Segoe UI', Arial, sans-serif;
      font-size: 7.8pt;
      color: #64748b;
    }}
    @bottom-right {{
      content: "Trang " counter(page) " / " counter(pages);
      font-family: 'Segoe UI', Arial, sans-serif;
      font-size: 7.8pt;
      color: #64748b;
    }}
  }}
  body {{
    font-family: 'Segoe UI', Arial, sans-serif;
    font-size: 9.8pt;
    line-height: 1.48;
    color: #1e293b;
    margin: 0;
  }}
  h1 {{
    font-size: 17pt;
    color: #0f172a;
    border-bottom: 2.5px solid #1d4ed8;
    padding-bottom: 6px;
    margin: 0 0 6px 0;
    letter-spacing: 0.2px;
  }}
  h2 {{
    font-size: 13pt;
    color: #1e3a8a;
    border-left: 4px solid #2563eb;
    padding: 3px 0 3px 10px;
    background: #eff6ff;
    margin: 18px 0 8px 0;
    page-break-after: avoid;
  }}
  h2.section-break {{
    page-break-before: always;
  }}
  h3 {{
    font-size: 10.8pt;
    color: #0f172a;
    margin: 12px 0 5px 0;
    page-break-after: avoid;
  }}
  p {{
    margin: 5px 0 7px 0;
    text-align: justify;
  }}
  ul, ol {{
    margin: 4px 0 8px 0;
    padding-left: 20px;
  }}
  li {{
    margin-bottom: 3.5px;
  }}
  hr {{
    border: none;
    border-top: 1px solid #cbd5e1;
    margin: 12px 0;
  }}
  code {{
    font-family: Consolas, 'Courier New', monospace;
    font-size: 8.6pt;
    background: #f1f5f9;
    padding: 1px 4px;
    border-radius: 3px;
    color: #0f172a;
  }}
  pre {{
    background: #f8fafc;
    border: 1px solid #cbd5e1;
    border-radius: 5px;
    padding: 8px 10px;
    overflow-x: auto;
    font-size: 8.3pt;
  }}
  blockquote {{
    margin: 8px 0;
    padding: 7px 12px;
    border-left: 3.5px solid #0284c7;
    background: #f0f9ff;
    color: #0c4a6e;
    font-size: 9.2pt;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 8px 0 11px 0;
    font-size: 8.6pt;
    line-height: 1.38;
  }}
  th, td {{
    border: 1px solid #cbd5e1;
    padding: 5px 6px;
    vertical-align: top;
    word-wrap: break-word;
  }}
  thead th {{
    background: #1e3a8a;
    color: #ffffff;
    font-weight: 600;
  }}
  thead th code {{
    background: rgba(255, 255, 255, 0.18);
    color: #ffffff;
  }}
  tbody tr:nth-child(even) {{
    background: #f8fafc;
  }}
  tr {{
    page-break-inside: avoid;
  }}
  .diagram-box {{
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 10px;
    background: #ffffff;
    margin: 10px 0 12px 0;
    page-break-inside: avoid;
  }}
  .diagram-title {{
    font-size: 9.4pt;
    font-weight: 700;
    color: #1e3a8a;
    text-align: center;
    margin-bottom: 6px;
  }}
  .img-fig {{
    margin: 10px 0;
    text-align: center;
    page-break-inside: avoid;
  }}
  .img-fig img {{
    max-width: 92%;
    max-height: 290px;
    border: 1px solid #cbd5e1;
    border-radius: 4px;
  }}
  .img-fig figcaption {{
    font-size: 8.5pt;
    color: #475569;
    margin-top: 4px;
    font-style: italic;
  }}
  .file-ref {{
    color: #1d4ed8;
    font-weight: 500;
  }}
  .file-path {{
    font-size: 8.2pt;
    color: #64748b;
    font-weight: 400;
  }}
  .doc-banner {{
    display: flex;
    justify-content: space-between;
    font-size: 8.5pt;
    color: #475569;
    margin-bottom: 8px;
    border-bottom: 1px solid #e2e8f0;
    padding-bottom: 4px;
  }}
</style>
</head>
<body>
  <div class="doc-banner">
    <span><strong>ĐỒ ÁN MÔN HỌC — KHOA CNTT, HCMUS</strong> · OpenGuard Kids (OGK)</span>
    <span>Phụ lục kỹ thuật hệ thống và mạng (M1–M6)</span>
  </div>
  {body_html}
</body>
</html>
"""


def main() -> int:
    md_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_MD
    pdf_path = Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_PDF

    if not md_path.is_file():
        raise SystemExit(f"Markdown source not found: {md_path}")

    body_html = markdown_to_html(md_path.read_text(encoding="utf-8"), md_path.parent)
    full_html = build_document_html(body_html)
    browser = find_headless_browser()

    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        html_path = Path(tmp) / "m1_m6.html"
        html_path.write_text(full_html, encoding="utf-8")
        user_data = Path(tmp) / "profile"
        cmd = [
            str(browser),
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            f"--user-data-dir={user_data}",
            "--no-pdf-header-footer",
            f"--print-to-pdf={pdf_path.resolve()}",
            html_path.resolve().as_uri(),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if result.returncode != 0 or not pdf_path.is_file():
            raise SystemExit(
                f"Headless PDF export failed (exit={result.returncode}):\n{result.stderr}"
            )

    print(f"Exported PDF successfully: {pdf_path} ({pdf_path.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
