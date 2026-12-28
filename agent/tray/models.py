"""
agent/tray/models.py
====================
TrayState — trạng thái nội bộ của Tray app (C05 / B08 / NT1–NT4).

Giải thích:
- Single source of truth cho giao diện tray.
- Hỗ trợ 3 trạng thái kết nối rõ ràng theo ADR-0001:
  ``online`` | ``degraded`` | ``offline``.
- `initialized`: tránh cảnh báo "Hết giờ" giả trước khi nhận telemetry đầu tiên.
- `warning_level`: 0=bình thường, 1=≤10 phút, 2=≤5 phút, 3=≤1 phút, 4=grace(60s).
- `offline_requests`: hàng đợi yêu cầu khi mất kết nối, có thể lưu bền vững vào
  SQLite (`queue_db_path`) để không mất khi Tray khởi động lại.
- NT2: KHÔNG BAO GIỜ lưu window_title, URL đầy đủ, screenshot, keylog hoặc token.
- NT4: Mọi thông báo khóa/chặn đều lưu lý do (`ReasonCode`) và người đặt luật.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from agent.sync.storage import decode_storage_text, encode_storage_text
from contracts.storage_encryption import StorageCipher

ALLOWED_REQUEST_TYPES = {"time_extension", "app_exception", "false_positive"}

LEGACY_REQUEST_TYPE_MAP = {
    "app_unblock": "app_exception",
    "false_block": "false_positive",
}

FORBIDDEN_STATE_KEYS = {
    "window_title",
    "url",
    "full_url",
    "screenshot",
    "keylog",
    "device_token",
    "access_token",
    "refresh_token",
}

REASON_EXPLANATIONS_VI: Dict[str, str] = {
    "MANUAL_LOCK": "đang bật chế độ khóa máy tạm thời",
    "PARENT_OVERRIDE": "đang bật chế độ khóa máy tạm thời",
    "OUTSIDE_SCHEDULE": "hiện đang ngoài khung giờ được phép dùng máy",
    "TOTAL_QUOTA_EXCEEDED": "em đã dùng hết tổng thời gian máy tính hôm nay",
    "DAILY_QUOTA_EXCEEDED": "em đã dùng hết tổng thời gian máy tính hôm nay",
    "CATEGORY_QUOTA_EXCEEDED": "nhóm ứng dụng này đã hết thời gian hôm nay",
    "APP_BLOCKED": "ứng dụng này hiện đang nằm trong danh sách chặn",
    "DOMAIN_BLOCKED": "trang web này đang bị giới hạn theo quy tắc của phụ huynh",
    "DEGRADED_TELEMETRY": "ứng dụng đang tạm mất liên lạc với dịch vụ nền",
    "CLOCK_SUSPECT": "đồng hồ máy tính có thay đổi bất thường",
}


def normalize_request_type(req_type: str) -> str:
    """Chuẩn hóa loại yêu cầu về đúng hợp đồng request.schema.json."""
    mapped = LEGACY_REQUEST_TYPE_MAP.get(req_type, req_type)
    if mapped not in ALLOWED_REQUEST_TYPES:
        raise ValueError(f"Unsupported request_type: {req_type}")
    return mapped


def assert_nt2_clean(data: Any) -> None:
    """Từ chối đệ quy mọi key vi phạm NT2 (title/URL/screenshot/keylog/token)."""
    if isinstance(data, dict):
        for key, value in data.items():
            if str(key).lower() in FORBIDDEN_STATE_KEYS:
                raise ValueError(f"NT2 violation — forbidden payload key: {key}")
            assert_nt2_clean(value)
    elif isinstance(data, (list, tuple)):
        for item in data:
            assert_nt2_clean(item)


def explain_reason_code(
    reason_code: str,
    rule_owner: str = "Phụ huynh",
    target: str = "",
) -> str:
    """
    NT4: Sinh câu giải thích tiếng Việt cấp 1 gồm cả LÝ DO và NGƯỜI ĐẶT LUẬT.
    """
    owner = (rule_owner or "Phụ huynh").strip()
    code_key = (reason_code or "").strip().upper()
    desc = REASON_EXPLANATIONS_VI.get(
        code_key,
        reason_code.strip() if reason_code.strip() else "đã đến giới hạn thời gian sử dụng máy",
    )
    if target.strip():
        return f"{owner} đã đặt luật cho '{target.strip()}': {desc}."
    return f"{owner} đã đặt luật: {desc}."


class OfflineRequestStore:
    """Hàng đợi SQLite cục bộ giúp yêu cầu offline của trẻ không bị mất khi restart."""

    def __init__(self, db_path: Path, cipher: StorageCipher) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.cipher = cipher
        self._conn = sqlite3.connect(self.db_path)
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tray_offline_requests (
                request_id TEXT PRIMARY KEY,
                request_type TEXT NOT NULL,
                reason TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                queued_at TEXT NOT NULL
            )
            """
        )
        self._conn.commit()

    def add(self, entry: Dict[str, Any]) -> None:
        assert_nt2_clean(entry)
        with self._conn:
            self._conn.execute(
                """
                INSERT OR IGNORE INTO tray_offline_requests
                    (request_id, request_type, reason, payload_json, queued_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    entry["request_id"],
                    entry["type"],
                    encode_storage_text(
                        entry["note"], self.cipher, context="agent.tray_offline_requests.reason"
                    ),
                    encode_storage_text(
                        json.dumps(entry.get("payload", {}), sort_keys=True, separators=(",", ":")),
                        self.cipher,
                        context="agent.tray_offline_requests.payload_json",
                    ),
                    entry["queued_at"],
                ),
            )

    def load_all(self) -> List[Dict[str, Any]]:
        rows = self._conn.execute(
            """
            SELECT request_id, request_type, reason, payload_json, queued_at
            FROM tray_offline_requests
            ORDER BY rowid ASC
            """
        ).fetchall()
        return [
            {
                "request_id": row[0],
                "type": row[1],
                "note": decode_storage_text(
                    row[2], self.cipher, context="agent.tray_offline_requests.reason"
                ),
                "payload": json.loads(
                    decode_storage_text(
                        row[3], self.cipher, context="agent.tray_offline_requests.payload_json"
                    )
                ),
                "queued_at": row[4],
            }
            for row in rows
        ]

    def clear(self) -> None:
        with self._conn:
            self._conn.execute("DELETE FROM tray_offline_requests")

    def acknowledge(self, request_id: str) -> None:
        with self._conn:
            self._conn.execute(
                "DELETE FROM tray_offline_requests WHERE request_id = ?", (request_id,)
            )

    def close(self) -> None:
        self._conn.close()


@dataclass
class TrayState:
    # Thời gian còn lại (giây) trong phiên hôm nay
    remaining_seconds: int = 0

    # Hạn mức (giây) toàn ngày
    quota_seconds: int = 0

    # Đã nhận bản tin trạng thái đầu tiên từ agent core hay chưa
    initialized: bool = False

    # Trạng thái kết nối theo ADR-0001: "online" | "degraded" | "offline"
    connectivity: str = "offline"

    # Kết nối server/service: giữ tương thích với code/test hiện có
    online: bool = False

    # Thời điểm monotonic lần cuối nhận telemetry hợp lệ
    last_telemetry_monotonic: Optional[float] = None

    # Ngưỡng quá hạn telemetry chuyển sang degraded (giây)
    stale_after_seconds: float = 30.0

    # Khóa thủ công từ phụ huynh (command.lock)
    manual_lock: bool = False

    # Mức cảnh báo: 0=ok, 1=10phút, 2=5phút, 3=1phút, 4=grace60s
    warning_level: int = 0

    # Hàng đợi yêu cầu offline (chưa gửi được lên server/service)
    offline_requests: List[Dict[str, Any]] = field(default_factory=list)

    # NT4: Lý do khóa/chặn (ReasonCode) và người đặt luật
    lock_reason: str = ""
    rule_owner: str = "Phụ huynh"
    last_block_target: str = ""
    last_block_explanation: str = ""

    # Icon tray có khả dụng không (QSystemTrayIcon.isSystemTrayAvailable())
    tray_available: bool = True

    # Tùy chọn lưu hàng đợi offline bền vững bằng SQLite
    queue_db_path: Optional[Path] = None
    queue_cipher: Optional[StorageCipher] = field(default=None, repr=False, compare=False)
    _store: Optional[OfflineRequestStore] = field(default=None, init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        if self.online and self.connectivity == "offline":
            self.connectivity = "online"
        if self.queue_db_path is not None:
            if self.queue_cipher is None:
                raise ValueError("A DPAPI-backed storage cipher is required for the offline request queue")
            self._store = OfflineRequestStore(Path(self.queue_db_path), self.queue_cipher)
            self.offline_requests = self._store.load_all()

    @property
    def degraded(self) -> bool:
        return self.connectivity == "degraded"

    def mark_online(self, now_monotonic: Optional[float] = None) -> None:
        self.online = True
        self.connectivity = "online"
        self.initialized = True
        if now_monotonic is not None:
            self.last_telemetry_monotonic = now_monotonic

    def mark_degraded(self) -> None:
        self.online = False
        self.connectivity = "degraded"

    def mark_offline(self) -> None:
        self.online = False
        self.connectivity = "offline"

    def check_staleness(self, now_monotonic: float) -> bool:
        """
        Kiểm tra telemetry quá hạn (ADR-0001).
        Nếu đã từng online nhưng quá `stale_after_seconds` chưa có tín hiệu mới → `degraded`.
        """
        if self.last_telemetry_monotonic is None:
            return False
        if (now_monotonic - self.last_telemetry_monotonic) > self.stale_after_seconds:
            self.mark_degraded()
            return True
        return False

    def record_block_event(
        self,
        reason_code: str,
        *,
        rule_owner: Optional[str] = None,
        target: str = "",
    ) -> str:
        """NT4: Lưu lý do chặn + người đặt luật (chỉ tên app hoặc tên miền cấp hai)."""
        if rule_owner:
            self.rule_owner = rule_owner
        self.lock_reason = reason_code
        self.last_block_target = target
        self.last_block_explanation = explain_reason_code(reason_code, self.rule_owner, target)
        return self.last_block_explanation

    def compute_warning_level(self) -> int:
        """
        Tính mức cảnh báo dựa trên remaining_seconds.
        Grace period (4) = 60 giây cuối sau khi quota hết.
        """
        s = self.remaining_seconds
        if s <= 0:
            return 4   # grace 60s — agent bắt đầu đếm ngược 60s rồi khóa
        elif s <= 60:
            return 3   # ≤ 1 phút
        elif s <= 300:
            return 2   # ≤ 5 phút
        elif s <= 600:
            return 1   # ≤ 10 phút
        return 0

    def add_offline_request(
        self,
        req_type: str,
        note: str,
        queued_at: str,
        *,
        payload: Optional[Dict[str, Any]] = None,
        request_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Thêm yêu cầu vào hàng đợi offline (và SQLite nếu đã cấu hình).
        req_type chuẩn: "time_extension" | "app_exception" | "false_positive"
        (tự ánh xạ tên cũ "app_unblock" / "false_block" để tương thích).
        """
        normalized_type = normalize_request_type(req_type)
        safe_payload = dict(payload or {})
        assert_nt2_clean(safe_payload)

        entry: Dict[str, Any] = {
            "request_id": request_id or str(uuid.uuid4()),
            "type": normalized_type,
            "note": note,
            "payload": safe_payload,
            "queued_at": queued_at,
        }
        assert_nt2_clean(entry)
        self.offline_requests.append(entry)
        if self._store is not None:
            self._store.add(entry)
        return entry

    def flush_offline_requests(self) -> List[Dict[str, Any]]:
        """
        Trả về toàn bộ hàng đợi rồi xóa — gọi khi reconnect.
        """
        pending = list(self.offline_requests)
        self.offline_requests.clear()
        if self._store is not None:
            self._store.clear()
        return pending

    def pending_requests(self) -> List[Dict[str, Any]]:
        """Snapshot pending submissions without removing durable entries."""
        return list(self.offline_requests)

    def acknowledge_request(self, request_id: str) -> None:
        """Remove only a request durably accepted by the service."""
        if self._store is not None:
            self._store.acknowledge(request_id)
        self.offline_requests[:] = [
            entry for entry in self.offline_requests if entry["request_id"] != request_id
        ]

    def pending_count(self) -> int:
        return len(self.offline_requests)

    def close(self) -> None:
        if self._store is not None:
            self._store.close()
            self._store = None
