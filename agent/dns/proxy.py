from __future__ import annotations

import ipaddress
import logging
import socket
import socketserver
import struct
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Callable, Iterable

from dnslib import CNAME, DNSHeader, DNSQuestion, DNSRecord, DNSError, QTYPE, RCODE, RR

from agent.dns.domain import normalize_domain
from agent.dns.rules import DomainPolicy, DomainRuleEvaluator

LOGGER = logging.getLogger(__name__)
GOOGLE_SEARCH_DOMAIN = "www.google.com"
GOOGLE_SAFESEARCH_TARGET = "forcesafesearch.google.com."
_SVCB_QTYPES = frozenset({64, 65})
_LOCAL_ONLY_NETWORKS = (
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("100.64.0.0/10"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("fc00::/7"),
)

UpstreamResolver = Callable[[bytes, bool, float], bytes]
PolicySource = DomainPolicy | Callable[[], DomainPolicy | None] | None


def _canonical_ip(raw_ip: str) -> str | None:
    """Chuẩn hóa địa chỉ IP số (ánh xạ IPv4-mapped IPv6 về IPv4) hoặc trả None nếu không hợp lệ."""
    try:
        address = ipaddress.ip_address(raw_ip.strip())
    except ValueError:
        return None
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
        address = address.ipv4_mapped
    return str(address)


def _is_blockable_remote_ip(raw_ip: str) -> str | None:
    """Chỉ cho phép chặn IP đích ngoài mạng cục bộ để không bao giờ chặn loopback hay LAN."""
    canonical = _canonical_ip(raw_ip)
    if canonical is None:
        return None
    address = ipaddress.ip_address(canonical)
    if (
        address.is_loopback
        or address.is_link_local
        or address.is_multicast
        or address.is_unspecified
    ):
        return None
    if any(address in network for network in _LOCAL_ONLY_NETWORKS):
        return None
    return canonical


def _extract_svcb_param_ips(key: int, value: bytes) -> set[str]:
    ips: set[str] = set()
    if key == 4 and len(value) >= 4 and len(value) % 4 == 0:
        for idx in range(0, len(value), 4):
            canonical = _canonical_ip(str(ipaddress.IPv4Address(value[idx : idx + 4])))
            if canonical:
                ips.add(canonical)
    elif key == 6 and len(value) >= 16 and len(value) % 16 == 0:
        for idx in range(0, len(value), 16):
            canonical = _canonical_ip(str(ipaddress.IPv6Address(value[idx : idx + 16])))
            if canonical:
                ips.add(canonical)
    return ips


def _extract_svcb_hints(raw: bytes) -> tuple[set[str], set[str]]:
    """Đọc ipv4hint/ipv6hint và alias target từ RDATA SVCB/HTTPS (RFC 9460) một cách an toàn."""
    ips: set[str] = set()
    cnames: set[str] = set()
    if len(raw) < 3:
        return ips, cnames
    priority = struct.unpack("!H", raw[:2])[0]
    offset = 2
    labels: list[str] = []
    while offset < len(raw):
        length = raw[offset]
        offset += 1
        if length == 0:
            break
        if length & 0xC0 or offset + length > len(raw):
            return ips, cnames
        try:
            labels.append(raw[offset : offset + length].decode("ascii"))
        except UnicodeDecodeError:
            return ips, cnames
        offset += length
    else:
        return ips, cnames

    if priority == 0 and labels:
        try:
            cnames.add(normalize_domain(".".join(labels)))
        except ValueError:
            pass
        return ips, cnames

    while offset + 4 <= len(raw):
        key, value_len = struct.unpack("!HH", raw[offset : offset + 4])
        offset += 4
        if offset + value_len > len(raw):
            break
        value = raw[offset : offset + value_len]
        offset += value_len
        ips.update(_extract_svcb_param_ips(key, value))
    return ips, cnames


def _extract_response_targets(response: DNSRecord) -> tuple[frozenset[str], frozenset[str]]:
    """Trích xuất tập IP đích (A/AAAA/HTTPS hints) và tên miền CNAME từ câu trả lời DNS."""
    ips: set[str] = set()
    cnames: set[str] = set()
    for record in response.rr:
        if record.rtype in (QTYPE.A, QTYPE.AAAA):
            canonical = _canonical_ip(str(record.rdata))
            if canonical:
                ips.add(canonical)
        elif record.rtype == QTYPE.CNAME:
            target = str(record.rdata).rstrip(".")
            if target:
                try:
                    cnames.add(normalize_domain(target))
                except ValueError:
                    pass
        elif record.rtype in _SVCB_QTYPES:
            params = getattr(record.rdata, "params", None)
            if isinstance(params, (list, tuple)):
                priority = getattr(record.rdata, "priority", None)
                target_label = getattr(record.rdata, "target", None)
                if priority == 0 and target_label is not None:
                    target = str(target_label).rstrip(".")
                    if target:
                        try:
                            cnames.add(normalize_domain(target))
                        except ValueError:
                            pass
                for item in params:
                    if isinstance(item, tuple) and len(item) == 2:
                        key, raw_val = item
                        if isinstance(key, int) and isinstance(raw_val, (bytes, bytearray)):
                            ips.update(_extract_svcb_param_ips(key, bytes(raw_val)))
                continue
            raw = getattr(record.rdata, "data", None)
            if isinstance(raw, (bytes, bytearray)):
                hint_ips, hint_cnames = _extract_svcb_hints(bytes(raw))
                ips.update(hint_ips)
                cnames.update(hint_cnames)
    return frozenset(ips), frozenset(cnames)


class _ResolvedDomainTracker:
    """Theo dõi ánh xạ domain -> IP/CNAME trong RAM có giới hạn để cắt kết nối cũ khi đổi luật."""

    def __init__(
        self,
        *,
        max_domains: int = 512,
        retention_seconds: float = 1800.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._max_domains = max_domains
        self._retention_seconds = retention_seconds
        self._clock = clock
        self._entries: OrderedDict[str, tuple[dict[str, float], dict[str, float]]] = OrderedDict()
        self._lock = threading.Lock()

    def record(self, domain: str, ips: Iterable[str], cnames: Iterable[str]) -> None:
        ip_list = [ip for ip in ips if ip]
        cname_list = [cname for cname in cnames if cname]
        if not ip_list and not cname_list:
            return
        now = self._clock()
        cutoff = now - self._retention_seconds
        with self._lock:
            existing = self._entries.get(domain)
            if existing is None:
                ip_map: dict[str, float] = {}
                cname_map: dict[str, float] = {}
            else:
                ip_map, cname_map = existing
                ip_map = {key: ts for key, ts in ip_map.items() if ts > cutoff}
                cname_map = {key: ts for key, ts in cname_map.items() if ts > cutoff}
            for ip in ip_list:
                ip_map[ip] = now
            for cname in cname_list:
                cname_map[cname] = now
            if len(ip_map) > 64:
                ip_map = dict(sorted(ip_map.items(), key=lambda item: item[1])[-64:])
            if len(cname_map) > 32:
                cname_map = dict(sorted(cname_map.items(), key=lambda item: item[1])[-32:])
            self._entries[domain] = (ip_map, cname_map)
            self._entries.move_to_end(domain)
            while len(self._entries) > self._max_domains:
                self._entries.popitem(last=False)

    def snapshot(self) -> list[tuple[str, frozenset[str], frozenset[str]]]:
        now = self._clock()
        cutoff = now - self._retention_seconds
        result: list[tuple[str, frozenset[str], frozenset[str]]] = []
        with self._lock:
            expired_domains: list[str] = []
            for domain, (ip_map, cname_map) in self._entries.items():
                live_ips = {key: ts for key, ts in ip_map.items() if ts > cutoff}
                live_cnames = {key: ts for key, ts in cname_map.items() if ts > cutoff}
                if not live_ips and not live_cnames:
                    expired_domains.append(domain)
                    continue
                self._entries[domain] = (live_ips, live_cnames)
                result.append((domain, frozenset(live_ips), frozenset(live_cnames)))
            for domain in expired_domains:
                del self._entries[domain]
        return result

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()


@dataclass(frozen=True)
class _CacheEntry:
    response: bytes
    expires_at: float
    stored_at: float


class DNSResponseCache:
    def __init__(
        self,
        max_entries: int = 512,
        max_ttl: int = 300,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """Tạo cache giới hạn số mục và TTL, đồng thời tách riêng truy vấn UDP với TCP."""
        if max_entries < 1:
            raise ValueError("max_entries must be positive")
        if max_ttl < 1:
            raise ValueError("max_ttl must be positive")
        self._max_entries = max_entries
        self._max_ttl = max_ttl
        self._clock = clock
        self._entries: OrderedDict[tuple[str, bytes], _CacheEntry] = OrderedDict()
        self._lock = threading.Lock()

    @staticmethod
    def _key(query: bytes, protocol: str) -> tuple[str, bytes]:
        """Tạo khóa cache bỏ qua mã truy vấn DNS nhưng vẫn phân biệt giao thức truyền."""
        if len(query) < 2:
            raise ValueError("DNS query is too short to contain an ID")
        return protocol, b"\x00\x00" + query[2:]

    def get(self, query: bytes, protocol: str) -> bytes | None:
        """Lấy câu trả lời còn hạn, thay lại mã truy vấn và giảm TTL theo thời gian đã trôi qua."""
        key = self._key(query, protocol)
        now = self._clock()
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return None
            if entry.expires_at <= now:
                del self._entries[key]
                return None
            self._entries.move_to_end(key)
            response = DNSRecord.parse(entry.response)
            response.header.id = int.from_bytes(query[:2], "big")
            elapsed = int(now - entry.stored_at)
            for record in (*response.rr, *response.auth, *response.ar):
                if record.rtype != QTYPE.OPT:
                    record.ttl = max(0, record.ttl - elapsed)
            return response.pack()

    def put(self, query: bytes, protocol: str, response_data: bytes) -> None:
        """Chỉ lưu câu trả lời thành công và giới hạn thời gian lưu theo TTL của bản ghi."""
        response = DNSRecord.parse(response_data)
        if response.header.tc or response.header.rcode != RCODE.NOERROR or not response.rr:
            return
        record_ttls = [
            record.ttl
            for record in (*response.rr, *response.auth, *response.ar)
            if record.rtype != QTYPE.OPT
        ]
        if not record_ttls:
            return
        ttl = min(self._max_ttl, min(record_ttls))
        if ttl <= 0:
            return

        response.header.id = 0
        now = self._clock()
        key = self._key(query, protocol)
        with self._lock:
            self._entries[key] = _CacheEntry(response.pack(), now + ttl, now)
            self._entries.move_to_end(key)
            while len(self._entries) > self._max_entries:
                self._entries.popitem(last=False)

    def clear(self) -> None:
        """Xóa toàn bộ bộ nhớ đệm phản hồi DNS khi chính sách hoặc trạng thái lọc thay đổi."""
        with self._lock:
            self._entries.clear()


def _send_upstream(
    upstream_host: str, upstream_port: int, query: bytes, tcp: bool, timeout: float
) -> bytes:
    """Gửi gói DNS đến upstream có địa chỉ IP dạng số đã được kiểm tra."""
    request = DNSRecord.parse(query)
    upstream_ip = ipaddress.ip_address(upstream_host)
    return request.send(
        upstream_host,
        upstream_port,
        tcp=tcp,
        timeout=timeout,
        ipv6=upstream_ip.version == 6,
    )


class DNSProxy:
    def __init__(
        self,
        *,
        upstream_host: str,
        upstream_port: int = 53,
        policy: PolicySource = None,
        timeout: float = 2.0,
        max_cache_entries: int = 512,
        max_cache_ttl: int = 300,
        client_max_ttl: int | None = None,
        upstream_resolver: UpstreamResolver | None = None,
        on_block: Callable[[str], None] | None = None,
        on_allow: Callable[[str], None] | None = None,
    ) -> None:
        """Khởi tạo resolver với policy, cache và upstream; từ chối upstream không an toàn."""
        try:
            upstream_ip = ipaddress.ip_address(upstream_host)
        except ValueError as error:
            raise ValueError("upstream_host must be a numeric IP address") from error
        if isinstance(upstream_ip, ipaddress.IPv6Address) and upstream_ip.ipv4_mapped:
            upstream_ip = upstream_ip.ipv4_mapped
        if (
            upstream_ip.is_loopback
            or upstream_ip.is_unspecified
            or upstream_ip.is_multicast
            or upstream_ip.is_reserved
        ):
            raise ValueError("upstream must be a non-loopback unicast IP address")
        if not 1 <= upstream_port <= 65535:
            raise ValueError("upstream_port must be between 1 and 65535")
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        if client_max_ttl is not None and client_max_ttl < 1:
            raise ValueError("client_max_ttl must be positive")

        self.upstream_host = str(upstream_ip)
        self.upstream_port = upstream_port
        self.policy = policy
        self.on_block = on_block
        self.on_allow = on_allow
        self.timeout = timeout
        self.client_max_ttl = client_max_ttl
        self.evaluator = DomainRuleEvaluator()
        self.cache = DNSResponseCache(max_cache_entries, max_cache_ttl)
        self.resolved_tracker = _ResolvedDomainTracker()
        self._upstream_resolver = upstream_resolver or (
            lambda query, tcp, request_timeout: _send_upstream(
                self.upstream_host, self.upstream_port, query, tcp, request_timeout
            )
        )

    def clear_cache(self) -> None:
        """Xóa cache phản hồi DNS nội bộ sau khi chính sách thay đổi."""
        self.cache.clear()

    def clear_resolved_ips(self) -> None:
        """Xóa ánh xạ domain -> IP trong RAM (ví dụ khi dừng dịch vụ hoặc xóa dữ liệu trẻ)."""
        self.resolved_tracker.clear()

    def _is_domain_blocked(
        self,
        domain: str,
        policy: DomainPolicy,
        cnames: Iterable[str] = (),
    ) -> bool:
        decision = self.evaluator.evaluate(domain, policy)
        if not decision.allowed:
            return True
        if decision.reason in {"UNMANAGED", "PROTECTED_ALLOWLIST", "EXPLICIT_ALLOW"}:
            return False
        return any(not self.evaluator.evaluate(cname, policy).allowed for cname in cnames)

    def blocked_ip_targets(
        self,
        policy: DomainPolicy | None,
        *,
        excluded_ips: Iterable[str] = (),
    ) -> tuple[frozenset[str], frozenset[str]]:
        """Trả (firewall_block_ips, reset_connection_ips) cho các domain hiện đang bị chặn."""
        if policy is None:
            return frozenset(), frozenset()
        excluded = {self.upstream_host}
        for raw in excluded_ips:
            canonical = _canonical_ip(raw)
            if canonical is not None:
                excluded.add(canonical)

        blocked_ips: set[str] = set()
        allowed_ips: set[str] = set()
        for domain, ips, cnames in self.resolved_tracker.snapshot():
            if self._is_domain_blocked(domain, policy, cnames):
                for ip in ips:
                    blockable = _is_blockable_remote_ip(ip)
                    if blockable is not None and blockable not in excluded:
                        blocked_ips.add(blockable)
            else:
                allowed_ips.update(ips)
        return frozenset(blocked_ips - allowed_ips), frozenset(blocked_ips)

    def _cap_response_ttl(self, response_data: bytes) -> bytes:
        """Giới hạn TTL trả về cho client/trình duyệt để rút ngắn thời gian giữ bản ghi cũ."""
        if self.client_max_ttl is None:
            return response_data
        try:
            response = DNSRecord.parse(response_data)
        except DNSError:
            return response_data
        changed = False
        for record in (*response.rr, *response.auth, *response.ar):
            if record.rtype != QTYPE.OPT and record.ttl > self.client_max_ttl:
                record.ttl = self.client_max_ttl
                changed = True
        return response.pack() if changed else response_data

    def _current_policy(self) -> DomainPolicy | None:
        """Lấy policy cố định hoặc đọc policy mới nhất từ hàm cung cấp policy."""
        if isinstance(self.policy, DomainPolicy) or self.policy is None:
            return self.policy
        return self.policy()

    @staticmethod
    def _error_reply(request: DNSRecord, rcode: int) -> bytes:
        """Tạo phản hồi lỗi DNS và giữ lại câu hỏi ban đầu trong gói tin."""
        response = request.reply(ra=1)
        response.header.rcode = rcode
        return response.pack()

    @staticmethod
    def _malformed_reply(query: bytes) -> bytes:
        """Trả mã FORMERR cho gói lỗi định dạng nếu gói còn đủ dữ liệu để đọc request ID."""
        if len(query) < 2:
            return b""
        request_id = int.from_bytes(query[:2], "big")
        rd = bool(len(query) >= 4 and query[2] & 0x01)
        response = DNSRecord(
            DNSHeader(id=request_id, qr=1, rd=rd, ra=1, rcode=RCODE.FORMERR)
        )
        return response.pack()

    @staticmethod
    def _blocked_reply(request: DNSRecord) -> bytes:
        """Tạo phản hồi NXDOMAIN để báo rằng tên miền bị chặn không tồn tại."""
        response = request.reply(ra=1)
        response.header.rcode = RCODE.NXDOMAIN
        return response.pack()

    def _safesearch_reply(self, request: DNSRecord, protocol: str) -> bytes:
        """Đổi Google Search sang đích SafeSearch và bổ sung địa chỉ cuối để stub resolver phân giải được."""
        response = request.reply(ra=1)
        response.add_answer(
            RR(
                rname=request.q.qname,
                rtype=QTYPE.CNAME,
                rclass=request.q.qclass,
                ttl=300,
                rdata=CNAME(GOOGLE_SAFESEARCH_TARGET),
            )
        )
        if request.q.qtype != QTYPE.CNAME:
            # Windows' stub resolver needs the terminal address in the same
            # recursive answer. A CNAME-only response can fail getaddrinfo even
            # though nslookup displays the expected alias.
            target=DNSRecord(q=DNSQuestion(GOOGLE_SAFESEARCH_TARGET,
                request.q.qtype,request.q.qclass))
            resolved=DNSRecord.parse(self._forward(target.pack(),protocol))
            if resolved.header.rcode != RCODE.NOERROR:
                return self._error_reply(request,RCODE.SERVFAIL)
            for record in resolved.rr:
                response.add_answer(record)
            for record in resolved.auth:
                response.add_auth(record)
            for record in resolved.ar:
                response.add_ar(record)
            if resolved.rr:
                response.rr[0].ttl=min(response.rr[0].ttl,min(record.ttl for record in resolved.rr))
        return self._cap_response_ttl(response.pack())

    def _notify_block(self, query_domain: str) -> None:
        if self.on_block is not None:
            try:
                self.on_block(query_domain)
            except Exception as error:
                LOGGER.warning('DNS block notification failed (%s)', type(error).__name__)

    def _notify_allow(self, query_domain: str) -> None:
        if self.on_allow is not None:
            try:
                self.on_allow(query_domain)
            except Exception as error:
                LOGGER.warning('DNS allow notification failed (%s)', type(error).__name__)

    def handle_wire(self, query_data: bytes, protocol: str) -> bytes:
        """Kiểm tra gói truy vấn, áp policy rồi chặn, viết lại SafeSearch hoặc chuyển tiếp lên upstream."""
        if protocol not in {"udp", "tcp"}:
            raise ValueError("protocol must be udp or tcp")
        try:
            request = DNSRecord.parse(query_data)
        except DNSError:
            return self._malformed_reply(query_data)
        if request.header.qr or len(request.questions) != 1:
            return self._error_reply(request, RCODE.FORMERR)

        policy = self._current_policy()
        raw_domain = str(request.q.qname).rstrip(".")
        query_domain: str | None
        decision = None
        if raw_domain:
            try:
                query_domain = normalize_domain(raw_domain)
            except ValueError:
                return self._error_reply(request, RCODE.REFUSED)
            decision = self.evaluator.evaluate(query_domain, policy)
            if not decision.allowed:
                self._notify_block(query_domain)
                return self._blocked_reply(request)
        else:
            query_domain = None
        if (
            policy is not None
            and policy.safesearch_enabled
            and query_domain == GOOGLE_SEARCH_DOMAIN
        ):
            self._notify_allow(query_domain)
            return self._safesearch_reply(request,protocol)
        response_data = self._forward(query_data, protocol)
        if query_domain is not None:
            try:
                response = DNSRecord.parse(response_data)
            except DNSError:
                response = None
            if response is not None and response.header.rcode == RCODE.NOERROR:
                ips, cnames = _extract_response_targets(response)
                if ips or cnames:
                    self.resolved_tracker.record(query_domain, ips, cnames)
                if (
                    policy is not None
                    and decision is not None
                    and decision.reason not in {"UNMANAGED", "PROTECTED_ALLOWLIST", "EXPLICIT_ALLOW"}
                    and any(not self.evaluator.evaluate(cname, policy).allowed for cname in cnames)
                ):
                    self._notify_block(query_domain)
                    return self._blocked_reply(request)
            if policy is not None:
                self._notify_allow(query_domain)
        return self._cap_response_ttl(response_data)

    def _forward(self,query_data: bytes,protocol: str) -> bytes:
        """Dùng cache hoặc gọi upstream; nếu phản hồi UDP bị cắt cụt thì thử lại bằng TCP."""
        request=DNSRecord.parse(query_data)
        cached = self.cache.get(query_data, protocol)
        if cached is not None:
            return cached

        try:
            response_data = self._upstream_resolver(
                query_data, protocol == "tcp", self.timeout
            )
            response = DNSRecord.parse(response_data)
            if response.header.id != request.header.id or not response.header.qr or response.questions != request.questions:
                raise DNSError("upstream returned a mismatched DNS response")
            if protocol == "udp" and response.header.tc:
                response_data = self._upstream_resolver(query_data, True, self.timeout)
                response = DNSRecord.parse(response_data)
                if response.header.id != request.header.id or not response.header.qr or response.questions != request.questions:
                    raise DNSError("TCP retry returned a mismatched DNS response")
        except (OSError, DNSError, ValueError) as error:
            LOGGER.warning("DNS upstream request failed (%s)", type(error).__name__)
            return self._error_reply(request, RCODE.SERVFAIL)

        self.cache.put(query_data, protocol, response_data)
        return response_data


class _ExclusiveWindowsBind:
    # On Windows SO_REUSEADDR permits another user to hijack an occupied port.
    allow_reuse_address = not hasattr(socket, 'SO_EXCLUSIVEADDRUSE')

    def server_bind(self):
        """Trên Windows, khóa độc quyền địa chỉ/cổng để tiến trình khác không chiếm socket DNS."""
        if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


class _UDPServer(_ExclusiveWindowsBind, socketserver.ThreadingUDPServer):
    daemon_threads = True


class _TCPServer(_ExclusiveWindowsBind, socketserver.ThreadingTCPServer):
    daemon_threads = True


class _UDPServer6(_UDPServer):
    address_family = socket.AF_INET6


class _TCPServer6(_TCPServer):
    address_family = socket.AF_INET6


class _UDPHandler(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        """Xử lý một truy vấn UDP và gửi phản hồi của proxy về đúng địa chỉ gửi."""
        query_data, client_socket = self.request
        response = self.server.proxy.handle_wire(query_data, "udp")
        if response:
            client_socket.sendto(response, self.client_address)


class _TCPHandler(socketserver.StreamRequestHandler):
    def _read_exact(self, size: int) -> bytes | None:
        """Đọc đủ số byte của một frame DNS có tiền tố độ dài, hoặc báo khi luồng đã đóng."""
        chunks = bytearray()
        while len(chunks) < size:
            part = self.rfile.read(size - len(chunks))
            if not part:
                return None
            chunks.extend(part)
        return bytes(chunks)

    def handle(self) -> None:
        """Phục vụ các frame DNS-over-TCP liên tiếp cho đến khi client đóng hoặc hết thời gian."""
        self.request.settimeout(5.0)
        while True:
            length_data = self._read_exact(2)
            if length_data is None:
                return
            query_length = struct.unpack("!H", length_data)[0]
            if query_length < 12:
                return
            query_data = self._read_exact(query_length)
            if query_data is None:
                return
            response = self.server.proxy.handle_wire(query_data, "tcp")
            if response:
                self.wfile.write(struct.pack("!H", len(response)) + response)
                self.wfile.flush()


class DNSProxyServer:
    def __init__(self, proxy: DNSProxy, host: str = "127.0.0.1", port: int = 53) -> None:
        """Chuẩn bị listener UDP/TCP và chỉ cho phép bind vào địa chỉ loopback."""
        try:
            address = ipaddress.ip_address(host)
        except ValueError as error:
            raise ValueError("listen host must be a loopback IP address") from error
        if not address.is_loopback:
            raise ValueError("DNS proxy may only bind to a loopback address")
        if not 0 <= port <= 65535:
            raise ValueError("listen port must be between 0 and 65535")
        self.proxy = proxy
        self.host = str(address)
        self.port = port
        self._udp_server: _UDPServer | None = None
        self._tcp_server: _TCPServer | None = None
        self._threads: list[threading.Thread] = []

    @property
    def address(self) -> tuple[str, int]:
        """Trả địa chỉ và cổng thực tế của listener sau khi server đã khởi động."""
        if self._udp_server is None:
            raise RuntimeError("DNS proxy server has not been started")
        return self.host, self._udp_server.server_address[1]

    def start(self) -> tuple[str, int]:
        """Khởi động listener UDP và TCP trên cùng cổng loopback, dừng UDP nếu TCP không bind được."""
        if self._udp_server is not None:
            raise RuntimeError("DNS proxy server is already running")
        ipv6 = ipaddress.ip_address(self.host).version == 6
        udp_server = (_UDPServer6 if ipv6 else _UDPServer)((self.host, self.port), _UDPHandler)
        actual_port = udp_server.server_address[1]
        try:
            tcp_server = (_TCPServer6 if ipv6 else _TCPServer)((self.host, actual_port), _TCPHandler)
        except OSError:
            udp_server.server_close()
            raise

        udp_server.proxy = self.proxy
        tcp_server.proxy = self.proxy
        self._udp_server = udp_server
        self._tcp_server = tcp_server
        self._threads = [
            threading.Thread(target=udp_server.serve_forever, daemon=True),
            threading.Thread(target=tcp_server.serve_forever, daemon=True),
        ]
        for thread in self._threads:
            thread.start()
        return self.address

    def close(self) -> None:
        """Dừng cả hai listener, đóng socket và chờ các luồng phục vụ kết thúc."""
        servers = [
            server for server in (self._udp_server, self._tcp_server) if server is not None
        ]
        for server in servers:
            server.shutdown()
        for server in servers:
            server.server_close()
        for thread in self._threads:
            thread.join(timeout=2.0)
        self._udp_server = None
        self._tcp_server = None
        self._threads = []

    def __enter__(self) -> DNSProxyServer:
        """Khởi động DNS proxy khi đối tượng được dùng trong khối with."""
        self.start()
        return self

    def __exit__(self, exception_type: object, exception: object, traceback: object) -> None:
        """Đóng DNS proxy khi thoát khỏi khối with."""
        self.close()
