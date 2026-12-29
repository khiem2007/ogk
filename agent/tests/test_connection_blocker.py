"""Tests for WindowsConnectionBlocker and DNSLifecycle block/unblock toggle sync."""
from __future__ import annotations

import json
import os
from pathlib import Path
from types import SimpleNamespace

from dnslib import A, AAAA, CNAME, DNSRecord, QTYPE, RCODE, RR

from agent.dns.proxy import DNSProxy
from agent.windows.connection_blocker import (
    FIREWALL_RULE_V4,
    FIREWALL_RULE_V6,
    WindowsConnectionBlocker,
    reset_ipv4_tcp_connections,
)
from agent.windows.dns_lifecycle import DNSLifecycle


def test_connection_blocker_orders_firewall_before_tcp_reset_and_cleans_on_unblock():
    events: list[tuple[str, object]] = []

    def fake_runner(args: list[str]) -> int:
        events.append(("netsh", args))
        return 0

    def fake_reset(ips) -> int:
        events.append(("tcp_reset", sorted(ips)))
        return len(list(ips))

    blocker = WindowsConnectionBlocker(runner=fake_runner, tcp_resetter=fake_reset)

    # First block: IPv4 + IPv6
    count = blocker.sync_blocked_ips(
        {"57.144.144.141", "2a03:2880:f123:83:face:b00c:0:25de"},
        {"57.144.144.141", "142.250.1.100"},
    )
    assert count == 2
    assert blocker.applied_ips == frozenset({"57.144.144.141", "2a03:2880:f123:83:face:b00c:0:25de"})
    # Firewall rules must be applied BEFORE TCP reset so browser cannot reconnect immediately.
    netsh_indices = [i for i, (kind, _) in enumerate(events) if kind == "netsh"]
    reset_indices = [i for i, (kind, _) in enumerate(events) if kind == "tcp_reset"]
    assert max(netsh_indices) < min(reset_indices)
    add_v4 = [args for kind, args in events if kind == "netsh" and "add" in args and f"name={FIREWALL_RULE_V4}" in args]
    add_v6 = [args for kind, args in events if kind == "netsh" and "add" in args and f"name={FIREWALL_RULE_V6}" in args]
    assert add_v4 == [[
        "advfirewall", "firewall", "add", "rule",
        f"name={FIREWALL_RULE_V4}", "dir=out", "action=block",
        "profile=any", "enable=yes", "remoteip=57.144.144.141",
    ]]
    assert add_v6 == [[
        "advfirewall", "firewall", "add", "rule",
        f"name={FIREWALL_RULE_V6}", "dir=out", "action=block",
        "profile=any", "enable=yes", "remoteip=2a03:2880:f123:83:face:b00c:0:25de",
    ]]

    # Steady-state same IPs: no redundant netsh calls.
    events.clear()
    blocker.sync_blocked_ips(
        {"57.144.144.141", "2a03:2880:f123:83:face:b00c:0:25de"},
        set(),
    )
    assert events == []

    # Unblock: removes both rules cleanly.
    events.clear()
    blocker.sync_blocked_ips(frozenset(), frozenset())
    assert blocker.applied_ips == frozenset()
    assert ("netsh", ["advfirewall", "firewall", "delete", "rule", f"name={FIREWALL_RULE_V4}"]) in events
    assert ("netsh", ["advfirewall", "firewall", "delete", "rule", f"name={FIREWALL_RULE_V6}"]) in events
    assert not any(kind == "netsh" and "add" in args for kind, args in events)


def test_dns_lifecycle_block_unblock_reblock_and_parent_switch(tmp_path, monkeypatch):
    import agent.windows.dns_lifecycle as module

    monkeypatch.setenv("SystemRoot", "C:/Windows")
    monkeypatch.setattr(module.subprocess, "CREATE_NO_WINDOW", 0, raising=False)
    flushes = []
    monkeypatch.setattr(
        module.subprocess,
        "run",
        lambda *args, **kwargs: flushes.append(args) or SimpleNamespace(returncode=0),
    )

    synced: list[tuple[frozenset[str], frozenset[str]]] = []
    cleared = [0]

    class FakeBlocker:
        def __init__(self):
            self._ips: frozenset[str] = frozenset()

        @property
        def applied_ips(self) -> frozenset[str]:
            return self._ips

        def sync_blocked_ips(self, fw_ips, reset_ips=()):
            self._ips = frozenset(fw_ips)
            synced.append((frozenset(fw_ips), frozenset(reset_ips)))
            return len(reset_ips)

        def clear(self):
            self._ips = frozenset()
            cleared[0] += 1

    snapshot = json.loads(Path("contracts/fixtures/policy.valid.json").read_text(encoding="utf-8"))
    snapshot["policy_version"] = 1
    snapshot["policy"]["domains"] = {
        "mode": "blocklist",
        "hard_block": ["facebook.com"],
        "explicit_allow": [],
        "category_rules": [{"category": "social", "decision": "allow", "domains": ["facebook.com", "messenger.com"]}],
        "safesearch_enabled": False,
    }
    child_active = [True]
    blocker = FakeBlocker()
    lifecycle = DNSLifecycle(
        {"upstream": "1.1.1.1", "adapter_guids": ["{11111111-1111-1111-1111-111111111111}"]},
        tmp_path,
        lambda: snapshot,
        filtering_source=lambda: child_active[0],
        excluded_ips=("198.51.100.10",),
        connection_blocker=blocker,
    )

    def upstream(wire, tcp, timeout):
        query = DNSRecord.parse(wire)
        name = str(query.q.qname).rstrip(".").lower()
        reply = query.reply(ra=1)
        if name == "web.facebook.com":
            reply.add_answer(RR(query.q.qname, QTYPE.CNAME, ttl=3600, rdata=CNAME("star.c10r.facebook.com.")))
            if query.q.qtype == QTYPE.AAAA:
                reply.add_answer(RR("star.c10r.facebook.com.", QTYPE.AAAA, ttl=60, rdata=AAAA("2001:db8::fb")))
            else:
                reply.add_answer(RR("star.c10r.facebook.com.", QTYPE.A, ttl=60, rdata=A("203.0.113.35")))
        elif name == "www.messenger.com":
            reply.add_answer(RR(query.q.qname, QTYPE.CNAME, ttl=3600, rdata=CNAME("star.facebook.com.")))
            reply.add_answer(RR("star.facebook.com.", QTYPE.A, ttl=60, rdata=A("203.0.113.35")))
        else:
            reply.add_answer(RR(query.q.qname, QTYPE.A, ttl=60, rdata=A("203.0.113.99")))
        return reply.pack()

    lifecycle.proxy = DNSProxy(
        upstream_host="1.1.1.1",
        policy=lifecycle.policy,
        client_max_ttl=5,
        upstream_resolver=upstream,
        on_block=lifecycle._on_domain_blocked,
    )

    # Step 1: Blocked initially
    r1 = DNSRecord.parse(lifecycle.proxy.handle_wire(DNSRecord.question("web.facebook.com").pack(), "udp"))
    assert r1.header.rcode == RCODE.NXDOMAIN

    # Step 2: Unblock facebook.com -> child opens web.facebook.com (IPv4 + IPv6) & www.messenger.com
    snapshot["policy_version"] = 2
    snapshot["policy"]["domains"]["hard_block"] = []
    lifecycle.refresh_policy(2)
    lifecycle.flush_thread.join()
    assert synced[-1] == (frozenset(), frozenset())

    r2 = DNSRecord.parse(lifecycle.proxy.handle_wire(DNSRecord.question("web.facebook.com", "A").pack(), "udp"))
    assert r2.header.rcode == RCODE.NOERROR
    assert all(rr.ttl <= 5 for rr in r2.rr)
    r2_v6 = DNSRecord.parse(lifecycle.proxy.handle_wire(DNSRecord.question("web.facebook.com", "AAAA").pack(), "udp"))
    assert r2_v6.header.rcode == RCODE.NOERROR
    r2_msg = DNSRecord.parse(lifecycle.proxy.handle_wire(DNSRecord.question("www.messenger.com", "A").pack(), "udp"))
    assert r2_msg.header.rcode == RCODE.NOERROR

    # Step 3: Re-block facebook.com -> MUST block both IPv4 & IPv6 in firewall AND reset TCP!
    snapshot["policy_version"] = 3
    snapshot["policy"]["domains"]["hard_block"] = ["facebook.com"]
    lifecycle.refresh_policy(3)
    lifecycle.flush_thread.join()
    assert synced[-1] == (
        frozenset({"203.0.113.35", "2001:db8::fb"}),
        frozenset({"203.0.113.35", "2001:db8::fb"}),
    )
    r3 = DNSRecord.parse(lifecycle.proxy.handle_wire(DNSRecord.question("web.facebook.com", "A").pack(), "udp"))
    assert r3.header.rcode == RCODE.NXDOMAIN

    # Step 4: Switch to Parent -> firewall clears immediately!
    child_active[0] = False
    lifecycle.refresh_policy(3)
    lifecycle.flush_thread.join()
    assert synced[-1] == (frozenset(), frozenset())

    # Step 5: Switch back to Child -> firewall re-engages!
    child_active[0] = True
    lifecycle.refresh_policy(3)
    lifecycle.flush_thread.join()
    assert synced[-1][0] == frozenset({"203.0.113.35", "2001:db8::fb"})

    # Step 6: Unblock facebook.com again -> firewall clears immediately & DNS works!
    snapshot["policy_version"] = 4
    snapshot["policy"]["domains"]["hard_block"] = []
    lifecycle.refresh_policy(4)
    lifecycle.flush_thread.join()
    assert synced[-1] == (frozenset(), frozenset())
    r6 = DNSRecord.parse(lifecycle.proxy.handle_wire(DNSRecord.question("web.facebook.com", "A").pack(), "udp"))
    assert r6.header.rcode == RCODE.NOERROR

    lifecycle.close()
    assert cleared[0] >= 1


def test_reset_ipv4_tcp_connections_is_safe_on_unmatched_ip():
    # Uses a documentation TEST-NET IP that has no active TCP connections.
    closed = reset_ipv4_tcp_connections(["203.0.113.254"])
    assert closed == 0
    if os.name == "nt":
        assert reset_ipv4_tcp_connections([]) == 0
