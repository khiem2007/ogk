"""Idempotent command effects persisted independently of transport ACKs."""
from __future__ import annotations
from datetime import datetime,timedelta,time,timezone
import json
from pathlib import Path
import sqlite3
from zoneinfo import ZoneInfo

from agent.core.models import Grant
from agent.sync.commands import ExecutionResult,_validate_command,_parse_time
from agent.sync.storage import decode_storage_text,encode_storage_text
from contracts.storage_encryption import StorageCipher


class CommandEffects:
    def __init__(self,path: Path,clock,timezone_name,cipher: StorageCipher | None = None):
        self.clock=clock
        self.zone=ZoneInfo(timezone_name)
        self.cipher=cipher
        self.connection=sqlite3.connect(path)
        self.connection.executescript('''
            CREATE TABLE IF NOT EXISTS effects(command_id TEXT PRIMARY KEY,intent TEXT NOT NULL,result TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS local_state(key TEXT PRIMARY KEY,value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS local_grants(grant_id TEXT PRIMARY KEY,body TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS server_grants(grant_id TEXT PRIMARY KEY,body TEXT NOT NULL);
        ''')
        self.connection.commit()

    @property
    def manual_lock(self):
        row=self.connection.execute("SELECT value FROM local_state WHERE key='manual_lock'").fetchone()
        return bool(row and row[0]=='true')

    @property
    def manual_override(self):
        row=self.connection.execute("SELECT value FROM local_state WHERE key='manual_lock'").fetchone()
        return (row[0]=='true') if row else None

    def policy_changed(self,version):
        row=self.connection.execute("SELECT value FROM local_state WHERE key='policy_version'").fetchone()
        with self.connection:
            if row is not None and int(row[0])<version:
                self.connection.execute("DELETE FROM local_state WHERE key='manual_lock'")
            self.connection.execute("INSERT INTO local_state VALUES ('policy_version',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(str(version),))

    @staticmethod
    def recovered(path,command,cipher: StorageCipher | None = None):
        if not Path(path).exists():
            return None
        _validate_command(command)
        intent=dict(command)
        intent.pop('status')
        with sqlite3.connect(path) as connection:
            row=connection.execute('SELECT intent,result FROM effects WHERE command_id=?',(command['command_id'],)).fetchone()
        if row:
            stored=decode_storage_text(row[0],cipher,context='agent.effects.intent')
            if stored!=json.dumps(intent,sort_keys=True):
                raise ValueError('Conflicting command effect replay')
            return ExecutionResult(**json.loads(row[1]))
        return None

    @property
    def deleted(self):
        return self.connection.execute("SELECT 1 FROM local_state WHERE key='deleted'").fetchone() is not None

    def update_server_grants(self,values,device_id):
        from uuid import UUID
        prepared=[]
        for value in values:
            if value.get('device_id')!=device_id:
                raise ValueError('Grant device mismatch')
            identifier=str(UUID(value['grant_id']))
            start,end=_parse_time(value['valid_from']),_parse_time(value['valid_until'])
            if not 0<(end-start).total_seconds()<=14400:
                raise ValueError('Grant interval invalid')
            scope=value['scope']
            if set(scope)=={'app_id'}:
                UUID(scope['app_id'])
            elif set(scope)=={'local_date','amount_seconds'}:
                if type(scope['amount_seconds']) is not int or not 60<=scope['amount_seconds']<=14400:
                    raise ValueError('Grant amount invalid')
                datetime.strptime(scope['local_date'],'%Y-%m-%d')
            else:
                raise ValueError('Grant scope invalid')
            body=json.dumps(value,sort_keys=True)
            previous=self.connection.execute('SELECT body FROM server_grants WHERE grant_id=?',(identifier,)).fetchone()
            if previous and decode_storage_text(previous[0],self.cipher,context='agent.server_grants.body')!=body:
                raise ValueError('Grant replay changed its expiry or scope')
            prepared.append((identifier,encode_storage_text(body,self.cipher,context='agent.server_grants.body')))
        with self.connection:
            self.connection.execute('DELETE FROM server_grants')
            self.connection.executemany('INSERT INTO server_grants VALUES (?,?)',prepared)

    def apply(self,command,*,session_locked=False,session_disconnected=False,delete_data=None):
        identifier,expiry=_validate_command(command)
        intent=dict(command)
        intent.pop('status')
        serialized=json.dumps(intent,sort_keys=True)
        row=self.connection.execute('SELECT intent,result FROM effects WHERE command_id=?',(identifier,)).fetchone()
        if row:
            stored=decode_storage_text(row[0],self.cipher,context='agent.effects.intent')
            if stored!=serialized:
                raise ValueError('Conflicting command effect replay')
            return ExecutionResult(**json.loads(row[1]))
        now=self.clock.now_utc().astimezone(timezone.utc)
        if now>=expiry:
            return ExecutionResult('failed','COMMAND_EXPIRED')
        kind=command['command_type']
        if kind=='LOCK_SESSION' and not (session_locked or session_disconnected):
            raise RuntimeError('Session-side lock confirmation required')
        if kind=='DELETE_ALL_DATA':
            if delete_data is None:
                raise RuntimeError('Delete-data handler required')
            delete_data()
        with self.connection:
            if kind in ('LOCK_SESSION','CLEAR_MANUAL_LOCK'):
                value='true' if kind=='LOCK_SESSION' else 'false'
                self.connection.execute("INSERT INTO local_state VALUES ('manual_lock',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(value,))
            if kind in ('TEMPORARY_TIME_EXEMPTION','EXEMPT_UNTIL_LOCAL_DAY_END'):
                midnight=datetime.combine(now.astimezone(self.zone).date()+timedelta(days=1),time.min,self.zone).astimezone(timezone.utc)
                end=min(now+timedelta(seconds=900),midnight) if kind=='TEMPORARY_TIME_EXEMPTION' else midnight
                grant={'grant_id':command['payload']['grant_id'],'scope':'TIME_EXEMPTION',
                       'valid_from':now.isoformat(),'expires_at':end.isoformat()}
                body=json.dumps(grant)
                self.connection.execute(
                    'INSERT OR IGNORE INTO local_grants VALUES (?,?)',
                    (grant['grant_id'],encode_storage_text(body,self.cipher,context='agent.local_grants.body')),
                )
            if kind=='DELETE_ALL_DATA':
                self.connection.execute('DELETE FROM local_grants')
                self.connection.execute('DELETE FROM server_grants')
                self.connection.execute('DELETE FROM local_state')
                self.connection.execute("INSERT INTO local_state VALUES ('deleted','true')")
            result=ExecutionResult('executed',('SESSION_LOCKED' if session_locked else 'SESSION_DISCONNECTED') if kind=='LOCK_SESSION' else 'APPLIED')
            self.connection.execute(
                'INSERT INTO effects VALUES (?,?,?)',
                (
                    identifier,
                    encode_storage_text(serialized,self.cipher,context='agent.effects.intent'),
                    json.dumps(result.__dict__),
                ),
            )
        return result

    def grants(self):
        result=[]
        now=self.clock.now_utc()
        for (body,) in self.connection.execute('SELECT body FROM local_grants'):
            body=decode_storage_text(body,self.cipher,context='agent.local_grants.body')
            value=json.loads(body)
            start,end=_parse_time(value['valid_from']),_parse_time(value['expires_at'])
            if start<=now<end:
                result.append(Grant(value['grant_id'],value['scope'],start,end))
        for (body,) in self.connection.execute('SELECT body FROM server_grants'):
            body=decode_storage_text(body,self.cipher,context='agent.server_grants.body')
            value=json.loads(body)
            start,end=_parse_time(value['valid_from']),_parse_time(value['valid_until'])
            scope=value['scope']
            if start<=now<end:
                result.append(Grant(value['grant_id'],'APP_EXCEPTION' if 'app_id' in scope else 'EXTRA_TIME',
                    start,end,scope.get('amount_seconds'),scope.get('app_id'),scope.get('local_date')))
        return tuple(result)

    def close(self):
        self.connection.close()
