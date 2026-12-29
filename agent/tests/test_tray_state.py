"""
agent/tests/test_tray_state.py
==============================
Unit tests cho C05 / B08 — Tray module & IPC (chạy được headless/offscreen).
Chạy với: QT_QPA_PLATFORM=offscreen python -m pytest agent/tests/test_tray_state.py -v
"""

from __future__ import annotations

import json
import os
import sys
import uuid
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

# Đảm bảo import từ root project
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agent.tray.ipc_client import (
    DEFAULT_WINDOWS_PIPE,
    FORBIDDEN_PAYLOAD_KEYS,
    IPCClient,
    IPCOfflineError,
    MAX_PAYLOAD_BYTES,
)
from agent.tray.models import TrayState, explain_reason_code, normalize_request_type


def _ipc_validator() -> Draft202012Validator:
    schemas_dir = ROOT / "contracts" / "schemas"
    ipc_schema = json.loads((schemas_dir / "ipc_message.schema.json").read_text(encoding="utf-8"))
    common_schema = json.loads((schemas_dir / "common.schema.json").read_text(encoding="utf-8"))
    registry = Registry().with_resource(common_schema["$id"], Resource.from_contents(common_schema))
    return Draft202012Validator(ipc_schema, registry=registry, format_checker=FormatChecker())


# ================================================================== #
#  Test Group 1: TrayState, Degraded & Durable Offline Queue           #
# ================================================================== #

class TestTrayState:
    def test_initial_values(self):
        """TrayState khởi tạo với giá trị mặc định hợp lệ và chưa initialized."""
        s = TrayState()
        assert s.remaining_seconds == 0
        assert s.quota_seconds == 0
        assert s.initialized is False
        assert s.online is False
        assert s.connectivity == "offline"
        assert s.manual_lock is False
        assert s.warning_level == 0
        assert s.offline_requests == []

    def test_warning_level_thresholds(self):
        """compute_warning_level() trả đúng mức tại từng ngưỡng 10/5/1 phút & grace."""
        s = TrayState()

        s.remaining_seconds = 3600
        assert s.compute_warning_level() == 0

        s.remaining_seconds = 600
        assert s.compute_warning_level() == 1

        s.remaining_seconds = 300
        assert s.compute_warning_level() == 2

        s.remaining_seconds = 60
        assert s.compute_warning_level() == 3

        s.remaining_seconds = 0
        assert s.compute_warning_level() == 4

        s.remaining_seconds = -10
        assert s.compute_warning_level() == 4

        # Tham số remaining_seconds override (ví dụ warning_remaining_seconds của schedule/category)
        s.remaining_seconds = 7200
        assert s.compute_warning_level() == 0
        assert s.compute_warning_level(600) == 1
        assert s.compute_warning_level(300) == 2
        assert s.compute_warning_level(60) == 3
        assert s.compute_warning_level(0) == 4

    def test_offline_queue_accumulate_and_normalize_types(self):
        """Yêu cầu offline tích lũy và chuẩn hóa tên loại về contract request.schema.json."""
        s = TrayState()
        s.add_offline_request("time_extension", "Xin thêm 30 phút", "2026-11-01T10:00:00Z")
        s.add_offline_request("app_unblock", "Mở game học toán", "2026-11-01T10:01:00Z")
        s.add_offline_request("false_block", "Báo chặn nhầm", "2026-11-01T10:02:00Z")
        assert s.pending_count() == 3
        assert [r["type"] for r in s.offline_requests] == [
            "time_extension",
            "app_exception",
            "false_positive",
        ]
        assert normalize_request_type("app_exception") == "app_exception"

    def test_offline_queue_no_forbidden_fields(self):
        """add_offline_request KHÔNG lưu window_title/URL/token — NT2."""
        s = TrayState()
        s.add_offline_request("false_positive", "Báo chặn nhầm", "2026-11-01T10:00:00Z")
        req = s.offline_requests[0]
        assert "request_id" in req
        assert "type" in req
        assert "note" in req
        assert "queued_at" in req
        for forbidden in FORBIDDEN_PAYLOAD_KEYS:
            assert forbidden not in req

        with pytest.raises(ValueError, match="NT2 violation"):
            s.add_offline_request(
                "false_positive",
                "Bad",
                "2026-11-01T10:00:00Z",
                payload={"url": "https://secret.example.test/private"},
            )

    def test_flush_offline_requests(self):
        """flush_offline_requests() trả về queue rồi xóa sạch."""
        s = TrayState()
        s.add_offline_request("time_extension", "note A", "2026-11-01T10:00:00Z")
        s.add_offline_request("app_exception", "note B", "2026-11-01T10:01:00Z")
        flushed = s.flush_offline_requests()
        assert len(flushed) == 2
        assert s.pending_count() == 0

    def test_sqlite_offline_queue_survives_restart(self, tmp_path: Path):
        """Yêu cầu offline lưu SQLite không bị mất khi Tray khởi động lại."""
        db_file = tmp_path / "tray_queue.sqlite"
        s1 = TrayState(queue_db_path=db_file)
        added = s1.add_offline_request(
            "time_extension",
            "Cần thêm 15 phút làm bài",
            "2026-12-03T08:00:00Z",
            payload={"amount_seconds": 900, "local_date": "2026-12-03"},
        )
        s1.close()

        s2 = TrayState(queue_db_path=db_file)
        try:
            assert s2.pending_count() == 1
            assert s2.offline_requests[0]["request_id"] == added["request_id"]
            assert s2.offline_requests[0]["payload"]["amount_seconds"] == 900
            flushed = s2.flush_offline_requests()
            assert len(flushed) == 1
        finally:
            s2.close()

        s3 = TrayState(queue_db_path=db_file)
        try:
            assert s3.pending_count() == 0
        finally:
            s3.close()

    def test_degraded_staleness_transition_adr0001(self):
        """Telemetry quá hạn > stale_after_seconds chuyển trạng thái sang degraded."""
        s = TrayState(stale_after_seconds=30.0)
        s.mark_online(now_monotonic=100.0)
        assert s.online is True
        assert s.connectivity == "online"
        assert s.degraded is False

        assert s.check_staleness(125.0) is False
        assert s.connectivity == "online"

        assert s.check_staleness(131.0) is True
        assert s.connectivity == "degraded"
        assert s.degraded is True
        assert s.online is False

    def test_manual_lock_and_nt4_reason_owner_explanation(self):
        """NT4: mọi thông báo khóa/chặn đều có lý do + người đặt luật."""
        s = TrayState()
        s.manual_lock = True
        explanation = s.record_block_event(
            "APP_BLOCKED",
            rule_owner="Mẹ Lan",
            target="sample-game.exe",
        )
        assert s.manual_lock is True
        assert s.lock_reason == "APP_BLOCKED"
        assert "Mẹ Lan" in explanation
        assert "sample-game.exe" in explanation
        assert "chặn" in explanation.lower()

        generic = explain_reason_code("OUTSIDE_SCHEDULE", "Bố Nam")
        assert "Bố Nam" in generic
        assert "ngoài khung giờ" in generic


# ================================================================== #
#  Test Group 2: IPCClient — NT2, Schema & Windows Pipe                #
# ================================================================== #

class TestIPCClientNT2:
    def test_forbidden_keys_rejected_recursively(self):
        """build_message() chặn đệ quy mọi key vi phạm NT2 kể cả token và nested dict."""
        client = IPCClient(mock=True)
        for forbidden in ["window_title", "url", "screenshot", "keylog", "device_token", "access_token"]:
            with pytest.raises(ValueError, match="NT2 violation"):
                client.build_message("telemetry.sample", {forbidden: "secret"})
            with pytest.raises(ValueError, match="NT2 violation"):
                client.build_message("telemetry.sample", {"nested": {forbidden: "secret"}})

    def test_payload_size_bound_enforced(self):
        """Gói IPC vượt quá 4096 byte phải bị từ chối."""
        client = IPCClient(mock=True)
        with pytest.raises(ValueError, match=str(MAX_PAYLOAD_BYTES)):
            client.build_message("status.get", {"blob": "x" * 5000})

    def test_valid_telemetry_and_contract_messages_match_json_schema(self):
        """Envelope IPC khớp contracts/schemas/ipc_message.schema.json."""
        validator = _ipc_validator()
        client = IPCClient(mock=True)

        telemetry = client.build_message(
            "telemetry.sample",
            {
                "sampled_at": "2026-12-03T08:00:00Z",
                "monotonic_ms": 12000,
                "session_active": True,
                "locked": False,
                "sleeping": False,
                "idle_seconds": 5,
                "foreground_executable": "scratch.exe",
            },
        )
        assert list(validator.iter_errors(telemetry)) == []

        req = client.build_request_submit("time_extension", "Xin thêm 15 phút làm bài")
        assert list(validator.iter_errors(req)) == []
        assert req["payload"]["request_type"] == "time_extension"

        cmd_res = client.build_command_result(
            str(uuid.uuid4()), "executed", "TRAY_LOCK_DISPLAYED"
        )
        assert list(validator.iter_errors(cmd_res)) == []

    def test_unknown_message_type_rejected(self):
        client = IPCClient(mock=True)
        with pytest.raises(ValueError, match="Unknown message_type"):
            client.build_message("unknown.type", {})

    def test_offline_raises_ipc_offline_error(self):
        client = IPCClient(mock=True)
        with pytest.raises(IPCOfflineError):
            client.receive()

    def test_windows_named_pipe_missing_server_raises_offline(self):
        """Kết nối tới Named Pipe không tồn tại phải chuyển sang IPCOfflineError gọn gàng."""
        client = IPCClient(
            socket_path=rf"\\.\pipe\OgkNonExistentTestPipe_{uuid.uuid4().hex}",
            mock=False,
            timeout_seconds=0.1,
        )
        assert client.is_windows_pipe is True
        assert DEFAULT_WINDOWS_PIPE.startswith("\\\\.\\pipe\\")
        with pytest.raises(IPCOfflineError):
            client.send("status.get", {"ping": True})

    def test_mock_inject_response_and_command_lock(self):
        client = IPCClient(mock=True)
        lock_msg = {
            "schema_version": 1,
            "message_id": str(uuid.uuid4()),
            "sent_at": "2026-11-01T10:00:00Z",
            "session_id": 1,
            "child_sid": "S-1-5-21-0-0-0-1001",
            "message_type": "command.lock",
            "payload": {"reason_code": "MANUAL_LOCK", "rule_owner": "Phụ huynh"},
        }
        client.inject_mock_response(lock_msg)
        received = client.receive()
        assert received["message_type"] == "command.lock"
        assert received["payload"]["reason_code"] == "MANUAL_LOCK"


# ================================================================== #
#  Test Group 3: Tray Availability Guard & Offscreen UI Logic         #
# ================================================================== #

class TestTrayAvailabilityAndOffscreenApp:
    def test_fail_stop_guard_when_tray_unavailable(self):
        """NT1 / F5.7: isSystemTrayAvailable=False phát stop_requested và trả về False."""
        from agent.tray import app as tray_app

        received: list[str] = []
        slot = lambda reason: received.append(reason)
        tray_app._stop_emitter.stop_requested.connect(slot)
        try:
            assert tray_app.ensure_tray_available(lambda: False) is False
            assert "tray_unavailable" in received
            assert tray_app.ensure_tray_available(lambda: True) is True
            # Qt6 guard: calling default ensure_tray_available() without QApplication must never segfault
            from PySide6.QtWidgets import QApplication
            if QApplication.instance() is None:
                assert tray_app.ensure_tray_available() is False
        finally:
            tray_app._stop_emitter.stop_requested.disconnect(slot)

    def test_domain_extractor_rejects_full_urls_nt2(self):
        """NT2: Form báo chặn nhầm từ chối URL đầy đủ, chỉ nhận tên miền."""
        from agent.tray import app as tray_app

        assert tray_app._extract_second_level_domain("library.example.test") == "library.example.test"
        assert tray_app._extract_second_level_domain("https://library.example.test/book?id=1") is None
        assert tray_app._extract_second_level_domain("library.example.test/path") is None

    def test_offscreen_tray_app_lifecycle_no_false_startup_lock(self):
        """
        Kiểm tra OgkTrayApp offscreen:
        - Khởi động khi chưa nhận telemetry KHÔNG tự phát cảnh báo hết giờ giả.
        - Nhận telemetry.sample → chuyển online, flush hàng đợi offline.
        - Nhận command.lock → bật manual_lock + gửi ACK command.result.
        """
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        from agent.tray import app as tray_app

        state = TrayState()
        state.add_offline_request("time_extension", "Xin thêm 15p", "2026-12-03T08:00:00Z")
        ipc = IPCClient(mock=True)

        existing = QApplication.instance()
        if existing is None:
            app_obj = tray_app.OgkTrayApp(
                state=state,
                ipc=ipc,
                enable_background_ipc=False,
                tray_availability_check=lambda: True,
            )
            try:
                # Chưa initialized: _tick không được tự kích hoạt warning level 4
                app_obj._tick()
                assert app_obj._warned == set()
                assert app_obj._grace_secs == 0
                assert app_obj._blocking_dialog is None

                # Nhận telemetry hợp lệ → online + flush offline queue
                app_obj.handle_ipc_message(
                    {
                        "message_type": "telemetry.sample",
                        "payload": {
                            "quota_seconds": 7200,
                            "remaining_seconds": 600,
                            "rule_owner": "Mẹ Hoa",
                        },
                    }
                )
                assert state.online is True
                assert state.initialized is True
                assert state.pending_count() == 0
                assert len(ipc.mock_sent_messages) == 1
                assert ipc.mock_sent_messages[0]["message_type"] == "request.submit"

                # _tick tại <= 10 phút phát cảnh báo mức 1 và hiển thị toast banner nổi
                app_obj._tick()
                assert 1 in app_obj._warned
                assert app_obj._toast_banner is not None
                assert app_obj._toast_banner.isVisible() is True
                assert "10 phút" in app_obj._toast_banner._title_lbl.text()

                # Xuống 5 phút (qua warning_remaining_seconds + schedule limit) -> menu & cảnh báo đồng bộ
                app_obj.handle_ipc_message(
                    {
                        "message_type": "telemetry.sample",
                        "payload": {
                            "quota_seconds": 7200,
                            "remaining_seconds": 3600,
                            "warning_remaining_seconds": 300,
                            "remaining_limit_source": "schedule",
                            "rule_owner": "Mẹ Hoa",
                        },
                    }
                )
                app_obj._update_menu()
                assert "00:05:00" in app_obj._time_action.text()
                assert "hết khung giờ" in app_obj._time_action.text()
                assert app_obj._rearm_warnings_for_level is not None
                app_obj._show_warning(2)
                app_obj._warned.add(2)
                assert "5 phút" in app_obj._toast_banner._title_lbl.text()

                # Khi phụ huynh cộng thêm giờ (từ 1 phút lên 6 phút, level giảm 3->1),
                # _rearm_warnings_for_level phải mở khóa lại mức 2 & 3 để lần sau vẫn báo.
                app_obj._warned.update({1, 2, 3})
                app_obj._rearm_warnings_for_level(1)
                assert app_obj._warned == {1}
                app_obj._rearm_warnings_for_level(0)
                assert app_obj._warned == set()

                # Nhận command.lock → manual_lock + ghi nhận NT4 + gửi command.result
                cmd_id = str(uuid.uuid4())
                app_obj.handle_ipc_message(
                    {
                        "message_type": "command.lock",
                        "payload": {
                            "command_id": cmd_id,
                            "reason_code": "MANUAL_LOCK",
                            "rule_owner": "Bố Minh",
                        },
                    }
                )
                assert state.manual_lock is True
                assert "Bố Minh" in state.last_block_explanation
                assert any(m["message_type"] == "command.result" for m in ipc.mock_sent_messages)

                # Mất IPC sau khi đã initialized → chuyển degraded (không giả online)
                app_obj._handle_ipc_offline("pipe closed")
                assert state.connectivity == "degraded"
            finally:
                app_obj._hide_blocking()
                app_obj.shutdown()
        else:
            # Nếu QApplication đã tồn tại trong cùng pytest process, kiểm tra TrayState/guard trực tiếp
            assert tray_app.ensure_tray_available(lambda: True) is True
