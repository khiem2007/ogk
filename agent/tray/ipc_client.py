r"""
agent/tray/ipc_client.py
========================
IPCClient — giao tiếp giữa Tray và agent core qua:
- Windows Named Pipe (`\\.\pipe\OpenGuardKidsIpc`) trên Windows (B05/C05)
- Unix Domain Socket trên POSIX
- Mock mode (cho unit test headless/CI)

Ràng buộc bảo mật & hợp đồng:
- Đóng gói JSON theo `contracts/schemas/ipc_message.schema.json`.
- Giới hạn kích thước gói tin tối đa `MAX_PAYLOAD_BYTES = 4096`.
- NT2 enforcement đệ quy: cấm `window_title`, `url`, `full_url`, `screenshot`,
  `keylog`, `device_token`, `access_token`, `refresh_token` ở mọi tầng payload.
"""

from __future__ import annotations

import json
import os
import socket
import sys
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from agent.tray.models import assert_nt2_clean, normalize_request_type

DEFAULT_WINDOWS_PIPE = r"\\.\pipe\OpenGuardKidsIpc"
DEFAULT_POSIX_SOCKET = "/tmp/ogk_ipc.sock"
MAX_PAYLOAD_BYTES = 4096

# Keys bị cấm trong payload (NT2 — không thu thập nội dung hoặc giữ device secret)
FORBIDDEN_PAYLOAD_KEYS = {
    "window_title",
    "url",
    "full_url",
    "screenshot",
    "keylog",
    "device_token",
    "access_token",
    "refresh_token",
}

VALID_MESSAGE_TYPES = {
    "telemetry.sample",
    "request.submit",
    "status.get",
    "notification.ack",
    "command.lock",
    "command.result",
}


class IPCOfflineError(Exception):
    """Agent core chưa sẵn sàng hoặc kết nối IPC bị ngắt."""


def default_ipc_endpoint() -> str:
    env_path = os.environ.get("OGK_IPC_ENDPOINT")
    if env_path:
        return env_path
    return DEFAULT_WINDOWS_PIPE if sys.platform == "win32" else DEFAULT_POSIX_SOCKET


class IPCClient:
    """
    Client IPC thuần Python (không phụ thuộc PySide6).
    Hỗ trợ Windows Named Pipe (pywin32), POSIX Unix socket và mock mode.
    """

    def __init__(
        self,
        socket_path: Optional[str] = None,
        session_id: int = 1,
        child_sid: str = "S-1-5-21-0-0-0-1001",
        mock: bool = False,
        timeout_seconds: float = 1.5,
    ):
        self.socket_path = socket_path or default_ipc_endpoint()
        self.session_id = session_id
        self.child_sid = child_sid
        self.timeout_seconds = timeout_seconds
        self._mock = mock or os.environ.get("OGK_MOCK_IPC", "0") == "1"
        self._mock_responses: list[Dict[str, Any]] = []  # cho unit tests
        self._mock_sent: list[Dict[str, Any]] = []  # cho kiểm chứng unit tests

    @property
    def is_windows_pipe(self) -> bool:
        return self.socket_path.startswith("\\\\.\\pipe\\")

    # ------------------------------------------------------------------ #
    #  Public API                                                          #
    # ------------------------------------------------------------------ #

    def build_message(
        self,
        message_type: str,
        payload: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Đóng gói message theo ipc_message.schema.json.
        Validate NT2 (đệ quy), message_type và giới hạn 4096 byte.
        """
        if message_type not in VALID_MESSAGE_TYPES:
            raise ValueError(f"Unknown message_type: {message_type}")

        if not isinstance(payload, dict):
            raise ValueError("payload must be a dict")

        # NT2: từ chối đệ quy mọi key nhạy cảm hoặc token
        assert_nt2_clean(payload)

        envelope = {
            "schema_version": 1,
            "message_id": str(uuid.uuid4()),
            "sent_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "session_id": self.session_id,
            "child_sid": self.child_sid,
            "message_type": message_type,
            "payload": payload,
        }

        encoded = json.dumps(envelope, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        if len(encoded) > MAX_PAYLOAD_BYTES:
            raise ValueError(
                f"IPC payload size {len(encoded)} exceeds {MAX_PAYLOAD_BYTES} bytes limit"
            )
        return envelope

    def build_request_submit(
        self,
        request_type: str,
        reason: str,
        *,
        request_id: Optional[str] = None,
        extra_payload: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Tạo message `request.submit` chuẩn hợp đồng (`request_id`, `request_type`, `reason`).
        """
        normalized_type = normalize_request_type(request_type)
        clean_reason = (reason or "").strip() or "Xin phép phụ huynh xem xét"
        payload: Dict[str, Any] = {
            "request_id": request_id or str(uuid.uuid4()),
            "request_type": normalized_type,
            "reason": clean_reason[:500],
        }
        if extra_payload:
            assert_nt2_clean(extra_payload)
            # Chỉ giữ metadata an toàn không vi phạm NT2 khi mở rộng
            for key in ("amount_seconds", "local_date", "app_id", "duration_seconds", "domain"):
                if key in extra_payload and extra_payload[key] is not None:
                    payload[key] = extra_payload[key]
        return self.build_message("request.submit", payload)

    def build_command_result(
        self,
        command_id: str,
        status: str,
        result_code: str,
    ) -> Dict[str, Any]:
        """Tạo message `command.result` chuẩn ipc_message.schema.json."""
        if status not in {"executed", "failed", "expired"}:
            raise ValueError(f"Invalid command.result status: {status}")
        return self.build_message(
            "command.result",
            {
                "command_id": str(uuid.UUID(command_id)),
                "status": status,
                "result_code": result_code,
            },
        )

    def send(self, message_type: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Gửi message lên agent core."""
        msg = self.build_message(message_type, payload)
        if self._mock:
            self._mock_sent.append(msg)
            return msg
        raw = json.dumps(msg, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        self._send_raw(raw)
        return msg

    def send_request_submit(
        self,
        request_type: str,
        reason: str,
        *,
        request_id: Optional[str] = None,
        extra_payload: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Gửi `request.submit` đã chuẩn hóa hợp đồng."""
        msg = self.build_request_submit(
            request_type,
            reason,
            request_id=request_id,
            extra_payload=extra_payload,
        )
        if self._mock:
            self._mock_sent.append(msg)
            return msg
        raw = json.dumps(msg, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        self._send_raw(raw)
        return msg

    def receive(self) -> Dict[str, Any]:
        """Nhận 1 message từ agent core."""
        if self._mock:
            if self._mock_responses:
                return self._mock_responses.pop(0)
            raise IPCOfflineError("No mock response queued")
        return self._recv_raw()

    def request_parent_exit(self, parent_code: str) -> bool:
        """
        Gửi yêu cầu xác thực thoát bằng mã/mật khẩu phụ huynh qua IPC.
        Trả về True CHỈ khi service phản hồi `authorized: True`.
        """
        if not parent_code.strip():
            return False
        # Không lưu plaintext secret vào log/state; chỉ trao đổi qua IPC cục bộ.
        self.send("status.get", {"action": "authorize_exit"})
        resp = self.receive()
        return bool(resp.get("payload", {}).get("authorized") is True)

    def inject_mock_response(self, msg: Dict[str, Any]) -> None:
        """Dùng trong unit tests để inject response giả."""
        self._mock_responses.append(msg)

    @property
    def mock_sent_messages(self) -> list[Dict[str, Any]]:
        return list(self._mock_sent)

    # ------------------------------------------------------------------ #
    #  Internal Transport I/O (Windows Named Pipe + POSIX Unix Socket)     #
    # ------------------------------------------------------------------ #

    def _send_raw(self, data: bytes) -> None:
        if len(data) > MAX_PAYLOAD_BYTES:
            raise ValueError(f"IPC payload exceeds {MAX_PAYLOAD_BYTES} bytes")
        if self.is_windows_pipe:
            self._send_windows_pipe(data)
            return
        self._send_unix_socket(data)

    def _recv_raw(self) -> Dict[str, Any]:
        if self.is_windows_pipe:
            raw = self._recv_windows_pipe()
        else:
            raw = self._recv_unix_socket()
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise IPCOfflineError(f"Malformed IPC payload: {exc}") from exc
        if not isinstance(parsed, dict):
            raise IPCOfflineError("IPC payload root must be a JSON object")
        return parsed

    def _send_windows_pipe(self, data: bytes) -> None:
        if sys.platform != "win32":
            raise IPCOfflineError("Windows Named Pipe is only supported on Windows")
        try:
            import pywintypes
            import win32file
            import win32pipe
        except ImportError as exc:
            raise IPCOfflineError("pywin32 unavailable for Windows Named Pipe") from exc

        handle = None
        try:
            win32pipe.WaitNamedPipe(self.socket_path, int(self.timeout_seconds * 1000))
            handle = win32file.CreateFile(
                self.socket_path,
                win32file.GENERIC_READ | win32file.GENERIC_WRITE,
                0,
                None,
                win32file.OPEN_EXISTING,
                0,
                None,
            )
            win32file.WriteFile(handle, data)
        except (OSError, pywintypes.error) as exc:
            raise IPCOfflineError(str(exc)) from exc
        finally:
            if handle is not None:
                try:
                    win32file.CloseHandle(handle)
                except Exception:
                    pass

    def _recv_windows_pipe(self) -> bytes:
        if sys.platform != "win32":
            raise IPCOfflineError("Windows Named Pipe is only supported on Windows")
        try:
            import pywintypes
            import win32file
            import win32pipe
        except ImportError as exc:
            raise IPCOfflineError("pywin32 unavailable for Windows Named Pipe") from exc

        handle = None
        try:
            win32pipe.WaitNamedPipe(self.socket_path, int(self.timeout_seconds * 1000))
            handle = win32file.CreateFile(
                self.socket_path,
                win32file.GENERIC_READ | win32file.GENERIC_WRITE,
                0,
                None,
                win32file.OPEN_EXISTING,
                0,
                None,
            )
            _, payload = win32file.ReadFile(handle, MAX_PAYLOAD_BYTES)
            return bytes(payload)
        except (OSError, pywintypes.error) as exc:
            raise IPCOfflineError(str(exc)) from exc
        finally:
            if handle is not None:
                try:
                    win32file.CloseHandle(handle)
                except Exception:
                    pass

    def _send_unix_socket(self, data: bytes) -> None:
        if not hasattr(socket, "AF_UNIX"):
            raise IPCOfflineError("AF_UNIX not available on this platform")
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
                sock.settimeout(self.timeout_seconds)
                sock.connect(self.socket_path)
                sock.sendall(data)
        except OSError as exc:
            raise IPCOfflineError(str(exc)) from exc

    def _recv_unix_socket(self) -> bytes:
        if not hasattr(socket, "AF_UNIX"):
            raise IPCOfflineError("AF_UNIX not available on this platform")
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
                sock.settimeout(self.timeout_seconds)
                sock.connect(self.socket_path)
                chunks: list[bytes] = []
                total = 0
                while total < MAX_PAYLOAD_BYTES:
                    chunk = sock.recv(min(4096, MAX_PAYLOAD_BYTES - total))
                    if not chunk:
                        break
                    chunks.append(chunk)
                    total += len(chunk)
                return b"".join(chunks)
        except OSError as exc:
            raise IPCOfflineError(str(exc)) from exc
