from datetime import datetime,timezone,timedelta
import json
from uuid import uuid4

import pytest

from agent.windows.broker import Broker
from agent.windows.runtime import RestartBudget

SID='S-1-5-21-1-2-3-1002'
NOW=datetime(2026,12,6,tzinfo=timezone.utc)


def message(kind='telemetry.sample'):
    return dict(schema_version=1,message_id=str(uuid4()),sent_at=NOW.isoformat(),session_id=2,child_sid=SID,
        message_type=kind,payload=dict(sampled_at=NOW.isoformat(),monotonic_ms=500,session_active=True,
            locked=False,sleeping=False,idle_seconds=0,tray_visible=True,foreground_executable='demo.exe') if kind=='telemetry.sample' else {})


def setup_broker():
    tick=[1.0]
    broker=Broker(SID,monotonic=lambda:tick[0],utcnow=lambda:NOW)
    broker.bind(2,99)
    return broker,tick


def send(broker,body,peer=(SID,2,99)):
    return json.loads(broker.exchange(json.dumps(body).encode(),peer))


@pytest.mark.parametrize('peer',[('S-1-5-18',2,99),(SID,3,99),(SID,2,100)])
def test_real_os_peer_must_match_launched_helper(peer):
    broker,_=setup_broker()
    with pytest.raises(PermissionError):
        send(broker,message(),peer)
    assert not broker.fresh()


def test_authenticated_lock_telemetry_wakes_enforcement():
    import threading
    broker,_=setup_broker()
    broker.enforcement_wake=threading.Event()
    body=message()
    body['payload']['locked']=True
    send(broker,body)
    assert broker.enforcement_wake.is_set() and broker.sample['locked']


def test_untrusted_peer_cannot_wake_enforcement():
    import threading
    broker,_=setup_broker()
    broker.enforcement_wake=threading.Event()
    with pytest.raises(PermissionError):
        send(broker,message(),(SID,2,100))
    assert not broker.enforcement_wake.is_set()


def test_sample_freshness_replay_and_session_reset():
    broker,tick=setup_broker()
    body=message()
    send(broker,body)
    assert broker.fresh()
    with pytest.raises(ValueError,match='replay'):
        send(broker,body)
    tick[0]=7
    assert not broker.fresh()
    broker.bind(3,101)
    assert broker.sample is None
    assert not broker.fresh()


@pytest.mark.parametrize('change',[
    {'window_title':'private'}, {'idle_seconds':True}, {'locked':0}, {'foreground_executable':'C:\\private.exe'},
    {'sampled_at':(NOW-timedelta(seconds=6)).isoformat()}, {'monotonic_ms':-1}])
def test_invalid_telemetry_is_not_credited(change):
    broker,_=setup_broker()
    body=message()
    body['payload'].update(change)
    with pytest.raises((ValueError,AssertionError)):
        send(broker,body)
    assert not broker.fresh()


def test_hidden_tray_and_untrusted_lock_request_fail_closed():
    broker,_=setup_broker()
    body=message()
    body['payload']['tray_visible']=False
    send(broker,body)
    assert not broker.fresh()
    with pytest.raises(PermissionError):
        send(broker,message('command.lock'))
    status=message('status.get')
    status['payload']={'action':'authorize_exit'}
    assert send(broker,status)['payload']['authorized'] is False


def test_stale_envelope_and_oversized_message_rejected():
    broker,_=setup_broker()
    body=message()
    body['sent_at']=(NOW-timedelta(seconds=31)).isoformat()
    with pytest.raises(ValueError,match='Stale'):
        send(broker,body)
    with pytest.raises(ValueError,match='4096'):
        broker.exchange(b' '*4097,(SID,2,99))


def test_restart_budget_limits_crash_loop():
    budget=RestartBudget()
    assert budget.permit(0)
    assert not budget.permit(1)
    assert budget.permit(2)
    assert budget.permit(6)
    assert budget.permit(14)
    assert budget.permit(30)
    assert not budget.permit(200)
    assert budget.permit(331)
