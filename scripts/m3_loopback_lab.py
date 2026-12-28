"""Run from repository root with python -m scripts.m3_loopback_lab."""
from contextlib import contextmanager
from datetime import datetime, timezone
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import platform
import socket
from threading import Thread

from dnslib import A, DNSRecord, QTYPE, RCODE, RR
from agent.dns.proxy import DNSProxy, DNSProxyServer
from agent.dns.rules import DomainPolicy

LOCAL = "127.0.0.1"
BLOCKED = "blocked.example.test"
CONTROL = "allowed.example.test"
HOSTS = {BLOCKED: LOCAL, CONTROL: LOCAL}


class Origin(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        host = self.headers.get("Host")
        if host not in HOSTS or self.path != "/":
            return self.send_error(404)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(host.encode())


def fetch(address, host, path):
    client = HTTPConnection(*address, timeout=3)
    try:
        client.request("GET", path, headers={"Host": host})
        response = client.getresponse()
        return response.status, response.read()
    finally:
        client.close()


@contextmanager
def serve(handler):
    with HTTPServer((LOCAL, 0), handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server.server_address
        finally:
            server.shutdown()
            thread.join()


def main():
    upstream_calls = []

    def upstream(data, tcp, timeout):
        query = DNSRecord.parse(data)
        host = str(query.q.qname).rstrip(".")
        upstream_calls.append(host)
        reply = query.reply()
        reply.add_answer(RR(query.q.qname, QTYPE.A, ttl=0, rdata=A(HOSTS[host])))
        return reply.pack()

    class LabProxy(Origin):
        # Only two fixture URLs, always forwarded to the in-process origin.
        def do_GET(self):
            host = self.headers.get("Host")
            if host not in HOSTS or self.path != f"http://{host}/":
                return self.send_error(403)
            status, body = fetch((HOSTS[host], origin[1]), host, "/")
            self.send_response(status)
            self.end_headers()
            self.wfile.write(body)

    dns = DNSProxy(upstream_host="192.0.2.1", upstream_resolver=upstream,
                   policy=DomainPolicy("blocklist", hard_block=(BLOCKED,)))
    rows = []
    with serve(Origin) as origin, serve(LabProxy) as proxy, DNSProxyServer(dns, port=0) as server:
        for phase in ("before", "proxy", "after"):
            for host in HOSTS:
                row = {"phase": phase, "host": host, "ogk_dns": None, "http": None}
                rows.append(row)
                if phase == "proxy":
                    status, body = fetch(proxy, host, f"http://{host}/")
                else:
                    query = DNSRecord.question(host, "A")
                    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                        sock.settimeout(3)
                        sock.connect(server.address)
                        sock.send(query.pack())
                        reply = DNSRecord.parse(sock.recv(4096))
                    if reply.header.id != query.header.id or reply.q != query.q:
                        raise ValueError("DNS transaction mismatch")
                    row["ogk_dns"] = RCODE[reply.header.rcode]
                    if reply.header.rcode == RCODE.NXDOMAIN:
                        continue
                    if reply.header.rcode or str(reply.rr[0].rdata) != LOCAL:
                        raise ValueError("Unexpected DNS response")
                    status, body = fetch(origin, host, "/")
                if body != host.encode():
                    raise ValueError("Unexpected origin response")
                row["http"] = status
    print(json.dumps(dict(utc=datetime.now(timezone.utc).isoformat(),
                          os=platform.platform(), python=platform.python_version(),
                          scope="loopback only, static proxy mapping, no Windows Agent or VPN",
                          results=rows, upstream_calls=upstream_calls), indent=2))


if __name__ == "__main__":
    main()
