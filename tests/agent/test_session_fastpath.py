import sys
from types import SimpleNamespace
from agent.windows import runtime


def test_pinned_console_helper_does_not_repeat_WTS_rpc(monkeypatch):
    monkeypatch.setitem(sys.modules,'win32ts',SimpleNamespace())
    monkeypatch.setitem(sys.modules,'win32security',SimpleNamespace())
    monkeypatch.setitem(sys.modules,'pywintypes',SimpleNamespace(error=Exception))
    monkeypatch.setattr(runtime.wts,'active_console_session',lambda:2)
    def forbidden(): raise AssertionError('Do not enumerate on the active control path')
    monkeypatch.setattr(runtime.wts,'enumerate_sessions',forbidden)
    assert runtime.child_session('child',known_session=2,known_active=True)==2


def test_console_switch_cannot_reuse_previous_child_identity(monkeypatch):
    closed=[]
    monkeypatch.setitem(sys.modules,'win32ts',SimpleNamespace())
    monkeypatch.setitem(sys.modules,'pywintypes',SimpleNamespace(error=type('NativeError',(Exception,),{})))
    security=SimpleNamespace(TokenUser=1,ConvertSidToStringSid=lambda sid:sid,
        GetTokenInformation=lambda token,kind:('parent',))
    monkeypatch.setitem(sys.modules,'win32security',security)
    monkeypatch.setattr(runtime.wts,'active_console_session',lambda:3)
    monkeypatch.setattr(runtime.wts,'enumerate_sessions',lambda:[{'SessionId':3,'State':0}])
    monkeypatch.setattr(runtime.wts,'query_user_token',lambda session:SimpleNamespace(Close=lambda:closed.append(session)))
    assert runtime.child_session('child',known_session=2,known_active=True) is None
    assert closed==[3]
