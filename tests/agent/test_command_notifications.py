import io
import struct
import pytest

from agent.net.notify import CommandNotifications
from agent.net.https import CertificatePinError,PinnedHTTPSClient
from agent.tests.test_https_pinning import local_tls_server


@pytest.mark.parametrize('wire',[
    b'\x01\x00',  # Fragmented frames are unsupported; polling remains authoritative.
    b'\x81\x80',  # Servers must not mask frames.
    b'\x81\x7f'+struct.pack('!Q',4097),
    b'\x89\x7e'+struct.pack('!H',126),
])
def test_invalid_or_oversized_frames_are_rejected_before_payload_allocation(wire):
    client=CommandNotifications.__new__(CommandNotifications)
    client.stream=io.BytesIO(wire)
    with pytest.raises(ValueError): client.receive()


def test_notify_does_not_send_bearer_until_pin_is_verified(local_tls_server,monkeypatch):
    from agent.tests.test_https_pinning import _Handler
    base,ca,_=local_tls_server
    received=[]
    original=_Handler.do_GET
    def record(self):
        received.append(self.headers.get('Authorization'))
        original(self)
    monkeypatch.setattr(_Handler,'do_GET',record)
    import base64
    bad='sha256/'+base64.b64encode(b'x'*32).decode()
    transport=PinnedHTTPSClient(base,[bad],ca_bundle=ca)
    with pytest.raises(CertificatePinError): CommandNotifications(transport,'not-a-real-secret')
    assert received==[]


def test_idle_connection_survives_server_ping_interval_and_answers_pong(monkeypatch):
    import base64
    import hashlib
    from types import SimpleNamespace
    monkeypatch.setattr('agent.net.notify.os.urandom', lambda count: b'a' * count)
    key = base64.b64encode(b'a' * 16).decode()
    accept = base64.b64encode(hashlib.sha1((key + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').encode()).digest())
    headers = b'HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: ' + accept + b'\r\n\r\n'
    message = b'{"type":"command.created"}'
    class Stream(io.BytesIO):
        def read(self, count):
            # A server may send no bytes until its 20-second ping interval.
            if sock.timeout <= 20:
                raise TimeoutError('Connection was closed before the first ping')
            return super().read(count)
    class Socket:
        timeout = 0
        sent = []
        def settimeout(self, value): self.timeout = value
        def makefile(self, mode): return Stream(headers + b'\x89\x01p' + bytes((0x81, len(message))) + message)
        def sendall(self, data): self.sent.append(data)
        def shutdown(self, how): pass
    sock = Socket()
    connection = SimpleNamespace(sock=sock, close=lambda: None)
    transport = SimpleNamespace(verified_connection=lambda: connection, _host='localhost', _port=8443)
    client = CommandNotifications(transport, 'test-token')
    try:
        assert client.receive() == {'type': 'command.created'}
        assert sock.sent[-1][:2] == b'\x8a\x81'  # Masked pong, same payload.
        assert sock.sent[-1][-1] ^ sock.sent[-1][2] == ord('p')
    finally:
        client.close()
