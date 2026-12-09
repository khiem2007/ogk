"""Small WTS bindings that release the GIL during potentially slow RPC calls.

pywin32 b312's win32ts wrappers call WTS without Py_BEGIN_ALLOW_THREADS.
WinDLL releases the GIL; buffers/handles remain owned until calls finish.
"""
from __future__ import annotations
import ctypes
from ctypes import wintypes
from functools import lru_cache


class SessionInfo(ctypes.Structure):
    _fields_=[('session_id',ctypes.c_uint32),('name',ctypes.c_void_p),('state',ctypes.c_int32)]


@lru_cache(maxsize=1)
def _api():
    api=ctypes.WinDLL('wtsapi32',use_last_error=True)
    api.WTSEnumerateSessionsW.argtypes=[wintypes.HANDLE,ctypes.c_uint32,ctypes.c_uint32,
        ctypes.POINTER(ctypes.POINTER(SessionInfo)),ctypes.POINTER(ctypes.c_uint32)]
    api.WTSEnumerateSessionsW.restype=wintypes.BOOL
    api.WTSQueryUserToken.argtypes=[ctypes.c_uint32,ctypes.POINTER(wintypes.HANDLE)]
    api.WTSQueryUserToken.restype=wintypes.BOOL
    api.WTSQuerySessionInformationW.argtypes=[wintypes.HANDLE,ctypes.c_uint32,ctypes.c_int,
        ctypes.POINTER(ctypes.c_void_p),ctypes.POINTER(ctypes.c_uint32)]
    api.WTSQuerySessionInformationW.restype=wintypes.BOOL
    api.WTSDisconnectSession.argtypes=[wintypes.HANDLE,ctypes.c_uint32,wintypes.BOOL]
    api.WTSDisconnectSession.restype=wintypes.BOOL
    api.WTSFreeMemory.argtypes=[ctypes.c_void_p]
    api.WTSFreeMemory.restype=None
    return api


@lru_cache(maxsize=1)
def _kernel():
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.WTSGetActiveConsoleSessionId.argtypes=[]
    kernel.WTSGetActiveConsoleSessionId.restype=ctypes.c_uint32
    return kernel


def active_console_session():
    value=_kernel().WTSGetActiveConsoleSessionId()
    return value if value not in (0,0xffffffff) else None


def enumerate_sessions():
    api=_api()
    pointer=ctypes.POINTER(SessionInfo)()
    count=ctypes.c_uint32()
    if not api.WTSEnumerateSessionsW(None,0,1,ctypes.byref(pointer),ctypes.byref(count)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if count.value>4096 or count.value and not pointer:
            raise OSError('Invalid WTS enumeration buffer')
        return [{'SessionId':pointer[index].session_id,'State':pointer[index].state} for index in range(count.value)]
    finally:
        if pointer: api.WTSFreeMemory(ctypes.cast(pointer,ctypes.c_void_p))


def query_user_token(session_id):
    import pywintypes,win32api
    handle=wintypes.HANDLE()
    if not _api().WTSQueryUserToken(session_id,ctypes.byref(handle)):
        raise ctypes.WinError(ctypes.get_last_error())
    if not handle.value:
        raise OSError('WTS returned an empty user token')
    try:
        return pywintypes.HANDLE(handle.value)
    except BaseException:
        win32api.CloseHandle(handle.value)
        raise


def session_information(session_id,kind,*,text=False):
    api=_api()
    pointer=ctypes.c_void_p()
    length=ctypes.c_uint32()
    if not api.WTSQuerySessionInformationW(None,session_id,kind,ctypes.byref(pointer),ctypes.byref(length)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if not pointer.value or length.value>65536:
            raise OSError('Invalid WTS information buffer')
        if text:
            width=ctypes.sizeof(ctypes.c_wchar)
            if length.value%width:
                raise OSError('Invalid WTS text length')
            return ctypes.wstring_at(pointer,length.value//width).rstrip('\0')
        if length.value<ctypes.sizeof(ctypes.c_uint32):
            raise OSError('Invalid WTS scalar length')
        return ctypes.cast(pointer,ctypes.POINTER(ctypes.c_uint32))[0]
    finally:
        if pointer.value: api.WTSFreeMemory(pointer)


def request_disconnect(session_id):
    if not _api().WTSDisconnectSession(None,session_id,False):
        raise ctypes.WinError(ctypes.get_last_error())
