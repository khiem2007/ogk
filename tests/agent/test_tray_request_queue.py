"""The request dialog must not report a server-offline request as sent."""
import sqlite3
import pytest
from PySide6.QtWidgets import QApplication

from agent.tray.app import RequestDialog
from agent.tray.models import TrayState
from contracts.storage_encryption import StorageCipher


def _storage_cipher() -> StorageCipher:
    return StorageCipher(
        {"test": bytes(range(32))},
        "test",
        bytes(range(32, 64)),
        "test-lookup",
    )


@pytest.fixture(scope='session')
def qt_app():
    from shiboken6 import delete
    existing=QApplication.instance()
    app=existing or QApplication([])
    try:
        yield app
    finally:
        # close() only hides a dialog. Its signal lambdas can retain Python
        # wrappers until interpreter shutdown, after QApplication is gone.
        # Destroy this fixture's widgets while the native application lives.
        for widget in QApplication.topLevelWidgets():
            if isinstance(widget,RequestDialog):
                delete(widget)
        app.processEvents()
        if existing is None:
            app.quit()
            delete(app)


def test_offline_server_queues_request_without_using_live_service(qt_app,tmp_path):
    class IPC:
        def send_request_submit(self,*args,**kwargs):
            raise AssertionError('Offline request must be queued first')
    path=tmp_path/'requests.sqlite'
    state=TrayState(connectivity='offline',queue_db_path=path,queue_cipher=_storage_cipher())
    dialog=RequestDialog(state,IPC())
    dialog._submit()
    assert state.pending_count()==1
    assert 'Chưa gửi (1)' in dialog._status_lbl.text()
    with sqlite3.connect(path) as connection:
        reason, payload = connection.execute(
            'SELECT reason,payload_json FROM tray_offline_requests'
        ).fetchone()
    assert reason.startswith('ogkenc:v1:')
    assert payload.startswith('ogkenc:v1:')
    state.close()
    restored=TrayState(queue_db_path=path,queue_cipher=_storage_cipher())
    assert restored.pending_count()==1
    restored.close()
    dialog.close()


def test_online_request_is_submitted_to_service(qt_app):
    calls=[]
    class IPC:
        def send_request_submit(self,*args,**kwargs): calls.append((args,kwargs))
    state=TrayState(online=True)
    dialog=RequestDialog(state,IPC())
    dialog._submit()
    assert len(calls)==1 and calls[0][0][0]=='time_extension'
    assert state.pending_count()==0
    dialog.close()


def test_reconnect_keeps_unacknowledged_requests_after_process_interruption(tmp_path):
    from types import SimpleNamespace
    from agent.tray.app import OgkTrayApp
    path=tmp_path/'requests.sqlite'
    state=TrayState(queue_db_path=path,queue_cipher=_storage_cipher())
    first=state.add_offline_request('time_extension','first','2026-12-07T00:00:00Z')
    second=state.add_offline_request('time_extension','second','2026-12-07T00:01:00Z')
    calls=[]
    class IPC:
        def send_request_submit(self,*args,**kwargs):
            calls.append(kwargs['request_id'])
            if len(calls)==2:
                raise KeyboardInterrupt('Process interrupted before service ACK')
    with pytest.raises(KeyboardInterrupt):
        OgkTrayApp._flush_pending_requests(SimpleNamespace(state=state,ipc=IPC()))
    state.close()
    restored=TrayState(queue_db_path=path,queue_cipher=_storage_cipher())
    assert calls==[first['request_id'],second['request_id']]
    assert restored.pending_requests()==[second]
    restored.close()


def test_failed_reconnect_preserves_queue_without_duplicates(tmp_path):
    from types import SimpleNamespace
    from agent.tray.app import OgkTrayApp
    from agent.tray.ipc_client import IPCOfflineError
    state=TrayState(queue_db_path=tmp_path/'requests.sqlite',queue_cipher=_storage_cipher())
    entry=state.add_offline_request('time_extension','retry','2026-12-07T00:00:00Z')
    class IPC:
        def send_request_submit(self,*args,**kwargs): raise IPCOfflineError('Lost ACK')
    tray=SimpleNamespace(state=state,ipc=IPC())
    for _ in range(2): OgkTrayApp._flush_pending_requests(tray)
    assert state.pending_requests()==[entry]
    state.close()
