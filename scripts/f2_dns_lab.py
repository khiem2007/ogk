"""Exercise the actual OGK listeners without changing Windows DNS or contacting sites."""
from contextlib import ExitStack
import json

from dnslib import A, DNSRecord, QTYPE, RCODE, RR

from agent.dns.catalog import load_catalog
from agent.dns.proxy import DNSProxy, DNSProxyServer
from agent.dns.rules import DomainPolicy
from agent.windows.dns_driver import WindowsDNSDriver


def main():
    catalog = load_catalog()

    def names(category, count):
        selected = [entry.domain for entry in catalog
                    if entry.category == category and not entry.domain.endswith(".test")][:count]
        if len(selected) != count:
            raise ValueError(f"Insufficient public names in {category}")
        return selected

    blocked = names("social", 20) + names("games", 20) + names("entertainment", 10)
    allowed = names("education", 20)
    if len(set(blocked + allowed)) != 70:
        raise ValueError("Duplicate test domains")

    def upstream(wire, tcp, timeout):
        request = DNSRecord.parse(wire)
        reply = request.reply()
        reply.add_answer(RR(request.q.qname, QTYPE.A, ttl=30, rdata=A("192.0.2.8")))
        return reply.pack()

    proxy = DNSProxy(upstream_host="192.0.2.53", upstream_resolver=upstream,
                     policy=DomainPolicy("blocklist", hard_block=tuple(blocked)))
    results = []
    with ExitStack() as stack:
        for host in ("127.0.0.1", "::1"):
            stack.enter_context(DNSProxyServer(proxy, host, 53))
        if not WindowsDNSDriver("192.0.2.53", lambda: True).proxy_port_53_ready():
            raise RuntimeError("Windows listener preflight failed")
        for host in ("127.0.0.1", "::1"):
            for tcp in (False, True):
                failures = []
                for name in blocked + allowed:
                    request = DNSRecord.question(name)
                    reply = DNSRecord.parse(request.send(host, 53, tcp=tcp, timeout=2, ipv6=host == "::1"))
                    valid = (reply.header.qr and reply.header.id == request.header.id
                             and reply.questions == request.questions)
                    if name in blocked:
                        valid = valid and reply.header.rcode == RCODE.NXDOMAIN and not reply.rr
                    else:
                        valid = valid and reply.header.rcode == RCODE.NOERROR and any(
                            str(rr.rdata) == "192.0.2.8" for rr in reply.rr)
                    if not valid:
                        failures.append(name)
                results.append(dict(host=host, tcp=tcp, failures=failures))
    print(json.dumps(dict(scope="loopback port 53, synthetic upstream, explicit hard block",
                          blocked=blocked, allowed=allowed, results=results), indent=2))
    if any(row["failures"] for row in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
