"""Session and suspend notifications delivered to the child helper's window."""
from __future__ import annotations
import time
import threading


def query_session_locked(session_id,*,with_state=False):
    """Read the authoritative lock flag on Windows 10/11; never store names.

    Only the WTSINFOEX level/header prefix is inspected. The union includes
    LARGE_INTEGER fields, so its native alignment must be preserved.
    """
    import ctypes
    from ctypes import wintypes
    class Level1Prefix(ctypes.Structure):
        _fields_=[('session_id',ctypes.c_uint32),('state',ctypes.c_int32),('flags',ctypes.c_int32)]
    class Data(ctypes.Union):
        _fields_=[('level1',Level1Prefix),('_alignment',ctypes.c_int64)]
    class Info(ctypes.Structure):
        _fields_=[('level',ctypes.c_uint32),('data',Data)]
    api=ctypes.WinDLL('wtsapi32',use_last_error=True)
    query=api.WTSQuerySessionInformationW
    query.argtypes=[wintypes.HANDLE,wintypes.DWORD,ctypes.c_int,
                    ctypes.POINTER(ctypes.c_void_p),ctypes.POINTER(wintypes.DWORD)]
    query.restype=wintypes.BOOL
    api.WTSFreeMemory.argtypes=[ctypes.c_void_p]
    api.WTSFreeMemory.restype=None
    buffer=ctypes.c_void_p()
    length=wintypes.DWORD()
    if not query(None,session_id,25,ctypes.byref(buffer),ctypes.byref(length)):
        return None
    try:
        if not buffer.value or length.value<ctypes.sizeof(Info):
            return None
        info=ctypes.cast(buffer,ctypes.POINTER(Info)).contents
        if info.level!=1 or info.data.level1.session_id!=session_id:
            return None
        flag=info.data.level1.flags
        if flag not in (0,1):
            return None
        locked=flag==0
        return (locked,info.data.level1.state==0) if with_state else locked
    finally:
        api.WTSFreeMemory(buffer)


class SessionSignals:
    def __init__(self,monotonic=time.monotonic,*,session_id=None):
        self.monotonic=monotonic
        self.locked=False
        self.active=None
        self.session_id=session_id
        self.generation=0
        self.last_event_at=float('-inf')
        self.lock=threading.RLock()
        self.changed=threading.Event()
        self.suspended=False
        self.resume_until=0.0

    def event(self,message,value,session_id=None):
        if message==0x2B1:  # WM_WTSSESSION_CHANGE
            if self.session_id is not None and session_id is not None and session_id!=self.session_id:
                return
            with self.lock:
                if value==7:
                    self.locked=True
                elif value==8:
                    self.locked=False
                elif value in (1,3,5):
                    self.active=True
                elif value in (2,4,6):
                    self.active=False
                else:
                    return
                self.generation+=1
                self.last_event_at=self.monotonic()
                self.changed.set()
        elif message==0x218:  # WM_POWERBROADCAST
            if value==4:
                self.suspended=True
            elif value in (7,18):
                self.suspended=False
                # Make the first samples after resume ineligible for credit,
                # including a short sleep below the counter's gap threshold.
                self.resume_until=self.monotonic()+3

    @property
    def sleeping(self):
        return self.suspended or self.monotonic()<self.resume_until

    def apply_snapshot(self,generation,value,*,queried_at=None):
        if value is None:
            return
        with self.lock:
            settled=queried_at is None or queried_at-self.last_event_at>=1
            if self.generation==generation and settled:
                self.locked,self.active=value


class SessionStateProbe:
    """Slow WTS cross-checks never run in the telemetry/UI polling path."""
    def __init__(self,session_id,signals,*,query=None,interval=15):
        self.session_id,self.signals=session_id,signals
        self.query=query or (lambda session:query_session_locked(session,with_state=True))
        self.interval=interval
        self.stop=threading.Event()
        self.thread=threading.Thread(target=self.run,name='ogk-session-state',daemon=True)

    def start(self):
        with self.signals.lock:
            self.signals.locked=None  # Initial state is unknown, never assumed unlocked.
        self.thread.start()

    def run(self):
        while not self.stop.is_set():
            with self.signals.lock:
                generation=self.signals.generation
                queried_at=self.signals.monotonic()
                self.signals.changed.clear()
            try:
                value=self.query(self.session_id)
                self.signals.apply_snapshot(generation,value,queried_at=queried_at)
            except OSError:
                pass  # Keep native notifications; do not fabricate an unlock.
            self.signals.changed.wait(self.interval)

    def close(self):
        self.stop.set()
        self.signals.changed.set()
        self.thread.join(1)


def register_notifications(app,signals):
    import ctypes
    from ctypes import wintypes
    from PySide6.QtCore import QAbstractNativeEventFilter
    from PySide6.QtWidgets import QWidget

    class Filter(QAbstractNativeEventFilter):
        def nativeEventFilter(self,event_type,message):
            event=wintypes.MSG.from_address(int(message))
            signals.event(event.message,event.wParam,event.lParam)
            return False,0

    window=QWidget()
    handle=int(window.winId())
    wts=ctypes.WinDLL('wtsapi32',use_last_error=True)
    wts.WTSRegisterSessionNotification.argtypes=[wintypes.HWND,wintypes.DWORD]
    wts.WTSUnRegisterSessionNotification.argtypes=[wintypes.HWND]
    if not wts.WTSRegisterSessionNotification(handle,0):
        raise ctypes.WinError(ctypes.get_last_error())
    event_filter=Filter()
    app.installNativeEventFilter(event_filter)
    def cleanup():
        wts.WTSUnRegisterSessionNotification(handle)
        app.removeNativeEventFilter(event_filter)
        window.close()
    # Keep native objects alive for the application's lifetime.
    return window,event_filter,cleanup
