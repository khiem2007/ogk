from dataclasses import asdict
from datetime import datetime,timedelta,timezone
import json
from uuid import uuid4
import pytest

from agent.sync.credentials import Credentials,CredentialVault,DeviceIdentity,ReenrollmentRequired

NOW=datetime(2026,12,6,tzinfo=timezone.utc)


class Protector:
    def protect(self,value): return b'protected:'+bytes(item^0xa5 for item in value)
    def unprotect(self,value): return bytes(item^0xa5 for item in value[len(b'protected:'):])


def credentials(expired=False):
    return Credentials(str(uuid4()),'a'*32,(NOW+timedelta(seconds=0 if expired else 900)).isoformat(),
        'b'*32,(NOW+timedelta(days=30)).isoformat())


def test_vault_stores_ciphertext_and_does_not_repr_secrets(tmp_path):
    vault=CredentialVault(tmp_path/'tokens',Protector())
    item=credentials()
    vault.save(item)
    assert vault.load()==item
    assert item.access_token.encode() not in vault.path.read_bytes()
    assert item.access_token not in repr(item)


def test_refresh_is_rotated_once_and_never_replayed_after_lost_reply(tmp_path):
    vault=CredentialVault(tmp_path/'tokens',Protector())
    old=credentials(True)
    vault.save(old)
    class Offline:
        calls=0
        def request(self,*args,**kwargs):
            self.calls+=1
            raise ConnectionError('reply lost')
    transport=Offline()
    identity=DeviceIdentity(transport,vault)
    with pytest.raises(ConnectionError): identity.token(NOW)
    with pytest.raises(ReenrollmentRequired,match='Ambiguous'): identity.token(NOW)
    assert transport.calls==1
    assert vault.load()==old


def test_enroll_and_refresh_validate_identity_and_persist_new_token(tmp_path):
    vault=CredentialVault(tmp_path/'tokens',Protector())
    first=credentials(True)
    second=Credentials(first.device_id,'c'*32,(NOW+timedelta(minutes=15)).isoformat(),'d'*32,first.refresh_expires_at)
    class Transport:
        def request(self,method,path,**kwargs):
            return (201 if path.endswith('enroll') else 200),{},json.dumps(asdict(first if path.endswith('enroll') else second)).encode()
    identity=DeviceIdentity(Transport(),vault)
    assert identity.enroll('ABCDEFGH','Lab','S-1-5-21-1')==first.device_id
    assert identity.token(NOW)==second.access_token
    assert vault.load()==second
    assert not vault.pending.exists()


def test_connection_failure_before_sending_does_not_poison_refresh(tmp_path,monkeypatch):
    import base64
    from agent.net.https import PinnedHTTPSClient
    vault=CredentialVault(tmp_path/'tokens',Protector())
    vault.save(credentials(True))
    transport=PinnedHTTPSClient('https://localhost',['sha256/'+base64.b64encode(b'a'*32).decode()])
    attempts=[]
    def offline():
        attempts.append(1)
        raise ConnectionRefusedError('Offline before TLS/HTTP')
    monkeypatch.setattr(transport,'verified_connection',offline)
    identity=DeviceIdentity(transport,vault)
    for _ in range(2):
        with pytest.raises(ConnectionRefusedError):
            identity.token(NOW)
        assert not vault.pending.exists()
    assert len(attempts)==2
