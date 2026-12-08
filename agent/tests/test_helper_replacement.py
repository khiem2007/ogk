from datetime import datetime,timezone
import os
import pytest

pytestmark=pytest.mark.skipif(os.name!='nt',reason='Windows helper transport')


def helper(monkeypatch):
    import agent.windows.helper as module
    monkeypatch.setattr(module,'identity',lambda pid:('S-1-5-21-1-2-3-1002',2,pid))
    monkeypatch.setattr(module,'collect_sample',lambda visible:{'sampled_at':datetime.now(timezone.utc).isoformat(),
        'monotonic_ms':1,'session_active':True,'locked':False,'sleeping':False,'idle_seconds':0,'tray_visible':True,'foreground_executable':None})
    return module,module.HelperIPC()


def test_trusted_service_rejection_marks_old_helper_as_superseded(monkeypatch):
    from agent.tray.ipc_client import IPCOfflineError
    module,ipc=helper(monkeypatch)
    monkeypatch.setattr(module,'exchange',lambda data:{'error':'PermissionError'})
    with pytest.raises(IPCOfflineError,match='^HELPER_SUPERSEDED$'):
        ipc.receive()


def test_unavailable_service_retains_degraded_ui_instead_of_quitting(monkeypatch):
    from agent.tray.ipc_client import IPCOfflineError
    module,ipc=helper(monkeypatch)
    def unavailable(data): raise OSError('Service unavailable')
    monkeypatch.setattr(module,'exchange',unavailable)
    with pytest.raises(IPCOfflineError,match='^OSError$'):
        ipc.receive()


def test_native_lock_sends_confirmation_before_next_ui_tick(monkeypatch):
    import json
    from datetime import timedelta
    module,ipc=helper(monkeypatch)
    samples=[dict(ipc._sample(),locked=False,monotonic_ms=1),dict(ipc._sample(),locked=True,monotonic_ms=2)]
    monkeypatch.setattr(module,'collect_sample',lambda visible:samples.pop(0))
    monkeypatch.setattr(module.ctypes.windll.user32,'LockWorkStation',lambda:1)
    monkeypatch.setattr(module.time,'sleep',lambda seconds:None)
    observed=[]
    def exchange(data):
        observed.append(json.loads(data)['payload']['locked'])
        return {'payload':{'lock_command':{'expires_at':(datetime.now(timezone.utc)+timedelta(seconds=10)).isoformat()}}} if len(observed)==1 else {'payload':{'locked':True}}
    monkeypatch.setattr(module,'exchange',exchange)
    assert ipc.receive()['payload']['locked'] is True
    assert observed==[False,True]


def test_failed_native_lock_does_not_fabricate_confirmation(monkeypatch):
    import json
    from datetime import timedelta
    module,ipc=helper(monkeypatch)
    monkeypatch.setattr(module.ctypes.windll.user32,'LockWorkStation',lambda:0)
    observed=[]
    def exchange(data):
        observed.append(json.loads(data)['payload']['locked'])
        return {'payload':{'lock_command':{'expires_at':(datetime.now(timezone.utc)+timedelta(seconds=10)).isoformat()}}}
    monkeypatch.setattr(module,'exchange',exchange)
    ipc.receive()
    assert observed==[False]
