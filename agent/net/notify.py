"""Small bounded RFC 6455 notification client over the pinned TLS transport.

Notifications only wake durable polling; unsupported frames reconnect rather
than replacing the authoritative command queue.
"""
import base64
import hashlib
import json
import os
import struct


class CommandNotifications:
    def __init__(self,transport,access_token):
        if any(c.isspace() for c in access_token):
            raise ValueError('Invalid bearer credential')
        self.connection=transport.verified_connection()
        self.socket=self.connection.sock
        # Uvicorn sends a ping every 20s by default. Leave room for both the
        # interval and scheduling jitter; a real stalled peer still reconnects.
        self.socket.settimeout(60)
        self.stream=self.socket.makefile('rb')
        key=base64.b64encode(os.urandom(16)).decode()
        host=transport._host
        authority=f'[{host}]' if ':' in host else host
        request=(f'GET /api/v1/agent/commands/notify HTTP/1.1\r\nHost: {authority}:{transport._port}\r\n'
                 'Upgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Version: 13\r\n'
                 f'Sec-WebSocket-Key: {key}\r\nAuthorization: Bearer {access_token}\r\n\r\n')
        try:
            self.socket.sendall(request.encode('ascii'))
            status=self.stream.readline(4096)
            if not status.startswith(b'HTTP/1.1 101 '):
                raise ConnectionError('WebSocket upgrade rejected')
            headers={}
            size=len(status)
            while True:
                line=self.stream.readline(4096)
                size+=len(line)
                if not line or size>16384:
                    raise ValueError('Invalid WebSocket headers')
                if line==b'\r\n':
                    break
                name,value=line.decode('ascii').split(':',1)
                name=name.lower()
                if name in headers:
                    raise ValueError('Duplicate WebSocket header')
                headers[name]=value.strip()
            expected=base64.b64encode(hashlib.sha1((key+'258EAFA5-E914-47DA-95CA-C5AB0DC85B11').encode()).digest()).decode()
            if (headers.get('sec-websocket-accept')!=expected or headers.get('upgrade','').lower()!='websocket'
                    or 'upgrade' not in [part.strip() for part in headers.get('connection','').lower().split(',')]
                    or 'sec-websocket-extensions' in headers):
                raise ValueError('Invalid WebSocket handshake')
        except Exception:
            self.close()
            raise

    def _read(self,length):
        data=self.stream.read(length)
        if len(data)!=length:
            raise ConnectionError('WebSocket closed')
        return data

    def _control(self,opcode,payload):
        mask=os.urandom(4)
        self.socket.sendall(bytes((0x80|opcode,0x80|len(payload)))+mask+
                            bytes(value^mask[index%4] for index,value in enumerate(payload)))

    def receive(self):
        while True:
            first,second=self._read(2)
            opcode=first&15
            if not first&128 or first&0x70 or second&128:
                raise ValueError('Unsupported WebSocket frame')
            length=second&127
            if length==126:
                length=struct.unpack('!H',self._read(2))[0]
            elif length==127:
                length=struct.unpack('!Q',self._read(8))[0]
            if length>4096 or (opcode>=8 and length>125):
                raise ValueError('WebSocket frame too large')
            payload=self._read(length)
            if opcode==8:
                raise ConnectionError('WebSocket closed')
            if opcode==9:
                self._control(10,payload)
            elif opcode==10:
                continue
            elif opcode==1:
                message=json.loads(payload)
                if not isinstance(message,dict) or message.get('type')!='command.created':
                    raise ValueError('Unsupported command notification')
                return message
            else:
                raise ValueError('Unsupported WebSocket opcode')

    def close(self):
        try:
            self.socket.shutdown(2)
        except OSError:
            pass
        self.stream.close()
        self.connection.close()
