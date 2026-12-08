"""Enrollment and rotating credentials; plaintext never reaches the Tray."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import tempfile
from uuid import UUID


class ReenrollmentRequired(RuntimeError):
    pass


def timestamp(value):
    result=datetime.fromisoformat(value.replace('Z','+00:00'))
    if result.utcoffset() is None:
        raise ValueError('Credential expiry must have a timezone')
    return result.astimezone(timezone.utc)


@dataclass(frozen=True,repr=False)
class Credentials:
    device_id: str
    access_token: str
    access_expires_at: str
    refresh_token: str
    refresh_expires_at: str

    @classmethod
    def parse(cls,value):
        if not isinstance(value,dict) or set(value)!=set(cls.__dataclass_fields__):
            raise ValueError('Invalid credentials response')
        UUID(value['device_id'])
        for field in ('access_token','refresh_token'):
            if not isinstance(value[field],str) or not 20<=len(value[field])<=128 or any(c.isspace() for c in value[field]):
                raise ValueError('Invalid device credential')
        for field in ('access_expires_at','refresh_expires_at'):
            timestamp(value[field])
        return cls(**value)


class DPAPI:
    def protect(self,data):
        import win32crypt
        # Machine scope permits the elevated enrollment CLI and LocalSystem
        # service to share this file; its directory must have SYSTEM/Admin ACLs.
        return win32crypt.CryptProtectData(data,None,None,None,None,5)

    def unprotect(self,data):
        import win32crypt
        return win32crypt.CryptUnprotectData(data,None,None,None,1)[1]


class CredentialVault:
    def __init__(self,path: Path,protector=None):
        self.path=Path(path)
        self.protector=protector or DPAPI()
        self.pending=self.path.with_suffix('.refresh-pending')

    def load(self):
        if not self.path.exists():
            raise ReenrollmentRequired('Device is not enrolled')
        raw=self.path.read_bytes()
        if len(raw)>65536:
            raise ValueError('Credential file too large')
        return Credentials.parse(json.loads(self.protector.unprotect(raw)))

    def save(self,credentials):
        from dataclasses import asdict
        encrypted=self.protector.protect(json.dumps(asdict(credentials)).encode())
        self.path.parent.mkdir(parents=True,exist_ok=True)
        descriptor,temporary=tempfile.mkstemp(dir=self.path.parent,prefix='.credentials-')
        try:
            with os.fdopen(descriptor,'wb') as stream:
                stream.write(encrypted)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary,self.path)
            self.pending.unlink(missing_ok=True)
        finally:
            Path(temporary).unlink(missing_ok=True)

    def mark_refresh_pending(self):
        with self.pending.open('w',encoding='ascii') as stream:
            stream.write('pending')
            stream.flush()
            os.fsync(stream.fileno())


class DeviceIdentity:
    def __init__(self,transport,vault):
        self.transport,self.vault=transport,vault

    def enroll(self,code,name,child_sid):
        status,_,body=self.transport.request('POST','/api/v1/agent/enroll',
            body=json.dumps({'code':code,'name':name,'windows_sid':child_sid}).encode(),
            headers={'Content-Type':'application/json'})
        if status!=201:
            raise ConnectionError(f'Enrollment rejected: HTTP {status}')
        credentials=Credentials.parse(json.loads(body))
        self.vault.save(credentials)
        return credentials.device_id

    def token(self,now=None,*,force_refresh=False):
        now=now or datetime.now(timezone.utc)
        credentials=self.vault.load()
        if not force_refresh and timestamp(credentials.access_expires_at)>now+timedelta(seconds=60):
            return credentials.access_token
        if self.vault.pending.exists():
            # A refresh may already have been consumed by the server before a
            # crash/lost reply. Replaying it would revoke the token family.
            raise ReenrollmentRequired('Ambiguous refresh; enroll the device again')
        if timestamp(credentials.refresh_expires_at)<=now:
            raise ReenrollmentRequired('Device credential expired')
        arguments={'body':json.dumps({'refresh_token':credentials.refresh_token}).encode(),
            'headers':{'Content-Type':'application/json'}}
        request=getattr(self.transport,'request_with_intent',None)
        if request is not None:
            status,_,body=request('POST','/api/v1/agent/refresh',before_send=self.vault.mark_refresh_pending,**arguments)
        else:
            self.vault.mark_refresh_pending()
            status,_,body=self.transport.request('POST','/api/v1/agent/refresh',**arguments)
        if status!=200:
            raise ReenrollmentRequired(f'Refresh rejected: HTTP {status}')
        updated=Credentials.parse(json.loads(body))
        if updated.device_id!=credentials.device_id:
            raise ValueError('Refresh changed device identity')
        self.vault.save(updated)
        return updated.access_token
