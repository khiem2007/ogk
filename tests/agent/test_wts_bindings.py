import ctypes
import sys
from types import SimpleNamespace
import pytest
from agent.windows import wts


def test_enumeration_reads_only_session_state_and_frees_native_buffer(monkeypatch):
    buffer=(wts.SessionInfo*2)()
    buffer[0].session_id=0; buffer[0].state=0
    buffer[1].session_id=2; buffer[1].state=0
    freed=[]
    def enumerate(server,reserved,version,out,count):
        assert server is None and reserved==0 and version==1
        ctypes.cast(out,ctypes.POINTER(ctypes.POINTER(wts.SessionInfo)))[0]=ctypes.cast(buffer,ctypes.POINTER(wts.SessionInfo))
        ctypes.cast(count,ctypes.POINTER(ctypes.c_uint32))[0]=2
        return True
    api=SimpleNamespace(WTSEnumerateSessionsW=enumerate,WTSFreeMemory=lambda pointer:freed.append(pointer.value))
    monkeypatch.setattr(wts,'_api',lambda:api)
    assert wts.enumerate_sessions()==[{'SessionId':0,'State':0},{'SessionId':2,'State':0}]
    assert freed==[ctypes.addressof(buffer)]


def test_scalar_and_text_info_are_copied_before_free(monkeypatch):
    state=ctypes.c_uint32(4)
    name=ctypes.create_unicode_buffer('Child')
    freed=[]
    def query(server,session,kind,out,size):
        assert server is None and session==2
        value=state if kind==8 else name
        ctypes.cast(out,ctypes.POINTER(ctypes.c_void_p))[0]=ctypes.addressof(value)
        ctypes.cast(size,ctypes.POINTER(ctypes.c_uint32))[0]=ctypes.sizeof(value)
        return True
    api=SimpleNamespace(WTSQuerySessionInformationW=query,WTSFreeMemory=lambda pointer:freed.append(pointer.value))
    monkeypatch.setattr(wts,'_api',lambda:api)
    assert wts.session_information(2,8)==4
    assert wts.session_information(2,5,text=True)=='Child'
    assert freed==[ctypes.addressof(state),ctypes.addressof(name)]


def test_token_handle_is_closed_if_python_ownership_transfer_fails(monkeypatch):
    closed=[]
    def query(session,out):
        ctypes.cast(out,ctypes.POINTER(ctypes.c_void_p))[0]=123
        return True
    def failed(handle): raise RuntimeError('Cannot wrap handle')
    monkeypatch.setattr(wts,'_api',lambda:SimpleNamespace(WTSQueryUserToken=query))
    monkeypatch.setitem(sys.modules,'pywintypes',SimpleNamespace(HANDLE=failed))
    monkeypatch.setitem(sys.modules,'win32api',SimpleNamespace(CloseHandle=closed.append))
    with pytest.raises(RuntimeError): wts.query_user_token(2)
    assert closed==[123]
