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


def test_unknown_session_or_secure_desktop_does_not_fabricate_locked_ack(monkeypatch):
    module,ipc=helper(monkeypatch)
    ipc.signals.locked=None
    sample=ipc._sample()
    assert not sample['locked'] and not sample['session_active']
    ipc.signals.locked=False
    original=sample.copy()
    original.update(locked=True,session_active=True)
    monkeypatch.setattr(module,'collect_sample',lambda visible:dict(original))
    sample=ipc._sample()
    assert not sample['locked'] and not sample['session_active']


def test_native_lock_sends_confirmation_before_next_ui_tick(monkeypatch):
    import json
    from datetime import timedelta
    module,ipc=helper(monkeypatch)
    samples=[dict(ipc._sample(),locked=False,monotonic_ms=1),dict(ipc._sample(),locked=True,monotonic_ms=2)]
    def collect(visible):
        sample=samples.pop(0)
        if sample['locked']:
            ipc.signals.event(0x2B1,7,2)
        return sample
    monkeypatch.setattr(module,'collect_sample',collect)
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


def test_runtime_fail_stops_and_restores_dns_when_tray_unavailable(tmp_path):
    from agent.windows.runtime import Runtime, TRAY_UNAVAILABLE_EXIT_CODE

    runtime = Runtime.__new__(Runtime)
    runtime.state = tmp_path
    runtime.stop = __import__('threading').Event()
    runtime.helper = None
    runtime.helper_pid = 0
    runtime.session = 2
    runtime.process_hash_cache = type('C', (), {'clear': lambda self: None})()
    from agent.windows.broker import Broker
    runtime.broker = Broker('S-1-5-21-1-2-3-1002')
    dns_events = []
    runtime.dns = type('D', (), {'shutdown': lambda self: dns_events.append('shutdown')})()

    # Ordinary crash exit code should allow normal supervisor recovery (not fail-stop).
    assert runtime.handle_helper_exit(1) is False
    assert not runtime.stop.is_set()
    assert dns_events == []

    # Tray-unavailable exit code must stop monitoring immediately and restore DNS.
    assert runtime.handle_helper_exit(TRAY_UNAVAILABLE_EXIT_CODE) is True
    assert runtime.stop.is_set()
    assert dns_events == ['shutdown']
    assert runtime.broker.status['source'] == 'tray_unavailable'
    assert runtime.broker.status['agent_disabled'] is True
    assert runtime.broker.status['tray_visible'] is False
    status_file = __import__('json').loads((tmp_path / 'status.json').read_text(encoding='utf-8'))
    assert status_file['source'] == 'tray_unavailable'
    assert status_file['agent_disabled'] is True
