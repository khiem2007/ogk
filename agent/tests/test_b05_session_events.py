from agent.windows.session_events import SessionSignals


def test_extended_session_lock_flag_and_invalid_native_headers(monkeypatch):
    import ctypes
    from ctypes import wintypes
    import struct
    from types import SimpleNamespace
    from agent.windows.session_events import query_session_locked
    cases=[(1,7,0,24,True),(1,7,1,24,False),(1,7,-1,24,None),
           (2,7,0,24,None),(1,8,0,24,None),(1,7,0,8,None)]
    for level,owner,flag,length,expected in cases:
        buffer=ctypes.create_string_buffer(struct.pack('<I4xIIi4x',level,owner,0,flag))
        freed=[]
        def query(server,session,kind,out_buffer,out_length):
            assert server is None and session==7 and kind==25
            ctypes.cast(out_buffer,ctypes.POINTER(ctypes.c_void_p))[0]=ctypes.addressof(buffer)
            ctypes.cast(out_length,ctypes.POINTER(wintypes.DWORD))[0]=length
            return True
        def free(pointer): freed.append(pointer.value)
        api=SimpleNamespace(WTSQuerySessionInformationW=query,WTSFreeMemory=free)
        monkeypatch.setattr(ctypes,'WinDLL',lambda *args,**kwargs:api,raising=False)
        assert query_session_locked(7) is expected
        assert freed==[ctypes.addressof(buffer)]


def test_lock_is_separate_from_wts_active_state():
    signals=SessionSignals()
    signals.event(0x2B1,7)
    assert signals.locked
    signals.event(0x2B1,8)
    assert not signals.locked


def test_short_sleep_resume_does_not_credit_the_gap():
    now=[10.0]
    signals=SessionSignals(lambda:now[0])
    signals.event(0x218,4)
    assert signals.sleeping
    now[0]+=5
    signals.event(0x218,18)
    assert signals.sleeping
    now[0]+=4
    assert not signals.sleeping
