import threading
from agent.windows.session_events import SessionSignals,SessionStateProbe


def test_slow_snapshot_does_not_block_native_notification_or_overwrite_newer_lock():
    entered=threading.Event()
    release=threading.Event()
    def delayed(session):
        assert session==2
        entered.set()
        assert release.wait(2)
        return False,True
    signals=SessionSignals(session_id=2)
    probe=SessionStateProbe(2,signals,query=delayed)
    probe.start()
    try:
        assert entered.wait(1)
        assert signals.locked is None
        signals.event(0x2B1,7,2)
        assert signals.locked is True
        probe.stop.set()
        release.set()
    finally:
        release.set()
        probe.close()
    assert signals.locked is True


def test_other_session_notifications_do_not_change_child_state():
    signals=SessionSignals(session_id=2)
    signals.event(0x2B1,7,1)
    assert signals.locked is False and signals.generation==0
    signals.event(0x2B1,7,2)
    assert signals.locked is True
    signals.event(0x2B1,8,2)
    assert signals.locked is False


def test_snapshot_started_during_notification_settling_cannot_reverse_it():
    now=[10.]
    signals=SessionSignals(lambda:now[0],session_id=2)
    signals.event(0x2B1,7,2)
    generation=signals.generation
    signals.apply_snapshot(generation,(False,True),queried_at=10.1)
    assert signals.locked is True
    signals.apply_snapshot(generation,(False,True),queried_at=12.)
    assert signals.locked is False
