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


def test_usage_keeps_previous_interval_executable_without_private_path(coordinator):
    from datetime import datetime, timedelta, timezone
    start = datetime.now(timezone.utc)
    coordinator.counter.credited_intervals = [(start, start + timedelta(seconds=2), 'Notepad.EXE', 2)]
    coordinator.usage_event(start, start + timedelta(seconds=2), 2, {'foreground_executable': 'chrome.exe'})
    event = coordinator.events.pending()[0]
    assert event['payload']['executable_name'] == 'notepad.exe'
    assert 'app_id' not in event['payload']
    coordinator.counter.credited_intervals = [(start, start + timedelta(seconds=2), r'C:\private\secret.exe', 2)]
    coordinator.usage_event(start, start + timedelta(seconds=2), 2, {})
    assert 'executable_name' not in coordinator.events.pending()[-1]['payload']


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


def test_disconnect_waits_two_seconds_and_requires_native_observation(coordinator):
    from concurrent.futures import Future
    from datetime import datetime,timedelta,timezone
    from agent.core.clock import FakeClock
    from agent.sync.effects import CommandEffects
    clock=FakeClock(datetime.now(timezone.utc))
    coordinator.clock=coordinator.effects.clock=clock
    class Native:
        calls=[]
        observed=False
        def disconnected(self,session):
            assert session==2
            return self.observed
        def request_disconnect(self,session):
            self.calls.append(session)
    native=coordinator.session_control=Native()
    command={'schema_version':1,'command_id':str(uuid4()),'command_type':'LOCK_SESSION',
        'issued_at':clock.now_utc().isoformat(),'expires_at':(clock.now_utc()+timedelta(seconds=30)).isoformat(),
        'payload':{},'status':'delivered'}
    result=Future()
    coordinator.bridge.commands.put((command,result))
    coordinator.commands(None,2,77)
    clock.advance(1.99)
    coordinator.commands(None,2,77)
    assert not result.done() and native.calls==[]
    clock.advance(.01)
    coordinator.commands(None,2,77)
    assert native.calls==[2] and not result.done()
    coordinator.commands(None,2,77)
    assert native.calls==[2]  # An API return alone is not confirmation.
    native.observed=True
    coordinator.commands(None,None,0)
    assert result.result().result_code=='SESSION_DISCONNECTED'
    assert coordinator.effects.manual_lock
    assert coordinator.broker.status['session_state']=='disconnected'
    recovered=CommandEffects.recovered(coordinator.state/'effects.sqlite',command)
    assert recovered==result.result()


def test_fallback_never_runs_after_command_expiry(coordinator):
    from concurrent.futures import Future
    from datetime import datetime,timedelta,timezone
    from agent.core.clock import FakeClock
    clock=FakeClock(datetime.now(timezone.utc))
    coordinator.clock=clock
    class Native:
        def disconnected(self,session): raise AssertionError('Expired command must not query/act')
        def request_disconnect(self,session): raise AssertionError('Expired command must not act')
    coordinator.session_control=Native()
    command={'schema_version':1,'command_id':str(uuid4()),'command_type':'LOCK_SESSION',
        'issued_at':clock.now_utc().isoformat(),'expires_at':(clock.now_utc()+timedelta(seconds=1)).isoformat(),
        'payload':{},'status':'delivered'}
    result=Future()
    coordinator.bridge.commands.put((command,result))
    coordinator.commands(None,2,77)
    clock.advance(2)
    coordinator.commands(None,2,77)
    assert result.result().status=='failed'
    assert not coordinator.effects.manual_lock


def test_policy_manual_lock_fallback_waits_two_seconds(coordinator):
    from datetime import datetime,timezone
    from agent.core.clock import FakeClock
    from agent.core.enforcement import GraceController
    clock=FakeClock(datetime(2026,12,7,12,tzinfo=timezone.utc))
    coordinator.clock=coordinator.effects.clock=clock
    coordinator.grace=GraceController(clock)
    coordinator.policy['policy']['manual_lock']=True
    coordinator.policy['policy']['schedule']=[]
    # Persist a manual override to exercise immediate deny independent of slots.
    coordinator.effects.connection.execute("INSERT INTO local_state VALUES ('manual_lock','true')")
    coordinator.effects.connection.commit()
    calls=[]
    class Native:
        def request_disconnect(self,session): calls.append(session)
    coordinator.session_control=Native()
    coordinator.decision(None,session=2)
    clock.advance(1.99)
    coordinator.decision(None,session=2)
    assert calls==[]
    clock.advance(.01)
    coordinator.decision(None,session=2)
    coordinator.decision(None,session=2)
    assert calls==[2]


def test_schedule_transition_locks_within_two_seconds_without_grace(coordinator):
    from datetime import datetime,timezone
    from agent.core.clock import FakeClock
    from agent.core.enforcement import GraceController
    clock=FakeClock(datetime(2026,12,7,12,tzinfo=timezone.utc))
    coordinator.clock=coordinator.effects.clock=clock
    coordinator.grace=GraceController(clock)
    policy=coordinator.policy['policy']
    policy.update(timezone='UTC',manual_lock=False,schedule=[{'day_of_week':0,'start':'12:00','end':'13:00'}])
    calls=[]
    class Native:
        def request_disconnect(self,session): calls.append(session)
    coordinator.session_control=Native()
    sample={'locked':False}
    assert coordinator.decision(sample,session=2).effective_allowed
    policy['schedule']=[{'day_of_week':1,'start':'12:00','end':'13:00'}]
    step=coordinator.decision(sample,session=2)
    assert step.grace_remaining_seconds==0
    assert not step.effective_allowed
    assert calls==[]
    clock.advance(1.99)
    coordinator.decision(sample,session=2)
    assert calls==[]
    clock.advance(.01)
    coordinator.decision(sample,session=2)
    assert calls==[2]


def test_quota_fallback_timer_does_not_consume_the_sixty_second_grace(coordinator):
    from datetime import datetime,timezone
    from agent.core.clock import FakeClock
    from agent.core.enforcement import GraceController
    clock=FakeClock(datetime(2026,12,7,12,tzinfo=timezone.utc))
    coordinator.clock=coordinator.effects.clock=clock
    coordinator.grace=GraceController(clock)
    policy=coordinator.policy['policy']
    policy.update(timezone='UTC',manual_lock=False,schedule=[{'day_of_week':0,'start':'12:00','end':'13:00'}])
    policy['quotas']={'total_daily_seconds':60,'category_daily_seconds':{}}
    calls=[]
    class Native:
        def request_disconnect(self,session): calls.append(session)
    coordinator.session_control=Native()
    sample={'locked':False}
    assert coordinator.decision(sample,session=2).effective_allowed
    coordinator.counter.connection.execute(
        "INSERT OR REPLACE INTO usage (day, app_id, seconds) VALUES ('2026-12-07', '', 60)"
    )
    coordinator.counter.connection.commit()
    assert coordinator.decision(sample,session=2).grace_remaining_seconds==60
    clock.advance(59)
    assert coordinator.decision(sample,session=2).effective_allowed
    clock.advance(1)
    assert not coordinator.decision(sample,session=2).effective_allowed
    assert calls==[]
    clock.advance(1.99)
    coordinator.decision(sample,session=2)
    assert calls==[]
    clock.advance(.01)
    coordinator.decision(sample,session=2)
    assert calls==[2]


def test_crash_after_disconnect_recovers_result_without_native_replay(coordinator):
    from concurrent.futures import Future
    from datetime import datetime,timedelta,timezone
    class Native:
        def disconnected_child(self): return 2
        def request_disconnect(self,session): raise AssertionError('Do not repeat native side effect')
    coordinator.session_control=Native()
    now=datetime.now(timezone.utc)
    command={'schema_version':1,'command_id':str(uuid4()),'command_type':'LOCK_SESSION',
        'issued_at':now.isoformat(),'expires_at':(now+timedelta(seconds=30)).isoformat(),
        'payload':{},'status':'delivered'}
    result=Future()
    coordinator.bridge.commands.put((command,result))
    coordinator.commands(None,None,0)
    assert result.result().result_code=='SESSION_DISCONNECTED'
    assert coordinator.effects.manual_lock


def test_block_reports_minimize_domains_and_stop_after_deletion(coordinator):
    app_id = coordinator.policy['policy']['apps'][0]['app_id']
    coordinator.record_app_block(app_id)
    coordinator.record_domain_block('private.sub.example.org')
    coordinator.record_domain_block('localhost')
    coordinator.bridge.deleted = True
    coordinator.record_domain_block('deleted.test')
    app, domain = coordinator.events.pending()
    assert app['payload']['rule_id'] == app_id
    assert domain['payload']['domain'] == 'example.org'
    assert 'private' not in json.dumps(domain)


def test_record_block_events_and_extra_time_remaining_fallback(coordinator):
    from datetime import datetime, timedelta, timezone
    from agent.core.clock import FakeClock
    from agent.core.enforcement import GraceController

    app_id = coordinator.policy['policy']['apps'][0]['app_id']
    coordinator.record_app_block(app_id, category='games')
    coordinator.record_domain_block('facebook.com')
    queued = coordinator.events.pending()
    assert [ev['event_type'] for ev in queued] == ['app.blocked', 'domain.blocked']
    assert queued[0]['payload'] == {'rule_id': app_id, 'reason_code': 'APP_BLOCKED', 'subject_type': 'app', 'category': 'games'}
    assert queued[1]['payload']['reason_code'] == 'DOMAIN_BLOCKED'
    assert queued[1]['payload']['subject_type'] == 'domain'

    # When outside schedule, remaining_seconds fallback must still include EXTRA_TIME grants.
    clock = FakeClock(datetime(2026, 12, 7, 12, tzinfo=timezone.utc))
    coordinator.clock = coordinator.effects.clock = clock
    coordinator.grace = GraceController(clock)
    policy = coordinator.policy['policy']
    policy.update(
        timezone='UTC',
        manual_lock=False,
        schedule=[{'day_of_week': 1, 'start': '12:00', 'end': '13:00'}],
        quotas={'total_daily_seconds': 3600, 'category_daily_seconds': {}},
    )
    coordinator.effects.update_server_grants(
        [{
            'grant_id': str(uuid4()),
            'device_id': coordinator.policy['device_id'],
            'valid_from': (clock.now_utc() - timedelta(minutes=1)).isoformat(),
            'valid_until': (clock.now_utc() + timedelta(minutes=30)).isoformat(),
            'scope': {'local_date': '2026-12-07', 'amount_seconds': 900},
        }],
        coordinator.policy['device_id'],
    )
    coordinator.decision({'locked': False}, session=2)
    assert coordinator.broker.status['remaining_seconds'] == 4500


def test_record_domain_block_is_thread_safe_from_dns_worker_thread(coordinator):
    import threading
    errors = []

    def worker():
        try:
            coordinator.record_domain_block('tiktok.com')
        except Exception as exc:
            errors.append(exc)

    thread = threading.Thread(target=worker)
    thread.start()
    thread.join(timeout=5)
    assert not errors, f'Cross-thread record_domain_block raised: {errors}'
    queued = coordinator.events.pending()
    assert len(queued) == 1
    assert queued[0]['event_type'] == 'domain.blocked'
    assert queued[0]['payload']['reason_code'] == 'DOMAIN_BLOCKED'


def test_record_domain_query_preserves_compound_tld_and_stops_after_deletion(coordinator):
    coordinator.record_domain_query('portal.hcm.edu.vn')
    coordinator.record_domain_query('www.khanacademy.org')
    coordinator.record_domain_query('localhost')
    coordinator.bridge.deleted = True
    coordinator.record_domain_query('deleted.example.org')
    queued = coordinator.events.pending()
    assert [ev['event_type'] for ev in queued] == ['domain_query', 'domain_query']
    assert [ev['payload']['subject'] for ev in queued] == ['hcm.edu.vn', 'khanacademy.org']
    assert all(ev['payload']['duration_sec'] == 0 for ev in queued)
    assert all(ev['payload']['policy_id'] == f"v{coordinator.policy['policy_version']}" for ev in queued)


def test_record_activity_event_enforces_nt2_subject_validation(coordinator):
    coordinator.record_activity_event('app_start', 'Chrome.EXE', duration_sec=0)
    coordinator.record_activity_event('app_stop', 'Chrome.EXE', duration_sec=45)
    coordinator.record_activity_event('quota_warning', '5m')
    coordinator.record_activity_event('locked', 'OUTSIDE_SCHEDULE')
    queued = coordinator.events.pending()
    assert [(ev['event_type'], ev['payload']['subject'], ev['payload']['duration_sec']) for ev in queued] == [
        ('app_start', 'chrome.exe', 0),
        ('app_stop', 'chrome.exe', 45),
        ('quota_warning', '5m', 0),
        ('locked', 'OUTSIDE_SCHEDULE', 0),
    ]
    with pytest.raises(ValueError):
        coordinator.record_activity_event('app_start', r'C:\Users\Child\secret.exe')
    with pytest.raises(ValueError):
        coordinator.record_activity_event('domain_query', 'https://example.org/private')


def test_warning_remaining_tracks_schedule_end_adjacent_slots_category_and_grace(coordinator):
    from datetime import datetime, timedelta, timezone
    from agent.core.clock import FakeClock
    from agent.core.enforcement import GraceController

    # 2026-12-07 is Monday (weekday == 0).
    # Schedule 09:00-11:00, daily quota = 2 hours (7200s). At 10:55, only 5m remain before schedule end.
    clock = FakeClock(datetime(2026, 12, 7, 10, 55, tzinfo=timezone.utc))
    coordinator.clock = coordinator.effects.clock = clock
    coordinator.grace = GraceController(clock)
    policy = coordinator.policy['policy']
    policy.update(
        timezone='UTC',
        manual_lock=False,
        schedule=[{'day_of_week': 0, 'start': '09:00', 'end': '11:00'}],
        quotas={'total_daily_seconds': 7200, 'category_daily_seconds': {}},
    )
    coordinator.decision({'locked': False}, session=2)
    assert coordinator.broker.status['remaining_seconds'] == 7200
    assert coordinator.broker.status['warning_remaining_seconds'] == 300
    assert coordinator.broker.status['remaining_limit_source'] == 'schedule'
    assert coordinator.broker.status['quota_available'] is True

    # Adjacent schedule slots (09:00-11:00 + 11:00-13:00) must NOT falsely warn at 10:55.
    policy['schedule'] = [
        {'day_of_week': 0, 'start': '09:00', 'end': '11:00'},
        {'day_of_week': 0, 'start': '11:00', 'end': '13:00'},
    ]
    coordinator.decision({'locked': False}, session=2)
    assert coordinator.broker.status['warning_remaining_seconds'] == 7200

    # Foreground app category quota remaining (60s left) must lower warning_remaining_seconds.
    app = policy['apps'][0]
    app['decision'] = 'allow'
    app['category'] = 'games'
    policy['quotas'] = {'total_daily_seconds': 7200, 'category_daily_seconds': {'games': 360}}
    day = '2026-12-07'
    coordinator.counter._credit(day, app['app_id'], 300)
    coordinator.counter.connection.commit()
    coordinator.decision({'locked': False, 'foreground_executable': app['executable_name']}, session=2)
    assert coordinator.broker.status['remaining_seconds'] == 6900
    assert coordinator.broker.status['warning_remaining_seconds'] == 60

    # Hitting category quota triggers 60s grace: warning_remaining_seconds=0 and grace_remaining_seconds=60.
    coordinator.counter._credit(day, app['app_id'], 60)
    coordinator.counter.connection.commit()
    coordinator.decision({'locked': False, 'foreground_executable': app['executable_name']}, session=2)
    assert coordinator.broker.status['grace_remaining_seconds'] == 60
    assert coordinator.broker.status['warning_remaining_seconds'] == 0
    assert coordinator.broker.status['remaining_seconds'] == 0

    # Active TEMPORARY_TIME_EXEMPTION expiring in 5 minutes while outside schedule warns at 300s.
    policy['schedule'] = [{'day_of_week': 0, 'start': '09:00', 'end': '11:00'}]
    clock.advance(360)  # 11:01 UTC -> outside schedule
    coordinator.effects.apply({
        'schema_version': 1,
        'command_id': str(uuid4()),
        'command_type': 'TEMPORARY_TIME_EXEMPTION',
        'issued_at': clock.now_utc().isoformat(),
        'expires_at': (clock.now_utc() + timedelta(minutes=5)).isoformat(),
        'payload': {'grant_id': str(uuid4()), 'duration_seconds': 900, 'scope': 'time_limits'},
        'status': 'delivered',
    })
    clock.advance(600)  # 15m exemption -> 5m (300s) left
    coordinator.decision({'locked': False}, session=2)
    assert coordinator.broker.status['warning_remaining_seconds'] == 300
