import socket
import struct
from collections.abc import Callable

import pytest
from dnslib import A, AAAA, CNAME, DNSRecord, QTYPE, RCODE, RR

from agent.dns.proxy import DNSProxy, DNSProxyServer, DNSResponseCache
from agent.dns.rules import DomainPolicy


def make_upstream(
    calls: list[bool],
) -> Callable[[bytes, bool, float], bytes]:
    def resolve(query_data: bytes, tcp: bool, timeout: float) -> bytes:
        calls.append(tcp)
        query = DNSRecord.parse(query_data)
        response = query.reply(ra=1)
        response.add_answer(
            RR(query.q.qname, QTYPE.A, ttl=60, rdata=A("203.0.113.8"))
        )
        return response.pack()

    return resolve


def udp_query(address: tuple[str, int], query: DNSRecord) -> DNSRecord:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
        client.settimeout(2.0)
        client.sendto(query.pack(), address)
        response, _ = client.recvfrom(4096)
    return DNSRecord.parse(response)


def tcp_query(address: tuple[str, int], query: DNSRecord) -> DNSRecord:
    wire_query = query.pack()
    with socket.create_connection(address, timeout=2.0) as client:
        client.sendall(struct.pack("!H", len(wire_query)) + wire_query)
        response_length = struct.unpack("!H", client.recv(2))[0]
        response = bytearray()
        while len(response) < response_length:
            response.extend(client.recv(response_length - len(response)))
    return DNSRecord.parse(bytes(response))


@pytest.mark.parametrize(("protocol", "exchange"), [("udp", udp_query), ("tcp", tcp_query)])
def test_loopback_proxy_forwards_udp_and_tcp(
    protocol: str,
    exchange: Callable[[tuple[str, int], DNSRecord], DNSRecord],
) -> None:
    calls: list[bool] = []
    proxy = DNSProxy(
        upstream_host="1.1.1.1",
        policy=DomainPolicy("blocklist"),
        upstream_resolver=make_upstream(calls),
    )
    with DNSProxyServer(proxy, port=0) as server:
        query = DNSRecord.question("educational.example.test", "A")
        query.header.id = 1234
        response = exchange(server.address, query)

    assert response.header.id == 1234
    assert response.header.rcode == RCODE.NOERROR
    assert str(response.rr[0].rdata) == "203.0.113.8"
    assert calls == [protocol == "tcp"]


def test_proxy_blocks_hard_block_without_upstream_query() -> None:
    calls: list[bool] = []
    proxy = DNSProxy(
        upstream_host="1.1.1.1",
        policy=DomainPolicy("blocklist", hard_block=("blocked.example.test",)),
        upstream_resolver=make_upstream(calls),
    )
    query = DNSRecord.question("sub.blocked.example.test", "A")

    response = DNSRecord.parse(proxy.handle_wire(query.pack(), "udp"))

    assert response.header.rcode == RCODE.NXDOMAIN
    assert calls == []


@pytest.mark.parametrize(('kind','address','rdata'),[
    ('A','216.239.38.120',A),('AAAA','2001:4860:4802:32::78',AAAA)])
def test_safesearch_returns_complete_forced_address_chain(kind,address,rdata) -> None:
    calls: list[bool] = []
    def upstream(query_data,tcp,timeout):
        query=DNSRecord.parse(query_data)
        assert str(query.q.qname) in ('forcesafesearch.google.com.','www.google.com.')
        assert query.q.qtype==QTYPE.reverse[kind]
        calls.append(tcp)
        response=query.reply(ra=1)
        response.add_answer(RR(query.q.qname,query.q.qtype,ttl=60,rdata=rdata(address)))
        return response.pack()
    proxy = DNSProxy(
        upstream_host="1.1.1.1",
        policy=DomainPolicy("blocklist", safesearch_enabled=True),
        upstream_resolver=upstream,
    )
    query = DNSRecord.question("www.google.com", kind)

    response = DNSRecord.parse(proxy.handle_wire(query.pack(), "udp"))

    assert response.header.rcode == RCODE.NOERROR
    assert response.rr[0].rtype == QTYPE.CNAME
    assert str(response.rr[0].rdata) == "forcesafesearch.google.com."
    assert response.rr[1].rtype==QTYPE.reverse[kind]
    assert str(response.rr[1].rdata)==address
    assert response.rr[0].ttl==60
    assert calls == [False]
    # Cache the upstream target, without caching the policy-dependent rewrite.
    proxy.handle_wire(query.pack(),'udp')
    assert calls == [False]
    proxy.policy=DomainPolicy('blocklist',safesearch_enabled=False)
    proxy.handle_wire(query.pack(),'udp')
    assert calls == [False,False]


def test_safesearch_target_failure_does_not_fall_back_to_unfiltered_google():
    calls=[]
    def offline(query_data,tcp,timeout):
        calls.append(str(DNSRecord.parse(query_data).q.qname))
        raise socket.timeout()
    proxy=DNSProxy(upstream_host='1.1.1.1',policy=DomainPolicy('blocklist',safesearch_enabled=True),upstream_resolver=offline)
    response=DNSRecord.parse(proxy.handle_wire(DNSRecord.question('www.google.com').pack(),'udp'))
    assert response.header.rcode==RCODE.SERVFAIL
    assert calls==['forcesafesearch.google.com.']


def test_safesearch_disabled_forwards_ordinary_google_answer() -> None:
    calls: list[bool] = []
    proxy = DNSProxy(
        upstream_host="1.1.1.1",
        policy=DomainPolicy("blocklist", safesearch_enabled=False),
        upstream_resolver=make_upstream(calls),
    )

    response = DNSRecord.parse(
        proxy.handle_wire(DNSRecord.question("www.google.com", "A").pack(), "udp")
    )

    assert response.rr[0].rtype == QTYPE.A
    assert calls == [False]


def test_cache_respects_ttl_and_rewrites_query_id() -> None:
    now = [0.0]
    cache = DNSResponseCache(max_entries=1, max_ttl=30, clock=lambda: now[0])
    from dnslib import EDNS0
    query = DNSRecord.question("cache.example.test", "A")
    response = query.reply()
    response.add_ar(EDNS0(flags="do", udp_len=1232))
    response.add_answer(RR(query.q.qname, QTYPE.A, ttl=20, rdata=A("203.0.113.9")))
    cache.put(query.pack(), "udp", response.pack())

    now[0] = 4
    second_query = DNSRecord.question("cache.example.test", "A")
    second_query.header.id = (query.header.id + 1) % 65536
    cached = DNSRecord.parse(cache.get(second_query.pack(), "udp"))
    assert cached.header.id == second_query.header.id
    assert cached.rr[0].ttl == 16
    assert cached.ar[0].ttl == response.ar[0].ttl

    now[0] = 21
    assert cache.get(second_query.pack(), "udp") is None


def test_cache_is_bounded() -> None:
    cache = DNSResponseCache(max_entries=1, max_ttl=30, clock=lambda: 0.0)
    first = DNSRecord.question("first.example.test", "A")
    second = DNSRecord.question("second.example.test", "A")
    response = first.reply()
    response.add_answer(RR(first.q.qname, QTYPE.A, ttl=20, rdata=A("203.0.113.10")))
    cache.put(first.pack(), "udp", response.pack())
    response = second.reply()
    response.add_answer(RR(second.q.qname, QTYPE.A, ttl=20, rdata=A("203.0.113.11")))
    cache.put(second.pack(), "udp", response.pack())

    assert cache.get(first.pack(), "udp") is None
    assert cache.get(second.pack(), "udp") is not None


def test_truncated_udp_upstream_response_retries_over_tcp() -> None:
    protocols: list[bool] = []

    def resolve(query_data: bytes, tcp: bool, timeout: float) -> bytes:
        protocols.append(tcp)
        query = DNSRecord.parse(query_data)
        response = query.reply()
        if not tcp:
            response.header.tc = 1
            return response.pack()
        response.add_answer(RR(query.q.qname, QTYPE.A, ttl=30, rdata=A("203.0.113.12")))
        return response.pack()

    proxy = DNSProxy(upstream_host="1.1.1.1", upstream_resolver=resolve)
    response = DNSRecord.parse(
        proxy.handle_wire(DNSRecord.question("retry.example.test", "A").pack(), "udp")
    )

    assert response.header.rcode == RCODE.NOERROR
    assert response.rr
    assert protocols == [False, True]


def test_upstream_timeout_returns_servfail_without_logging_query_name(caplog: pytest.LogCaptureFixture) -> None:
    query_name = "private-child-query.example.test"

    def timeout(query_data: bytes, tcp: bool, request_timeout: float) -> bytes:
        raise socket.timeout()

    proxy = DNSProxy(upstream_host="1.1.1.1", upstream_resolver=timeout)
    response = DNSRecord.parse(
        proxy.handle_wire(DNSRecord.question(query_name, "A").pack(), "udp")
    )

    assert response.header.rcode == RCODE.SERVFAIL
    assert query_name not in caplog.text


def test_proxy_rejects_loopback_upstream_and_non_loopback_listener() -> None:
    with pytest.raises(ValueError, match="non-loopback"):
        DNSProxy(upstream_host="127.0.0.1")
    with pytest.raises(ValueError, match="non-loopback"):
        DNSProxy(upstream_host="::ffff:127.0.0.1")
    with pytest.raises(ValueError, match="numeric IP"):
        DNSProxy(upstream_host="dns.example.test")
    proxy = DNSProxy(upstream_host="1.1.1.1", upstream_resolver=make_upstream([]))
    with pytest.raises(ValueError, match="loopback"):
        DNSProxyServer(proxy, host="0.0.0.0")
    with pytest.raises(ValueError, match="loopback"):
        DNSProxyServer(proxy, host="::")


def test_ipv6_loopback_listener_answers_udp_and_tcp() -> None:
    proxy = DNSProxy(upstream_host="1.1.1.1", upstream_resolver=make_upstream([]))
    try:
        server = DNSProxyServer(proxy, host="::1", port=0)
        server.start()
    except OSError as error:
        pytest.skip(f"IPv6 loopback unavailable: {error}")
    try:
        for tcp in (False, True):
            query = DNSRecord.question("example.com")
            response = DNSRecord.parse(query.send("::1", server.address[1], tcp=tcp, ipv6=True, timeout=2))
            assert response.header.id == query.header.id
            assert response.header.qr
    finally:
        server.close()


def test_ipv6_upstream_uses_ipv6_socket(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, bool]] = []

    def fake_send(
        request: DNSRecord,
        host: str,
        port: int,
        tcp: bool = False,
        timeout: float | None = None,
        ipv6: bool = False,
    ) -> bytes:
        calls.append((host, ipv6))
        response = request.reply()
        response.add_answer(RR(request.q.qname, QTYPE.A, ttl=30, rdata=A("203.0.113.15")))
        return response.pack()

    monkeypatch.setattr(DNSRecord, "send", fake_send)
    proxy = DNSProxy(upstream_host="2001:4860:4860::8888")

    response = DNSRecord.parse(
        proxy.handle_wire(DNSRecord.question("ipv6.example.test", "A").pack(), "udp")
    )

    assert response.header.rcode == RCODE.NOERROR
    assert calls == [("2001:4860:4860::8888", True)]


def test_malformed_dns_packet_returns_formerr() -> None:
    proxy = DNSProxy(upstream_host="1.1.1.1", upstream_resolver=make_upstream([]))
    response = DNSRecord.parse(proxy.handle_wire(b"\x12\x34" + b"\x00" * 10, "udp"))

    assert response.header.id == 0x1234
    assert response.header.rcode == RCODE.FORMERR


@pytest.mark.skipif(not hasattr(socket,'SO_EXCLUSIVEADDRUSE'),reason='Windows socket ownership check')
@pytest.mark.parametrize('kind',[socket.SOCK_DGRAM,socket.SOCK_STREAM])
def test_another_reuse_socket_cannot_hijack_the_dns_listener(kind):
    proxy=DNSProxy(upstream_host='1.1.1.1',upstream_resolver=make_upstream([]))
    with DNSProxyServer(proxy,port=0) as server:
        with socket.socket(socket.AF_INET,kind) as other:
            other.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            with pytest.raises(OSError):
                other.bind(server.address)


def test_only_denied_domains_are_sent_to_the_local_notification_sink():
    notices=[]
    policy=DomainPolicy('blocklist',hard_block=('blocked.example.test',))
    proxy=DNSProxy(upstream_host='1.1.1.1',policy=policy,upstream_resolver=make_upstream([]),on_block=notices.append)
    denied=DNSRecord.parse(proxy.handle_wire(DNSRecord.question('CHILD.blocked.example.test.').pack(),'udp'))
    assert denied.header.rcode==RCODE.NXDOMAIN
    proxy.handle_wire(DNSRecord.question('allowed.example.test').pack(),'udp')
    assert notices==['child.blocked.example.test']


def test_notification_failure_preserves_block_and_does_not_log_domain(caplog):
    domain='private.blocked.example.test'
    def failed_notice(value):
        raise RuntimeError(value)
    proxy=DNSProxy(upstream_host='1.1.1.1',policy=DomainPolicy('blocklist',hard_block=('blocked.example.test',)),on_block=failed_notice)
    denied=DNSRecord.parse(proxy.handle_wire(DNSRecord.question(domain).pack(),'udp'))
    assert denied.header.rcode==RCODE.NXDOMAIN
    assert domain not in caplog.text


def test_unrelated_answer_with_same_transaction_id_is_rejected():
    def unrelated(wire, tcp, timeout):
        reply = DNSRecord.question("other.example.org").reply()
        reply.header.id = DNSRecord.parse(wire).header.id
        return reply.pack()

    proxy = DNSProxy(upstream_host="192.0.2.53", upstream_resolver=unrelated)
    result = proxy.handle_wire(DNSRecord.question("example.org").pack(), "udp")
    assert DNSRecord.parse(result).header.rcode == RCODE.SERVFAIL


def test_client_max_ttl_caps_forwarded_records_and_preserves_edns_opt() -> None:
    from dnslib import EDNS0

    def resolve(query_data: bytes, tcp: bool, timeout: float) -> bytes:
        query = DNSRecord.parse(query_data)
        response = query.reply(ra=1)
        response.add_answer(RR(query.q.qname, QTYPE.CNAME, ttl=3600, rdata=CNAME("star.c10r.example.test.")))
        response.add_answer(RR("star.c10r.example.test.", QTYPE.A, ttl=120, rdata=A("203.0.113.35")))
        response.add_ar(EDNS0(flags="do", udp_len=1232))
        return response.pack()

    proxy = DNSProxy(
        upstream_host="1.1.1.1",
        policy=DomainPolicy("blocklist"),
        client_max_ttl=5,
        upstream_resolver=resolve,
    )
    first = DNSRecord.parse(proxy.handle_wire(DNSRecord.question("web.example.test", "A").pack(), "udp"))
    assert [rr.ttl for rr in first.rr] == [5, 5]
    assert first.ar[0].rtype == QTYPE.OPT
    assert first.ar[0].ttl == 32768  # DO bit untouched

    # Cache hit also respects client_max_ttl and clears cleanly.
    second = DNSRecord.parse(proxy.handle_wire(DNSRecord.question("web.example.test", "A").pack(), "udp"))
    assert [rr.ttl for rr in second.rr] == [5, 5]
    proxy.clear_cache()
    assert proxy.cache.get(DNSRecord.question("web.example.test", "A").pack(), "udp") is None


def test_cname_target_blocked_unless_explicitly_allowed() -> None:
    notices: list[str] = []

    def resolve(query_data: bytes, tcp: bool, timeout: float) -> bytes:
        query = DNSRecord.parse(query_data)
        response = query.reply(ra=1)
        response.add_answer(RR(query.q.qname, QTYPE.CNAME, ttl=300, rdata=CNAME("star.facebook.com.")))
        response.add_answer(RR("star.facebook.com.", QTYPE.A, ttl=60, rdata=A("203.0.113.35")))
        return response.pack()

    # facebook.com blocked, messenger.com allowed only by mode default -> CNAME star.facebook.com blocks it.
    policy = DomainPolicy("blocklist", hard_block=("facebook.com",))
    proxy = DNSProxy(
        upstream_host="1.1.1.1",
        policy=policy,
        upstream_resolver=resolve,
        on_block=notices.append,
    )
    blocked = DNSRecord.parse(proxy.handle_wire(DNSRecord.question("www.messenger.com", "A").pack(), "udp"))
    assert blocked.header.rcode == RCODE.NXDOMAIN
    assert notices == ["www.messenger.com"]

    # Explicit allow on messenger.com overrides CNAME block.
    proxy.policy = DomainPolicy("blocklist", hard_block=("facebook.com",), explicit_allow=("messenger.com",))
    allowed = DNSRecord.parse(proxy.handle_wire(DNSRecord.question("www.messenger.com", "A").pack(), "udp"))
    assert allowed.header.rcode == RCODE.NOERROR


def test_blocked_ip_targets_respects_shared_cdn_and_private_exclusions() -> None:
    records = {
        "web.facebook.com": [("star.c10r.facebook.com.", "203.0.113.35")],
        "www.messenger.com": [("star.facebook.com.", "203.0.113.35")],
        "youtube.com": [(None, "203.0.113.50")],
        "google.com": [(None, "203.0.113.50")],
        "lan.example.test": [(None, "192.168.1.50")],
        "server.example.test": [(None, "198.51.100.7")],
    }

    def resolve(query_data: bytes, tcp: bool, timeout: float) -> bytes:
        query = DNSRecord.parse(query_data)
        name = str(query.q.qname).rstrip(".").lower()
        response = query.reply(ra=1)
        for cname, ip in records[name]:
            if cname:
                response.add_answer(RR(query.q.qname, QTYPE.CNAME, ttl=300, rdata=CNAME(cname)))
                response.add_answer(RR(cname, QTYPE.A, ttl=60, rdata=A(ip)))
            else:
                response.add_answer(RR(query.q.qname, QTYPE.A, ttl=60, rdata=A(ip)))
        return response.pack()

    # Initially unmanaged / allowed so all domains are resolved and observed.
    proxy = DNSProxy(upstream_host="1.1.1.1", policy=None, upstream_resolver=resolve)
    for host in records:
        res = DNSRecord.parse(proxy.handle_wire(DNSRecord.question(host, "A").pack(), "udp"))
        assert res.header.rcode == RCODE.NOERROR

    # Now block facebook.com, youtube.com, lan.example.test, server.example.test (google.com stays allowed).
    policy = DomainPolicy(
        "blocklist",
        hard_block=("facebook.com", "youtube.com", "lan.example.test", "server.example.test"),
        explicit_allow=("google.com",),
    )
    fw_ips, reset_ips = proxy.blocked_ip_targets(policy, excluded_ips=("198.51.100.7",))
    # 203.0.113.35 is blocked in firewall (messenger CNAME -> star.facebook.com is also blocked).
    # 203.0.113.50 is shared with allowed google.com -> NOT in firewall, YES in one-shot TCP reset.
    # 192.168.1.50 (LAN) and 198.51.100.7 (excluded server IP) are never blocked or reset.
    assert fw_ips == frozenset({"203.0.113.35"})
    assert reset_ips == frozenset({"203.0.113.35", "203.0.113.50"})

    # Parent session (policy=None) clears all targets.
    assert proxy.blocked_ip_targets(None) == (frozenset(), frozenset())


def test_https_svcb_hints_are_tracked_for_blocked_ip_targets() -> None:
    import ipaddress
    import struct
    from dnslib import RD

    # Build RFC 9460 HTTPS RDATA: priority=1, target=".", ipv4hint(key=4)=203.0.113.44, ipv6hint(key=6)=2001:db8::44
    v4_bytes = ipaddress.IPv4Address("203.0.113.44").packed
    v6_bytes = ipaddress.IPv6Address("2001:db8::44").packed
    svcb_wire = (
        struct.pack("!H", 1)
        + b"\x00"
        + struct.pack("!HH", 4, len(v4_bytes)) + v4_bytes
        + struct.pack("!HH", 6, len(v6_bytes)) + v6_bytes
    )

    def resolve(query_data: bytes, tcp: bool, timeout: float) -> bytes:
        query = DNSRecord.parse(query_data)
        response = query.reply(ra=1)
        response.add_answer(RR(query.q.qname, 65, ttl=300, rdata=RD(svcb_wire)))
        return response.pack()

    proxy = DNSProxy(upstream_host="1.1.1.1", policy=None, upstream_resolver=resolve)
    query = DNSRecord.question("web.facebook.com", "HTTPS")
    res = DNSRecord.parse(proxy.handle_wire(query.pack(), "udp"))
    assert res.header.rcode == RCODE.NOERROR

    fw_ips, reset_ips = proxy.blocked_ip_targets(DomainPolicy("blocklist", hard_block=("facebook.com",)))
    assert fw_ips == frozenset({"203.0.113.44", "2001:db8::44"})
    assert reset_ips == frozenset({"203.0.113.44", "2001:db8::44"})


def test_doh_canary_returns_nxdomain_and_on_allow_excludes_blocked_and_cname_blocks() -> None:
    allowed_notices: list[str] = []
    blocked_notices: list[str] = []

    def resolve(query_data: bytes, tcp: bool, timeout: float) -> bytes:
        query = DNSRecord.parse(query_data)
        name = str(query.q.qname).rstrip(".").lower()
        response = query.reply(ra=1)
        if name == "alias.example.test":
            response.add_answer(RR(query.q.qname, QTYPE.CNAME, ttl=60, rdata=CNAME("star.facebook.com.")))
            response.add_answer(RR("star.facebook.com.", QTYPE.A, ttl=60, rdata=A("203.0.113.35")))
        else:
            response.add_answer(RR(query.q.qname, QTYPE.A, ttl=60, rdata=A("203.0.113.8")))
        return response.pack()

    policy = DomainPolicy("blocklist", hard_block=("facebook.com",))
    proxy = DNSProxy(
        upstream_host="1.1.1.1",
        policy=policy,
        upstream_resolver=resolve,
        on_block=blocked_notices.append,
        on_allow=allowed_notices.append,
    )

    canary = DNSRecord.parse(proxy.handle_wire(DNSRecord.question("use-application-dns.net", "A").pack(), "udp"))
    assert canary.header.rcode == RCODE.NXDOMAIN

    ok = DNSRecord.parse(proxy.handle_wire(DNSRecord.question("portal.hcm.edu.vn", "A").pack(), "udp"))
    assert ok.header.rcode == RCODE.NOERROR

    cname_blocked = DNSRecord.parse(proxy.handle_wire(DNSRecord.question("alias.example.test", "A").pack(), "udp"))
    assert cname_blocked.header.rcode == RCODE.NXDOMAIN

    assert allowed_notices == ["portal.hcm.edu.vn"]
    assert blocked_notices == ["use-application-dns.net", "alias.example.test"]
