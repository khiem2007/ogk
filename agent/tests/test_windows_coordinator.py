"""Service integration boundaries without launching privileged Windows actions."""
import base64
import json
from pathlib import Path
import threading
from uuid import uuid4,uuid5,NAMESPACE_DNS

import pytest

from agent.core.clock import SystemClock
from agent.core.counter import UsageCounter
from agent.sync.requests import RequestOutbox
from agent.windows.broker import Broker
from agent.windows.coordinator import Coordinator


@pytest.fixture
def coordinator(tmp_path):
    counter=UsageCounter(tmp_path/'usage.sqlite',SystemClock(),'UTC')
    config={'timezone':'UTC','server':{'url':'https://localhost:8443',
        'pins':['sha256/'+base64.b64encode(b'a'*32).decode()],'policy_keys':{}}}
    value=Coordinator(config,tmp_path,counter,Broker('S-1-5-21-1-2-3-1002'),threading.Event())
    value.policy=json.loads(Path('contracts/fixtures/policy.valid.json').read_text())
    try:
        yield value
    finally:
        value.events.close()
        value.effects.close()
        counter.close()


def test_tray_name_resolves_to_signed_app_and_duplicate_keeps_original_time(coordinator):
    app=coordinator.policy['policy']['apps'][0]
    payload={'request_id':str(uuid4()),'request_type':'app_exception','reason':'Need this app',
        'app_id':str(uuid5(NAMESPACE_DNS,app['executable_name'].lower())),'duration_seconds':1800}
    coordinator.submit_request(payload)
    coordinator.submit_request(payload)
    store=RequestOutbox(coordinator.state/'requests.sqlite')
    try:
        queued=store.pending()
        assert len(queued)==1
        assert queued[0]['payload']['app_id']==app['app_id']
    finally:
        store.close()


def test_tray_cannot_invent_an_application_or_submit_after_data_deletion(coordinator):
    payload={'request_id':str(uuid4()),'request_type':'app_exception','reason':'Need this app',
        'app_id':str(uuid4()),'duration_seconds':1800}
    with pytest.raises(ValueError,match='verified policy'):
        coordinator.submit_request(payload)
    coordinator.bridge.deleted=True
    with pytest.raises(PermissionError):
        coordinator.submit_request(payload)


def test_completed_delete_erases_credentials_and_does_not_start_network(coordinator):
    coordinator.effects.connection.execute("INSERT INTO local_state VALUES ('deleted','true')")
    coordinator.effects.connection.commit()
    coordinator.bridge.deleted=True
    coordinator.bridge.delete_acknowledged=True
    (coordinator.state/'credentials.dpapi').write_bytes(b'ciphertext')
    (coordinator.state/'credentials.refresh-pending').write_text('pending')
    coordinator.start()
    assert coordinator.worker.thread.ident is None
    coordinator.close()
    assert not (coordinator.state/'credentials.dpapi').exists()
    assert not (coordinator.state/'credentials.refresh-pending').exists()


def test_late_locked_sample_cannot_apply_an_expired_pending_command(coordinator):
    from concurrent.futures import Future
    from datetime import datetime,timedelta,timezone
    now=datetime.now(timezone.utc)
    command={'schema_version':1,'command_id':str(uuid4()),'command_type':'LOCK_SESSION',
        'issued_at':(now-timedelta(minutes=5)).isoformat(),'expires_at':(now-timedelta(seconds=1)).isoformat(),
        'payload':{},'status':'delivered'}
    result=Future()
    result.set_running_or_notify_cancel()
    coordinator.pending_lock=(command,result,77)
    coordinator.commands({'locked':True,'session_active':True},2,77)
    assert result.result().status=='failed'
    assert coordinator.pending_lock is None
    assert coordinator.effects.manual_override is not True
