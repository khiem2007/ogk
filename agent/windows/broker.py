"""Bounded authorization and telemetry state for the B05 local broker."""
from __future__ import annotations

from collections import OrderedDict
from datetime import datetime, timezone
import json
import threading
import time
from uuid import UUID

from agent.tray.models import assert_nt2_clean

MAX_BYTES = 4096


class Broker:
    def __init__(self, child_sid: str, *, monotonic=time.monotonic, utcnow=lambda: datetime.now(timezone.utc)):
        self.child_sid = child_sid
        self.monotonic, self.utcnow = monotonic, utcnow
        self.session_id = 0
        self.helper_pid = 0
        self.sample = None
        self.received_at = float('-inf')
        self.status = {"connectivity": "degraded", "source": "missing_helper", "authorized": False}
        self.seen = OrderedDict()
        self.lock = threading.RLock()
        self.request_sink = None
        self.enforcement_wake = None

    def bind(self, session_id: int, helper_pid: int):
        with self.lock:
            self.session_id, self.helper_pid = session_id, helper_pid
            self.sample = None
            self.received_at = float('-inf')

    def fresh(self):
        return self.sample is not None and 0 <= self.monotonic() - self.received_at <= 5 and self.sample['tray_visible']

    def exchange(self, raw: bytes, peer: tuple[str, int, int]) -> bytes:
        with self.lock:
            if peer != (self.child_sid, self.session_id, self.helper_pid) or not self.helper_pid:
                raise PermissionError("IPC peer is not the supervised child helper")
            if len(raw) > MAX_BYTES:
                raise ValueError("IPC payload exceeds 4096 bytes")
            message = json.loads(raw)
            if not isinstance(message, dict) or set(message) != {'schema_version','message_id','sent_at','session_id','child_sid','message_type','payload'}:
                raise ValueError("Invalid IPC envelope")
            if type(message['schema_version']) is not int or message['schema_version'] != 1 or type(message['session_id']) is not int or message['session_id'] != self.session_id or message['child_sid'] != self.child_sid:
                raise PermissionError("IPC envelope identity mismatch")
            identifier = str(UUID(message['message_id']))
            stamp = datetime.fromisoformat(message['sent_at'].replace('Z','+00:00'))
            if stamp.utcoffset() is None or abs((self.utcnow()-stamp).total_seconds()) > 30:
                raise ValueError("Stale IPC timestamp")
            now = self.monotonic()
            while self.seen and next(iter(self.seen.values())) < now - 65:
                self.seen.popitem(last=False)
            if identifier in self.seen or len(self.seen) >= 4096:
                raise ValueError("IPC replay or replay cache full")
            payload = message['payload']
            if not isinstance(payload, dict):
                raise ValueError("Invalid IPC payload")
            assert_nt2_clean(payload)
            kind = message['message_type']
            if kind == 'telemetry.sample':
                required = {'sampled_at','monotonic_ms','session_active','locked','sleeping','idle_seconds','tray_visible'}
                if not required <= payload.keys() or payload.keys() - required - {'foreground_executable'}:
                    raise ValueError("Invalid telemetry fields")
                for key in ('session_active','locked','sleeping','tray_visible'):
                    if type(payload[key]) is not bool:
                        raise ValueError("Invalid telemetry flag")
                for key, maximum in (('idle_seconds',604800),('monotonic_ms',2**63-1)):
                    if type(payload[key]) is not int or not 0 <= payload[key] <= maximum:
                        raise ValueError("Invalid telemetry number")
                observed = datetime.fromisoformat(payload['sampled_at'].replace('Z','+00:00'))
                if observed.utcoffset() is None or abs((self.utcnow()-observed).total_seconds()) > 5:
                    raise ValueError("Stale telemetry sample")
                name = payload.get('foreground_executable')
                if name is not None and (not isinstance(name,str) or len(name)>128 or any(c in name for c in '/\\:')):
                    raise ValueError("Only executable basename is allowed")
                if self.sample is not None and payload['monotonic_ms'] <= self.sample['monotonic_ms']:
                    raise ValueError("Telemetry monotonic time did not advance")
                self.sample = dict(payload)
                self.received_at = now
                if self.enforcement_wake is not None:
                    self.enforcement_wake.set()
            elif kind == 'status.get':
                if payload and payload != {'action':'authorize_exit'}:
                    raise ValueError("Unsupported status request")
            elif kind == 'notification.ack':
                pass
            elif kind == 'request.submit' and self.request_sink is not None:
                self.request_sink(payload)
            else:
                raise PermissionError("Message type is not enabled by B05")
            self.seen[identifier] = now
            response = {'message_type':'status.get', 'payload':dict(self.status, authorized=False)}
            encoded = json.dumps(response, separators=(',',':'), allow_nan=False).encode()
            if len(encoded)>MAX_BYTES:
                raise ValueError("Status response too large")
            return encoded
