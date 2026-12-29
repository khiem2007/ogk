"""Session filtering tests without changing adapters or launching native actions."""
import json
from pathlib import Path
from types import SimpleNamespace

from dnslib import A, DNSRecord, QTYPE, RCODE, RR

from agent.dns.proxy import DNSProxy
from agent.windows.broker import Broker
from agent.windows.dns_lifecycle import DNSLifecycle
from agent.windows.runtime import Runtime
from agent.tests.test_windows_coordinator import coordinator


def test_dns_worker_does_not_access_service_owned_sqlite(coordinator):
    from concurrent.futures import ThreadPoolExecutor
    broker = Broker('S-1-5-21-1-2-3-1002', monotonic=lambda: 10)
    broker.bind(2, 123)
    broker.sample = {'tray_visible': True, 'session_active': True, 'sleeping': False}
    broker.received_at = 10
    runtime = SimpleNamespace(broker=broker, session=2, coordinator=coordinator)
    with ThreadPoolExecutor(max_workers=1) as worker:
        assert worker.submit(Runtime.dns_filtering_active, runtime).result()
        coordinator.bridge.deleted = True
        assert not worker.submit(Runtime.dns_filtering_active, runtime).result()


def test_dns_filtering_requires_active_fresh_supervised_session():
    broker = Broker('S-1-5-21-1-2-3-1002', monotonic=lambda: 10)
    broker.bind(2, 123)
    runtime = SimpleNamespace(broker=broker, session=2, coordinator=None)
    assert not Runtime.dns_filtering_active(runtime)
    broker.sample = {'tray_visible': True, 'session_active': True, 'sleeping': False}
    broker.received_at = 10
    assert Runtime.dns_filtering_active(runtime)
    runtime.session = None  # Parent console becomes active.
    assert not Runtime.dns_filtering_active(runtime)
    runtime.session = 3
    assert not Runtime.dns_filtering_active(runtime)
    runtime.session = 2
    broker.received_at = 0
    assert not Runtime.dns_filtering_active(runtime)
    broker.received_at = 10
    broker.sample['session_active'] = False
    assert not Runtime.dns_filtering_active(runtime)


def test_parent_queries_forward_and_child_rules_return_after_switch(tmp_path):
    active = [True]
    snapshot = json.loads(Path('contracts/fixtures/policy.valid.json').read_text())
    snapshot['policy']['domains'].update(hard_block=['blocked.example.test'], safesearch_enabled=True)
    lifecycle = DNSLifecycle({'upstream': '1.1.1.1', 'adapter_guids': ['{11111111-1111-1111-1111-111111111111}']}, tmp_path,
                             lambda: snapshot, filtering_source=lambda: active[0])
    queries = []
    def upstream(wire, tcp, timeout):
        query = DNSRecord.parse(wire)
        queries.append(str(query.q.qname))
        response = query.reply(ra=1)
        response.add_answer(RR(query.q.qname, QTYPE.A, ttl=60, rdata=A('203.0.113.8')))
        return response.pack()
    proxy = DNSProxy(upstream_host='1.1.1.1', policy=lifecycle.policy, upstream_resolver=upstream)
    def query(name):
        return DNSRecord.parse(proxy.handle_wire(DNSRecord.question(name).pack(), 'udp'))
    assert query('blocked.example.test').header.rcode == RCODE.NXDOMAIN
    active[0] = False
    assert query('blocked.example.test').header.rcode == RCODE.NOERROR
    query('www.google.com')
    assert queries[-1] == 'www.google.com.'  # Parent does not receive forced SafeSearch.
    active[0] = True
    assert query('blocked.example.test').header.rcode == RCODE.NXDOMAIN
    query('www.google.com')
    assert queries[-1] == 'forcesafesearch.google.com.'


def test_session_change_flushes_dns_even_without_policy_version_change(tmp_path, monkeypatch):
    import agent.windows.dns_lifecycle as module
    monkeypatch.setenv('SystemRoot', 'C:/Windows')
    monkeypatch.setattr(module.subprocess, 'CREATE_NO_WINDOW', 0, raising=False)
    active = [True]
    calls = []
    monkeypatch.setattr(module.subprocess, 'run', lambda *a, **kw: calls.append(a) or SimpleNamespace(returncode=0))
    lifecycle = DNSLifecycle({'upstream': '1.1.1.1', 'adapter_guids': ['{11111111-1111-1111-1111-111111111111}']}, tmp_path,
                             lambda: None, filtering_source=lambda: active[0])
    lifecycle.refresh_policy(1)
    lifecycle.flush_thread.join()
    active[0] = False
    lifecycle.refresh_policy(1)
    lifecycle.flush_thread.join()
    assert len(calls) == 2
    lifecycle.refresh_policy(1)
    assert len(calls) == 2
    lifecycle.close()
    assert lifecycle.policy_version == 0
    assert lifecycle.flushed_generation == -1


def test_failed_rollback_retains_listener_and_backup_until_recovery(tmp_path, monkeypatch):
    import pytest
    import agent.windows.dns_lifecycle as module
    from contextlib import nullcontext

    guid = '11111111-1111-1111-1111-111111111111'
    lifecycle = DNSLifecycle({'upstream': '192.0.2.53', 'adapter_guids': [guid]}, tmp_path, lambda: None)
    def fail_apply(driver, adapter, backup):
        backup.write_text('{}')
        raise RuntimeError('partial change')

    def fail_restore(*args):
        raise RuntimeError('adapter unavailable')

    monkeypatch.setattr(module, 'DNSProxyServer', lambda *args: nullcontext(object()))
    monkeypatch.setattr(module, 'activate_loopback', fail_apply)
    monkeypatch.setattr(module, 'restore_dns', fail_restore)
    with pytest.raises(RuntimeError, match='backup retained'):
        lifecycle.start()
    backup = tmp_path / (guid + '.json')
    assert len(lifecycle.servers) == 2 and backup.exists()
    assert lifecycle.changed == [(guid, backup)]
    monkeypatch.setattr(module, 'restore_dns', lambda *args: None)
    lifecycle.close()
    assert not lifecycle.servers and not lifecycle.changed and not backup.exists()
