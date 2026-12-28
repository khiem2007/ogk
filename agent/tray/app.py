"""
agent/tray/app.py
=================
OgkTrayApp — ứng dụng PySide6 chạy trong phiên người dùng của trẻ (C05 / B08).

Kiến trúc:
- QSystemTrayIcon luôn hiển thị công khai (NT1 / F5.7): nếu không hiển thị được
  khay hệ thống → phát tín hiệu dừng an toàn và thoát, KHÔNG chạy ẩn.
- QTimer (1s) cập nhật đếm ngược, kiểm tra telemetry quá hạn (ADR-0001 `degraded`),
  phát cảnh báo không chặn (non-blocking) tại 10 / 5 / 1 phút và grace 60 giây.
- Worker nền (`QThread`) thực hiện poll IPC để UI không bao giờ bị treo khi
  dịch vụ Windows tạm ngắt kết nối.
- RequestDialog gửi đúng hợp đồng `time_extension` | `app_exception` | `false_positive`
  và tự động lưu hàng đợi cục bộ (nhãn "Chưa gửi (N)") khi offline.
- BlockingDialog & thông báo chặn tuân thủ NT4: luôn hiển thị LÝ DO và NGƯỜI ĐẶT LUẬT.
- NT2: tuyệt đối không hiển thị/gửi `window_title`, URL đầy đủ, screenshot hay token.
"""

from __future__ import annotations

import os
import logging
import re
import sys
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Optional

from PySide6.QtCore import QObject, Qt, QThread, QTimer, Signal, Slot
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QSystemTrayIcon,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from agent.tray.ipc_client import IPCClient, IPCOfflineError
from agent.tray.models import TrayState, explain_reason_code

_DOMAIN_ONLY_RE = re.compile(
    r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$"
)


# ------------------------------------------------------------------ #
#  Helpers & Fail-stop Guard                                           #
# ------------------------------------------------------------------ #

def _fmt_seconds(secs: int) -> str:
    """Chuyển giây → 'HH:MM:SS'."""
    if secs <= 0:
        return "00:00:00"
    h, rem = divmod(secs, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def _make_icon(color: str = "#4CAF50") -> QIcon:
    """Tạo icon tray đơn giản không cần file PNG ngoài (hỗ trợ headless/CI)."""
    px = QPixmap(32, 32)
    px.fill(QColor(color))
    return QIcon(px)


def _extract_second_level_domain(raw: str) -> Optional[str]:
    """
    NT2: Chỉ chấp nhận tên miền thuần (ví dụ `library.example.test`), từ chối URL đầy đủ.
    """
    cleaned = raw.strip().lower().rstrip(".")
    if not cleaned or "://" in cleaned or "/" in cleaned or "?" in cleaned or "#" in cleaned:
        return None
    return cleaned if _DOMAIN_ONLY_RE.fullmatch(cleaned) else None


class _StopSignalEmitter(QObject):
    stop_requested = Signal(str)  # reason string


_stop_emitter = _StopSignalEmitter()


def ensure_tray_available(
    availability_check: Optional[Callable[[], bool]] = None,
) -> bool:
    """
    NT1 / F5.7 guard: nếu hệ thống không thể hiển thị icon khay,
    phát tín hiệu `tray_unavailable` để agent tự dừng an toàn (không chạy ẩn).
    """
    checker = availability_check or QSystemTrayIcon.isSystemTrayAvailable
    if not checker():
        _stop_emitter.stop_requested.emit("tray_unavailable")
        return False
    return True


# ------------------------------------------------------------------ #
#  Background IPC Poller (không chặn Qt main thread)                   #
# ------------------------------------------------------------------ #

class _IPCPollWorker(QObject):
    message_received = Signal(dict)
    ipc_offline = Signal(str)

    def __init__(self, ipc: IPCClient) -> None:
        super().__init__()
        self._ipc = ipc

    @Slot()
    def poll_once(self) -> None:
        try:
            msg = self._ipc.receive()
            self.message_received.emit(msg)
        except IPCOfflineError as exc:
            self.ipc_offline.emit(str(exc))
        except Exception as exc:
            # An uncaught native/decoder failure otherwise leaves the owner's
            # single-flight poll flag set forever, with a healthy Qt event loop
            # but no further telemetry. Release it via the normal error signal.
            logging.warning('ipc_poll_failed kind=%s',type(exc).__name__)
            self.ipc_offline.emit(type(exc).__name__)


# ------------------------------------------------------------------ #
#  RequestDialog — xin thêm giờ / xin mở app / báo chặn nhầm          #
# ------------------------------------------------------------------ #

class RequestDialog(QDialog):
    """
    Cửa sổ gửi yêu cầu lên phụ huynh (NT3).
    Loại yêu cầu chuẩn `request.schema.json`:
    - `time_extension`: Xin thêm giờ (kèm số phút & local_date)
    - `app_exception`: Xin mở ứng dụng (kèm tên/mã app)
    - `false_positive`: Báo trang bị chặn nhầm (chỉ tên miền, từ chối URL đầy đủ)
    """

    def __init__(self, state: TrayState, ipc: IPCClient, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.state = state
        self.ipc = ipc
        self._req_type = "time_extension"
        self._type_buttons: Dict[str, QPushButton] = {}
        self.setWindowTitle("Gửi yêu cầu cho bố/mẹ")
        self.setMinimumWidth(400)
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        btn_row = QHBoxLayout()
        for label, rtype in [
            ("⏱ Xin thêm giờ", "time_extension"),
            ("📱 Xin mở app", "app_exception"),
            ("🚫 Báo chặn nhầm", "false_positive"),
        ]:
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.clicked.connect(lambda _checked, t=rtype: self._select_type(t))
            btn_row.addWidget(btn)
            self._type_buttons[rtype] = btn
        self._type_buttons["time_extension"].setChecked(True)
        layout.addLayout(btn_row)

        # Tham số có cấu trúc theo loại yêu cầu (không thu URL đầy đủ / title)
        self._minutes_lbl = QLabel("Số phút xin thêm (5–120 phút):")
        self._minutes_spin = QSpinBox()
        self._minutes_spin.setRange(5, 120)
        self._minutes_spin.setSingleStep(5)
        self._minutes_spin.setValue(20)
        layout.addWidget(self._minutes_lbl)
        layout.addWidget(self._minutes_spin)

        self._target_lbl = QLabel("Tên miền bị chặn nhầm (chỉ tên miền, không dán URL):")
        self._target_input = QLineEdit()
        self._target_input.setPlaceholderText("Ví dụ: library.example.test hoặc sample-game.exe")
        self._target_lbl.setVisible(False)
        self._target_input.setVisible(False)
        layout.addWidget(self._target_lbl)
        layout.addWidget(self._target_input)

        layout.addWidget(QLabel("Lý do gửi cho bố/mẹ:"))
        self._note = QTextEdit()
        self._note.setMaximumHeight(80)
        self._note.setPlaceholderText("Ví dụ: Con cần thêm 20 phút để làm bài tập nhóm.")
        layout.addWidget(self._note)

        self._status_lbl = QLabel("")
        self._status_lbl.setWordWrap(True)
        layout.addWidget(self._status_lbl)

        send_btn = QPushButton("Gửi yêu cầu")
        send_btn.clicked.connect(self._submit)
        layout.addWidget(send_btn)

    def _select_type(self, req_type: str) -> None:
        self._req_type = req_type
        for key, btn in self._type_buttons.items():
            btn.setChecked(key == req_type)
        is_time = req_type == "time_extension"
        self._minutes_lbl.setVisible(is_time)
        self._minutes_spin.setVisible(is_time)
        self._target_lbl.setVisible(not is_time)
        self._target_input.setVisible(not is_time)
        if req_type == "app_exception":
            self._target_lbl.setText("Tên ứng dụng cần mở (vd: scratch.exe):")
        elif req_type == "false_positive":
            self._target_lbl.setText("Tên miền bị chặn nhầm (chỉ tên miền, không nhập URL):")

    def _build_structured_payload(self) -> Optional[Dict[str, Any]]:
        if self._req_type == "time_extension":
            return {
                "amount_seconds": int(self._minutes_spin.value()) * 60,
                "local_date": datetime.now().date().isoformat(),
            }
        if self._req_type == "app_exception":
            target = self._target_input.text().strip()
            if not target:
                self._status_lbl.setText("⚠️ Vui lòng nhập tên ứng dụng cần mở.")
                return None
            return {
                "app_id": str(uuid.uuid5(uuid.NAMESPACE_DNS, target.lower())),
                "duration_seconds": 1800,
            }
        domain = _extract_second_level_domain(self._target_input.text())
        if not domain:
            self._status_lbl.setText(
                "⚠️ Chỉ nhập tên miền thuần (vd: library.example.test), không nhập URL đầy đủ (NT2)."
            )
            return None
        return {"domain": domain}

    def _submit(self) -> None:
        reason = self._note.toPlainText().strip() or "Xin bố/mẹ xem xét giúp con."
        extra = self._build_structured_payload()
        if extra is None:
            return

        req_id = str(uuid.uuid4())
        queued_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        try:
            if self.state.connectivity != 'online':
                raise IPCOfflineError('Request awaits the server connection')
            self.ipc.send_request_submit(
                self._req_type,
                reason,
                request_id=req_id,
                extra_payload=extra,
            )
            self._status_lbl.setText("✅ Đã gửi yêu cầu. Chờ bố/mẹ duyệt.")
        except IPCOfflineError:
            self.state.add_offline_request(
                self._req_type,
                reason,
                queued_at,
                payload=extra,
                request_id=req_id,
            )
            n = self.state.pending_count()
            self._status_lbl.setText(
                f"📶 Chưa gửi ({n}) — yêu cầu đã lưu tạm và sẽ tự gửi khi kết nối lại."
            )


# ------------------------------------------------------------------ #
#  BlockingDialog — hiển thị lý do & người đặt luật (NT1 + NT4)       #
# ------------------------------------------------------------------ #

class BlockingDialog(QDialog):
    """
    Dialog hiển thị khi hết giờ hoặc có lệnh khóa thủ công.
    NT1: Ngôn ngữ cấp 1 thân thiện, không dọa nạt.
    NT4: Luôn nêu rõ lý do và người đặt luật.
    """

    def __init__(
        self,
        reason_code: str = "",
        rule_owner: str = "Phụ huynh",
        target: str = "",
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.setWindowTitle("OpenGuard Kids")
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.WindowStaysOnTopHint)
        self.setWindowFlag(Qt.WindowType.WindowCloseButtonHint, False)
        self.setMinimumSize(420, 320)
        self._build_ui(reason_code, rule_owner, target)

    def _build_ui(self, reason_code: str, rule_owner: str, target: str) -> None:
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        icon_lbl = QLabel("🔒")
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_lbl.setStyleSheet("font-size: 64px;")
        layout.addWidget(icon_lbl)

        explanation = explain_reason_code(reason_code, rule_owner, target)
        msg = QLabel(f"{explanation}\n\nHãy hỏi {rule_owner or 'bố/mẹ'} để mở khóa hoặc xin thêm giờ nhé.")
        msg.setAlignment(Qt.AlignmentFlag.AlignCenter)
        msg.setWordWrap(True)
        msg.setStyleSheet("font-size: 16px;")
        layout.addWidget(msg)

        if reason_code:
            code_lbl = QLabel(f"Mã lý do: {reason_code} · Người đặt luật: {rule_owner or 'Phụ huynh'}")
            code_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            code_lbl.setStyleSheet("font-size: 12px; color: #555;")
            layout.addWidget(code_lbl)


# ------------------------------------------------------------------ #
#  InfoTabsDialog — "Phần mềm này làm gì?" + "Hôm nay em dùng gì"     #
# ------------------------------------------------------------------ #

class InfoTabsDialog(QDialog):
    """
    NT1 / NT5: Giải thích minh bạch bằng ngôn ngữ cấp 1 và tổng quan sử dụng hôm nay.
    """

    def __init__(self, state: TrayState, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setWindowTitle("OpenGuard Kids — Minh bạch với em")
        self.setMinimumSize(500, 380)
        tabs = QTabWidget()

        tab1 = QWidget()
        t1_layout = QVBoxLayout(tab1)
        txt = QLabel(
            "<h3>Phần mềm này làm gì?</h3>"
            "<p>Phần mềm <b>OpenGuard Kids</b> giúp bố/mẹ và em cùng thống nhất giờ dùng máy tính.</p>"
            "<ul>"
            "<li>Phần mềm đếm thời gian em dùng máy và nhắc trước 10 phút, 5 phút và 1 phút.</li>"
            "<li>Khi hết giờ, máy sẽ cho em <b>60 giây</b> lưu bài rồi mới khóa lại.</li>"
            "<li>Em luôn có thể bấm <b>Xin thêm giờ</b> hoặc <b>Báo chặn nhầm</b> để trao đổi với bố/mẹ.</li>"
            "<li>Phần mềm <b>KHÔNG xem</b> màn hình, không đọc tin nhắn, không lưu nội dung gõ hay địa chỉ web chi tiết.</li>"
            "<li>Các trang học tập quan trọng và Tổng đài 111 luôn được bảo vệ, không bị chặn.</li>"
            "</ul>"
            "<p><small>Phần mềm luôn hiện biểu tượng ở góc màn hình và không chạy ẩn.</small></p>"
        )
        txt.setWordWrap(True)
        txt.setTextFormat(Qt.TextFormat.RichText)
        t1_layout.addWidget(txt)
        tabs.addTab(tab1, "📖 Phần mềm này làm gì?")

        tab2 = QWidget()
        t2_layout = QVBoxLayout(tab2)
        used = max(0, state.quota_seconds - state.remaining_seconds)
        used_str = _fmt_seconds(used)
        quota_str = _fmt_seconds(state.quota_seconds)
        conn_text = {
            "online": "🟢 Đang kết nối dịch vụ bình thường.",
            "degraded": "🟡 Chế độ degraded (dịch vụ tạm ngắt — không bịa thời gian ứng dụng).",
            "offline": "🔴 Ngoại tuyến (yêu cầu sẽ được lưu tạm để gửi sau).",
        }.get(state.connectivity, "🔴 Ngoại tuyến.")
        block_line = (
            f"<p><b>Thông báo chặn gần nhất:</b> {state.last_block_explanation}</p>"
            if state.last_block_explanation
            else ""
        )
        summary = QLabel(
            f"<h3>Hôm nay em đã dùng:</h3>"
            f"<p>🕐 <b>{used_str}</b> / {quota_str} (hạn mức)</p>"
            f"<p>{conn_text}</p>"
            f"<p>📩 Yêu cầu chưa gửi: <b>{state.pending_count()}</b></p>"
            f"{block_line}"
        )
        summary.setWordWrap(True)
        summary.setTextFormat(Qt.TextFormat.RichText)
        t2_layout.addWidget(summary)
        tabs.addTab(tab2, "📊 Hôm nay em dùng gì")

        main_layout = QVBoxLayout(self)
        main_layout.addWidget(tabs)
        close_btn = QPushButton("Đóng")
        close_btn.clicked.connect(self.accept)
        main_layout.addWidget(close_btn)


# ------------------------------------------------------------------ #
#  OgkTrayApp — entry point                                            #
# ------------------------------------------------------------------ #

class OgkTrayApp(QApplication):
    """
    Ứng dụng tray chính chạy trong phiên người dùng của trẻ.

    Vòng đời:
    1. __init__: Kiểm tra tray available → nếu không → emit stop + exit(1).
    2. setup_tray(): Tạo QSystemTrayIcon, QMenu, thông báo khởi động công khai.
    3. QTimer (1s): `_tick()` cập nhật đếm ngược (chỉ khi đã initialized), kiểm tra
       stale telemetry → `degraded`, cảnh báo không chặn 10/5/1 phút & grace 60s.
    4. Poll IPC bất đồng bộ qua `_IPCPollWorker` (không làm đơ UI khi service ngắt).
    """

    _poll_requested = Signal()

    def __init__(
        self,
        state: Optional[TrayState] = None,
        ipc: Optional[IPCClient] = None,
        *,
        enable_background_ipc: bool = True,
        tray_availability_check: Optional[Callable[[], bool]] = None,
    ):
        super().__init__(sys.argv)
        self.setQuitOnLastWindowClosed(False)
        self.state = state or TrayState()
        self.ipc = ipc or IPCClient(mock=os.environ.get("OGK_MOCK_IPC", "0") == "1")
        self._blocking_dialog: Optional[BlockingDialog] = None
        self._warned: set[int] = set()
        self._grace_secs: int = 0
        self._ipc_thread: Optional[QThread] = None
        self._ipc_worker: Optional[_IPCPollWorker] = None
        self._ipc_poll_pending = False

        # NT1 / F5.7: Không có tray icon → dừng ngay, tuyệt đối không chạy ẩn
        if not ensure_tray_available(tray_availability_check):
            self.state.tray_available = False
            sys.exit(1)

        self.setup_tray()

        if enable_background_ipc:
            self._setup_ipc_worker()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(1000)

    def _setup_ipc_worker(self) -> None:
        self._ipc_thread = QThread(self)
        self._ipc_worker = _IPCPollWorker(self.ipc)
        self._ipc_worker.moveToThread(self._ipc_thread)
        self._poll_requested.connect(self._ipc_worker.poll_once)
        self._ipc_worker.message_received.connect(self.handle_ipc_message)
        self._ipc_worker.ipc_offline.connect(self._handle_ipc_offline)
        self._ipc_thread.start()

    def setup_tray(self) -> None:
        self._tray = QSystemTrayIcon(self)
        self._tray.setIcon(_make_icon("#4CAF50"))
        self._tray.setToolTip("OpenGuard Kids — Đang chạy công khai")
        self._tray.activated.connect(self._on_tray_activated)

        menu = QMenu()
        self._time_action = menu.addAction("⏱ Đang kết nối dịch vụ...")
        self._time_action.setEnabled(False)

        self._conn_action = menu.addAction("🔴 Ngoại tuyến")
        self._conn_action.setEnabled(False)

        menu.addSeparator()
        menu.addAction("📩 Xin thêm giờ / Báo chặn nhầm", self._show_request_dialog)
        menu.addAction("❓ Phần mềm này làm gì?", self._show_info_dialog)
        menu.addSeparator()
        menu.addAction("Thoát (cần xác nhận phụ huynh)", self._quit_with_auth)

        self._tray.setContextMenu(menu)
        self._tray.show()

        # NT1: thông báo khởi động công khai
        self._tray.showMessage(
            "OpenGuard Kids đang chạy công khai",
            "Nhấn vào biểu tượng để xem thời gian còn lại hoặc gửi yêu cầu cho bố/mẹ.",
            QSystemTrayIcon.MessageIcon.Information,
            3500,
        )

    def _tick(self) -> None:
        """Gọi mỗi giây bởi QTimer (không bao giờ chặn event loop)."""
        now_mono = time.monotonic()
        self.state.check_staleness(now_mono)

        new_level = 0
        # Chỉ đếm ngược/cảnh báo khi đã có dữ liệu hạn mức hợp lệ từ agent core
        if self.state.initialized or self.state.quota_seconds > 0:
            if not self.state.manual_lock and self.state.remaining_seconds > 0:
                self.state.remaining_seconds -= 1

            new_level = self.state.compute_warning_level()
            self.state.warning_level = new_level

            if new_level > 0 and new_level not in self._warned:
                self._warned.add(new_level)
                self._show_warning(new_level)

            if self.state.remaining_seconds <= 0 and not self.state.manual_lock:
                self._grace_secs += 1
                if self._grace_secs >= 60:
                    self.state.record_block_event("TOTAL_QUOTA_EXCEEDED")
                    self._show_blocking("TOTAL_QUOTA_EXCEEDED", self.state.rule_owner)
            else:
                self._grace_secs = 0

        self._update_menu()
        self._update_icon(new_level)

        if self._ipc_worker is not None and not self._ipc_poll_pending:
            self._ipc_poll_pending = True
            self._poll_requested.emit()

    def _show_warning(self, level: int) -> None:
        """Phát cảnh báo không chặn tại các ngưỡng 10 / 5 / 1 phút và grace 60s."""
        msgs = {
            1: ("⚠️ Còn 10 phút", "Em còn khoảng 10 phút sử dụng máy. Nhớ lưu bài dần nhé!"),
            2: ("⚠️ Còn 5 phút", "Em còn khoảng 5 phút. Hãy chuẩn bị lưu bài đang làm nhé!"),
            3: ("🚨 Còn 1 phút!", "Chỉ còn 1 phút nữa. Hãy lưu bài ngay nhé!"),
            4: ("🔒 Hết giờ — 60 giây lưu bài", "Em đã dùng hết giờ hôm nay. Máy sẽ khóa sau 60 giây."),
        }
        title, text = msgs.get(level, ("", ""))
        if title:
            self._tray.showMessage(
                title,
                text,
                QSystemTrayIcon.MessageIcon.Warning,
                5000,
            )

    def show_block_notice(
        self,
        reason_code: str,
        *,
        target: str = "",
        rule_owner: Optional[str] = None,
    ) -> str:
        """NT4: Hiện thông báo giải thích khi ứng dụng hoặc tên miền bị chặn."""
        explanation = self.state.record_block_event(
            reason_code,
            rule_owner=rule_owner,
            target=target,
        )
        self._tray.showMessage(
            "OpenGuard Kids — Giải thích giới hạn",
            explanation,
            QSystemTrayIcon.MessageIcon.Information,
            5000,
        )
        return explanation

    def _show_blocking(self, reason_code: str, rule_owner: str = "Phụ huynh", target: str = "") -> None:
        if self._blocking_dialog is None or not self._blocking_dialog.isVisible():
            self._blocking_dialog = BlockingDialog(reason_code, rule_owner, target)
            self._blocking_dialog.show()

    def _hide_blocking(self) -> None:
        if self._blocking_dialog is not None and self._blocking_dialog.isVisible():
            self._blocking_dialog.close()
            self._blocking_dialog = None

    def _update_menu(self) -> None:
        pending = self.state.pending_count()
        pending_str = f" (Chưa gửi: {pending})" if pending > 0 else ""

        if not self.state.initialized and self.state.quota_seconds == 0:
            self._time_action.setText(f"⏱ Chờ đồng bộ hạn mức...{pending_str}")
        else:
            rem = _fmt_seconds(self.state.remaining_seconds)
            lock_indicator = " 🔒" if self.state.manual_lock else ""
            self._time_action.setText(f"⏱ Còn lại: {rem}{lock_indicator}{pending_str}")

        conn_labels = {
            "online": "🟢 Đang kết nối",
            "degraded": "🟡 Degraded (mất tín hiệu dịch vụ)",
            "offline": "🔴 Ngoại tuyến",
        }
        self._conn_action.setText(conn_labels.get(self.state.connectivity, "🔴 Ngoại tuyến"))

    def _update_icon(self, level: int) -> None:
        if self.state.manual_lock:
            self._tray.setIcon(_make_icon("#f44336"))  # đỏ
        elif self.state.connectivity == "degraded":
            self._tray.setIcon(_make_icon("#FF9800"))  # cam (degraded)
        elif self.state.connectivity == "offline":
            self._tray.setIcon(_make_icon("#9E9E9E"))  # xám (offline)
        elif level >= 3:
            self._tray.setIcon(_make_icon("#FF9800"))  # cam (≤ 1 phút / grace)
        elif level >= 1:
            self._tray.setIcon(_make_icon("#FFC107"))  # vàng (≤ 10 phút)
        else:
            self._tray.setIcon(_make_icon("#4CAF50"))  # xanh

    def handle_ipc_message(self, msg: Dict[str, Any]) -> None:
        """Xử lý message nhận từ agent core qua IPC (an toàn với nhiều phiên bản payload)."""
        self._ipc_poll_pending = False
        msg_type = msg.get("message_type")
        payload = msg.get("payload") or {}
        now_mono = time.monotonic()

        if msg_type in {"telemetry.sample", "status.get"}:
            if "quota_seconds" in payload and isinstance(payload["quota_seconds"], int):
                self.state.quota_seconds = max(0, payload["quota_seconds"])
            if "remaining_seconds" in payload and isinstance(payload["remaining_seconds"], int):
                self.state.remaining_seconds = max(0, payload["remaining_seconds"])
                if self.state.remaining_seconds > 600:
                    self._warned.clear()
            if "rule_owner" in payload and isinstance(payload["rule_owner"], str):
                self.state.rule_owner = payload["rule_owner"]
            if payload.get("manual_lock") is False and self.state.manual_lock:
                self.state.manual_lock = False
                self._hide_blocking()
            self.state.mark_online(now_mono)
            self._flush_pending_requests()
            return

        if msg_type == "command.lock":
            self.state.manual_lock = True
            reason_code = str(payload.get("reason_code") or "MANUAL_LOCK")
            owner = str(payload.get("rule_owner") or self.state.rule_owner)
            self.state.record_block_event(reason_code, rule_owner=owner)
            self._show_blocking(reason_code, owner)
            cmd_id = payload.get("command_id")
            if isinstance(cmd_id, str):
                try:
                    self.ipc.send(
                        "command.result",
                        {
                            "command_id": cmd_id,
                            "status": "executed",
                            "result_code": "TRAY_LOCK_DISPLAYED",
                        },
                    )
                except (IPCOfflineError, ValueError):
                    pass
            return

        if msg_type == "notification.ack" and payload.get("reason_code"):
            self.show_block_notice(
                str(payload["reason_code"]),
                target=str(payload.get("target") or ""),
                rule_owner=str(payload.get("rule_owner") or self.state.rule_owner),
            )

    def _handle_ipc_offline(self, _reason: str) -> None:
        self._ipc_poll_pending = False
        if self.state.initialized or self.state.last_telemetry_monotonic is not None:
            self.state.mark_degraded()
        else:
            self.state.mark_offline()
        self._update_menu()
        self._update_icon(self.state.warning_level)

    def _flush_pending_requests(self) -> None:
        pending = self.state.pending_requests()
        for req in pending:
            try:
                self.ipc.send_request_submit(
                    req["type"],
                    req["note"],
                    request_id=req.get("request_id"),
                    extra_payload=req.get("payload"),
                )
            except IPCOfflineError:
                break
            else:
                self.state.acknowledge_request(req["request_id"])

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self._show_info_dialog()

    def _show_request_dialog(self) -> None:
        dlg = RequestDialog(self.state, self.ipc, None)
        dlg.exec()

    def _show_info_dialog(self) -> None:
        dlg = InfoTabsDialog(self.state, None)
        dlg.exec()

    def _quit_with_auth(self) -> None:
        code, ok = QInputDialog.getText(
            None,
            "Xác nhận phụ huynh",
            "Nhập mã xác nhận phụ huynh để yêu cầu dừng OpenGuard Kids Tray\n"
            "(lưu ý: theo chế độ bảo vệ B05, dịch vụ nền chỉ dừng khi phụ huynh thao tác bằng quyền Quản trị Windows):",
            QLineEdit.EchoMode.Password,
        )
        if not ok or not code.strip():
            return
        try:
            authorized = self.ipc.request_parent_exit(code)
        except IPCOfflineError:
            QMessageBox.warning(
                None,
                "Không thể xác thực",
                "Dịch vụ nền đang ngoại tuyến nên không thể xác nhận quyền thoát.",
            )
            return
        if not authorized:
            QMessageBox.warning(
                None,
                "Không thể thoát từ khay hệ thống",
                "Dịch vụ nền từ chối yêu cầu thoát qua Tray (chính sách bảo vệ B05). "
                "Phụ huynh vui lòng dùng quyền Quản trị Windows để dừng hoặc gỡ cài đặt OpenGuard Kids.",
            )
            return
        self.shutdown()
        self.quit()

    def shutdown(self) -> None:
        self._timer.stop()
        if self._ipc_thread is not None:
            self._ipc_thread.quit()
            self._ipc_thread.wait(1500)
            self._ipc_thread = None
        self.state.close()


def main() -> None:
    """
    Khởi chạy ứng dụng tray.
    Môi trường headless: QT_QPA_PLATFORM=offscreen
    """
    app = OgkTrayApp()
    try:
        sys.exit(app.exec())
    finally:
        app.shutdown()


if __name__ == "__main__":
    main()
