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
