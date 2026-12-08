from datetime import datetime,timedelta,timezone
from dataclasses import replace
from uuid import uuid4
import pytest

from agent.core.clock import FakeClock
from agent.sync.effects import CommandEffects
from agent.sync.commands import CommandInbox

START=datetime(2026,12,6,10,tzinfo=timezone.utc)


def command(kind='TEMPORARY_TIME_EXEMPTION'):
    return dict(schema_version=1,command_id=str(uuid4()),command_type=kind,issued_at=START.isoformat(),
        expires_at=(START+timedelta(minutes=2)).isoformat(),status='delivered',
        payload={'grant_id':str(uuid4()),'scope':'time_limits','duration_seconds':900} if kind=='TEMPORARY_TIME_EXEMPTION' else {})


def test_grant_replay_restart_and_crash_before_ack_do_not_extend_expiry(tmp_path):
    clock=FakeClock(START)
    database=tmp_path/'effects.db'
    effects=CommandEffects(database,clock,'Asia/Bangkok')
    item=command()
    effects.apply(item)
    end=effects.grants()[0].expires_at
    effects.close()
    clock.advance(180)
    effects=CommandEffects(database,clock,'Asia/Bangkok')
    inbox=CommandInbox(tmp_path/'commands.db',clock)
    inbox.ingest(item)
    class Executor:
        def recover(self,body): return CommandEffects.recovered(database,body)
        def execute(self,body): raise AssertionError('Effect must not be re-executed')
    assert inbox.process(Executor())==1
    assert effects.grants()[0].expires_at==end
    assert 'executed' in inbox.connection.execute('SELECT result FROM commands').fetchone()[0]
    inbox.close()
    effects.close()


def test_lock_requires_confirmation_and_manual_state_survives_restart(tmp_path):
    clock=FakeClock(START)
    effects=CommandEffects(tmp_path/'state.db',clock,'UTC')
    item=command('LOCK_SESSION')
    with pytest.raises(RuntimeError,match='confirmation'): effects.apply(item)
    effects.apply(item,session_locked=True)
    effects.close()
    effects=CommandEffects(tmp_path/'state.db',clock,'UTC')
    assert effects.manual_lock
    effects.apply(command('CLEAR_MANUAL_LOCK'))
    assert not effects.manual_lock
    effects.close()


def test_expired_command_has_no_effect_and_conflicting_replay_is_rejected(tmp_path):
    clock=FakeClock(START)
    effects=CommandEffects(tmp_path/'state.db',clock,'UTC')
    item=command()
    effects.apply(item)
    changed=dict(item,payload=dict(item['payload'],grant_id=str(uuid4())))
    with pytest.raises(ValueError,match='Conflicting'): effects.apply(changed)
    clock.advance(180)
    assert effects.apply(command('LOCK_SESSION'),session_locked=True).result_code=='COMMAND_EXPIRED'
    assert not effects.manual_lock
    effects.close()
