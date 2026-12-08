"""Session and suspend notifications delivered to the child helper's window."""
from __future__ import annotations
import time


def query_session_locked(session_id):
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
        return flag==0 if flag in (0,1) else None
    finally:
        api.WTSFreeMemory(buffer)


class SessionSignals:
    def __init__(self,monotonic=time.monotonic):
        self.monotonic=monotonic
        self.locked=False
        self.suspended=False
        self.resume_until=0.0

    def event(self,message,value):
        if message==0x2B1:  # WM_WTSSESSION_CHANGE
            if value==7:
                self.locked=True
            elif value==8:
                self.locked=False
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


def register_notifications(app,signals):
    import ctypes
    from ctypes import wintypes
    from PySide6.QtCore import QAbstractNativeEventFilter
    from PySide6.QtWidgets import QWidget

    class Filter(QAbstractNativeEventFilter):
        def nativeEventFilter(self,event_type,message):
            event=wintypes.MSG.from_address(int(message))
            signals.event(event.message,event.wParam)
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
