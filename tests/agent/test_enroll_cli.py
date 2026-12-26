"""Re-enrollment must release SQLite handles before removing deleted state."""
import ctypes
import json
import sqlite3
import sys
from types import SimpleNamespace

from agent.windows import cli


def test_deleted_state_database_is_closed_before_reenrollment(tmp_path,monkeypatch):
    state=tmp_path/'state'
    state.mkdir()
    effects=state/'effects.sqlite'
    with sqlite3.connect(effects) as db:
        db.execute('CREATE TABLE local_state (key TEXT PRIMARY KEY)')
        db.execute("INSERT INTO local_state VALUES ('deleted')")
    db.close()
    (state/'config.json').write_text(json.dumps({'child_sid':'S-1-5-21-1',
        'server':{'url':'https://lab.test','pins':['test']}}))
    code=tmp_path/'code'
    code.write_text('ABCDEFGH')
    monkeypatch.setattr(sys,'argv',['agent','enroll','--state',str(state),'--code-file',str(code)])
    monkeypatch.setattr(ctypes,'windll',SimpleNamespace(shell32=SimpleNamespace(IsUserAnAdmin=lambda:True)),raising=False)
    monkeypatch.setitem(sys.modules,'win32serviceutil',SimpleNamespace(QueryServiceStatus=lambda name:(0,1)))
    monkeypatch.setitem(sys.modules,'win32service',SimpleNamespace(SERVICE_STOPPED=1))
    from agent.net import https
    from agent.sync import credentials
    monkeypatch.setattr(https,'PinnedHTTPSClient',lambda *a,**k:object())
    monkeypatch.setattr(credentials,'CredentialVault',lambda path:SimpleNamespace(load=lambda:SimpleNamespace(device_id='same')))
    opened=[]
    connect=sqlite3.connect
    class Connection(sqlite3.Connection):
        closed=False
        def close(self):
            self.closed=True
            return super().close()
    def tracked_connect(*args,**kwargs):
        connection=connect(*args,**kwargs,factory=Connection)
        opened.append(connection)
        return connection
    monkeypatch.setattr(sqlite3,'connect',tracked_connect)
    class Identity:
        def __init__(self,client,vault):
            self.vault=vault
        def enroll(self,*args):
            assert opened and all(connection.closed for connection in opened)
            return 'same'
    monkeypatch.setattr(credentials,'DeviceIdentity',Identity)
    assert cli.main()==0
    assert not effects.exists()
