"""Visible Tray and foreground/idle collector in the supervised child session."""
from __future__ import annotations
import ctypes
from ctypes import wintypes
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import time
import logging
from logging.handlers import RotatingFileHandler

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))

from agent.tray.ipc_client import IPCClient, IPCOfflineError
from agent.windows.pipe import exchange, identity, PIPE_NAME
from agent.windows.session_events import SessionSignals,SessionStateProbe,register_notifications
from agent.windows.diagnostics import timed
from agent.windows.wts import active_console_session

TRAY_UNAVAILABLE_EXIT_CODE = 78


def unlocked_desktop():
    user = ctypes.WinDLL('user32', use_last_error=True)
    user.OpenInputDesktop.argtypes = [wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
    user.OpenInputDesktop.restype = wintypes.HANDLE
    user.CloseDesktop.argtypes = [wintypes.HANDLE]
    user.GetUserObjectInformationW.argtypes = [wintypes.HANDLE,ctypes.c_int,wintypes.LPVOID,wintypes.DWORD,ctypes.POINTER(wintypes.DWORD)]
    desktop = user.OpenInputDesktop(0,False,1)
    if not desktop:
        return False
    try:
        name = ctypes.create_unicode_buffer(256)
        needed = wintypes.DWORD()
        return bool(user.GetUserObjectInformationW(desktop,2,name,ctypes.sizeof(name),ctypes.byref(needed))) and name.value.casefold()=='default'
    finally:
        user.CloseDesktop(desktop)


def collect_sample(visible):
    import win32gui, win32process, win32ts, psutil
    class LASTINPUTINFO(ctypes.Structure):
        _fields_=[('cbSize',wintypes.UINT),('dwTime',wintypes.DWORD)]
    info=LASTINPUTINFO()
    info.cbSize=ctypes.sizeof(info)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
        raise ctypes.WinError()
    idle=((ctypes.windll.kernel32.GetTickCount() & 0xffffffff)-info.dwTime) & 0xffffffff
    session=win32ts.ProcessIdToSessionId(os.getpid())
    unlocked=unlocked_desktop()
    locked=not unlocked
    foreground=None
    if not locked:
        window=win32gui.GetForegroundWindow()
        if window:
            _,pid=win32process.GetWindowThreadProcessId(window)
            try:
                if win32ts.ProcessIdToSessionId(pid)==session:
                    foreground=psutil.Process(pid).name()[:128]
            except (psutil.Error,OSError):
                pass
    return {'sampled_at':datetime.now(timezone.utc).isoformat(), 'monotonic_ms':int(time.monotonic()*1000),
            'session_active':active_console_session()==session,
            'locked':locked,'sleeping':False,'idle_seconds':min(604800,idle//1000),
            'tray_visible':visible,'foreground_executable':foreground}


class HelperIPC(IPCClient):
    def __init__(self):
        sid,session,_=identity(os.getpid())
        super().__init__(socket_path=PIPE_NAME,session_id=session,child_sid=sid)
        self.visible=False
        self.signals=SessionSignals(session_id=session)
        self.session_probe=SessionStateProbe(session,self.signals)

    def _sample(self):
        with timed('helper.collect'):
            sample=collect_sample(self.visible)
        with self.signals.lock:
            desktop_unavailable=sample['locked']
            # Unknown state or a secure desktop stops measurement. Neither is
            # evidence of a session lock and must never produce a locked ACK.
            sample['locked']=self.signals.locked is True
            if active_console_session() is None:
                sample['session_active']=self.signals.active is True
            if self.signals.locked is None or desktop_unavailable and not sample['locked']:
                sample['session_active']=False
        sample['sleeping']=self.signals.sleeping
        return sample

    def _report(self,sample):
        message=self.build_message('telemetry.sample',sample)
        with timed('helper.ipc', sample_age_ms=max(0,int(time.monotonic()*1000)-sample['monotonic_ms'])):
            result=exchange(json.dumps(message,separators=(',',':')).encode())
        if 'error' in result:
            raise IPCOfflineError('HELPER_SUPERSEDED' if result['error']=='PermissionError' else 'Service rejected helper telemetry')
        return result

    def receive(self):
        import pywintypes
        try:
            sample=self._sample()
            result=self._report(sample)
            lock=result.get('payload',{}).get('lock_command')
            if lock and datetime.now(timezone.utc)<datetime.fromisoformat(lock['expires_at'].replace('Z','+00:00')):
                if not sample['locked']:
                    if ctypes.windll.user32.LockWorkStation():
                        # The native call requests a lock asynchronously. Send
                        # confirmation as soon as an actual locked observation
                        # arrives, without waiting another one-second UI tick.
                        deadline=time.monotonic()+2
                        while time.monotonic()<deadline:
                            time.sleep(.05)
                            confirmed=self._sample()
                            if confirmed['locked']:
                                result=self._report(confirmed)
                                break
            return result
        except (OSError,ValueError,RuntimeError,pywintypes.error) as exc:
            logging.warning('telemetry_exchange_failed %s',str(exc))
            raise IPCOfflineError(type(exc).__name__) from exc

    def _send_windows_pipe(self,data):
        import pywintypes
        try:
            result=exchange(data)
            if 'error' in result:
                raise IPCOfflineError('B05 does not enable this request type yet')
            self._response=result
        except (OSError,pywintypes.error) as exc:
            raise IPCOfflineError(type(exc).__name__) from exc


def _run():
    from PySide6.QtCore import QTimer,Slot
    from PySide6.QtWidgets import QSystemTrayIcon
    from agent.tray.app import OgkTrayApp
    from agent.tray.models import TrayState
    ipc=HelperIPC()
    class B05Tray(OgkTrayApp):
        last_block = 0

        @Slot(str)
        def _handle_ipc_offline(self,reason):
            if reason=='HELPER_SUPERSEDED':
                # A restarted trusted service owns a different helper PID.
                # Stop the orphan instead of leaving a second collector/Tray.
                self.quit()
            else:
                super()._handle_ipc_offline(reason)

        def _tick(self):
            # The service owns measured usage and grace. Idle/locked time must
            # never be consumed by a second countdown in the display process.
            self.state.check_staleness(time.monotonic())
            self._update_menu()
            self._update_icon(self.state.warning_level)
            if self._ipc_worker is not None and not self._ipc_poll_pending:
                self._ipc_poll_pending=True
                self._poll_requested.emit()

        def handle_ipc_message(self,message):
            # Only a verified service policy supplies quota and grace state.
            self._ipc_poll_pending=False
            payload=message.get('payload',{})
            self.state.connectivity=payload.get('connectivity','degraded')
            self.state.online=self.state.connectivity=='online'
            self.state.last_telemetry_monotonic=time.monotonic()
            warn_rem=payload.get('warning_remaining_seconds')
            has_quota=payload.get('quota_available') and isinstance(payload.get('remaining_seconds'),int)
            has_warn_rem=isinstance(warn_rem,int)
            limit_src=payload.get('remaining_limit_source')
            self.state.remaining_limit_source=limit_src if isinstance(limit_src,str) else None
            if has_quota:
                self.state.initialized=True
                self.state.quota_seconds=payload['quota_seconds']
                self.state.remaining_seconds=payload['remaining_seconds']
                self.state.warning_remaining_seconds=max(0,warn_rem) if has_warn_rem else None
            elif has_warn_rem:
                self.state.initialized=True
                self.state.quota_seconds=payload.get('quota_seconds',0)
                self.state.remaining_seconds=max(0,warn_rem)
                self.state.warning_remaining_seconds=max(0,warn_rem)
            else:
                self.state.initialized=False
                self.state.quota_seconds=0
                self.state.remaining_seconds=0
                self.state.warning_remaining_seconds=None
            effective_rem=self.state.warning_remaining_seconds if self.state.warning_remaining_seconds is not None else self.state.remaining_seconds
            level=self.state.compute_warning_level(effective_rem) if self.state.initialized else 0
            if payload.get('grace_remaining_seconds'):
                level=4
            elif level==4:
                level=0
            self.state.warning_level=level
            self._rearm_warnings_for_level(level)
            if level and level not in self._warned:
                self._warned.add(level)
                self._show_warning(level)
            self.state.manual_lock=payload.get('manual_lock',False)
            if not self.state.manual_lock and self.state.remaining_seconds>0:
                self._hide_blocking()
            sequence=payload.get('block_sequence',0)
            if sequence>self.last_block:
                self.last_block=sequence
                self.show_block_notice(payload.get('last_block_reason','APP_BLOCKED'),target=payload.get('target',''),rule_owner=payload.get('rule_owner','Phụ huynh'))
            if self.state.connectivity=='online':
                self._flush_pending_requests()
            self._update_menu()
            self._update_icon(level)

    queue_path=Path(os.environ['LOCALAPPDATA'])/'OpenGuardKidsB05'/'requests.sqlite'
    queue_path.parent.mkdir(parents=True,exist_ok=True)
    try:
        app=B05Tray(
            ipc=ipc,
            state=TrayState(queue_db_path=queue_path),
            tray_unavailable_exit_code=TRAY_UNAVAILABLE_EXIT_CODE,
        )
    except SystemExit as exc:
        if exc.code==TRAY_UNAVAILABLE_EXIT_CODE:
            logging.error('tray_unavailable_startup_fail_stop')
            return TRAY_UNAVAILABLE_EXIT_CODE
        raise
    notifications=register_notifications(app,ipc.signals)
    ipc.session_probe.start()
    tray_unavailable=False
    timer=QTimer(app)
    def visible():
        nonlocal tray_unavailable
        ipc.visible=app._tray.isVisible() and QSystemTrayIcon.isSystemTrayAvailable()
        if not ipc.visible:
            tray_unavailable=True
            logging.error('tray_unavailable_fail_stop')
            app.exit(TRAY_UNAVAILABLE_EXIT_CODE)
    timer.timeout.connect(visible)
    timer.start(250)
    visible()
    if tray_unavailable:
        ipc.session_probe.close()
        notifications[2]()
        ipc.visible=False
        if app._toast_banner is not None:
            app._toast_banner.close()
        if app._ipc_thread is not None:
            app._ipc_thread.quit()
            app._ipc_thread.wait(5000)
        app.state.close()
        return TRAY_UNAVAILABLE_EXIT_CODE
    try:
        rc=app.exec()
        return TRAY_UNAVAILABLE_EXIT_CODE if tray_unavailable else rc
    finally:
        ipc.session_probe.close()
        notifications[2]()
        ipc.visible=False
        if app._toast_banner is not None:
            app._toast_banner.close()
        if app._ipc_thread is not None:
            app._ipc_thread.quit()
            app._ipc_thread.wait(5000)
        app.state.close()


def main():
    logdir=Path(os.environ['LOCALAPPDATA'])/'OpenGuardKidsB05'
    logdir.mkdir(parents=True,exist_ok=True)
    logging.basicConfig(level=logging.WARNING,handlers=[RotatingFileHandler(logdir/'helper.log',maxBytes=256*1024,backupCount=1,encoding='utf-8')],format='%(asctime)s %(levelname)s %(message)s')
    try:
        return _run()
    except Exception:
        logging.exception('helper_failed')
        raise


if __name__=='__main__':
    raise SystemExit(main())
