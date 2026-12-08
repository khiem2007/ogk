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
