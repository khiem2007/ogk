"""Reauthorize the existing disposable-lab device without replaying refresh.

Called as SYSTEM while the agent is stopped. Private parent credentials and
the one-use enrollment code stay in protected lab/state directories.
"""
from __future__ import annotations
from contextlib import closing
import json
from pathlib import Path
import sqlite3


def preserve_rows(state: Path):
    rows={}
    for name,table in (('usage.sqlite','usage'),('events.sqlite','events'),('requests.sqlite','requests')):
        path=state/name
        if path.exists():
            with closing(sqlite3.connect(path)) as db:
                rows[name]=(table,db.execute('SELECT * FROM '+table+' ORDER BY rowid').fetchall())
    return rows


def verify_rows(state: Path, before):
    for name,(table,rows) in before.items():
        with closing(sqlite3.connect(state/name)) as db:
            if db.execute('SELECT * FROM '+table+' ORDER BY rowid').fetchall()!=rows:
                raise RuntimeError('Reauthorization changed retained local usage or queues')


def prepare_existing_device():
    import os,winreg,win32serviceutil,win32service
    from scripts.tv2_vm_acceptance import STATE,LAB,identity,parent_client,enroll
    from agent.sync.credentials import CredentialVault
    from agent.windows.dns_driver import powershell
    if identity(os.getpid())[:2]!=('S-1-5-18',0):
        raise PermissionError('Lab preflight requires LocalSystem Session 0')
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'HARDWARE\DESCRIPTION\System\BIOS') as key:
        if 'virtualbox' not in winreg.QueryValueEx(key,'SystemProductName')[0].casefold():
            raise RuntimeError('Reauthorization is restricted to the dedicated VirtualBox lab')
    if win32serviceutil.QueryServiceStatus('OpenGuardKidsB05')[1]!=win32service.SERVICE_STOPPED:
        raise RuntimeError('Stop the agent before lab reauthorization')
    vault=CredentialVault(STATE/'credentials.dpapi')
    previous=vault.load().device_id  # Refuse to silently provision a new device.
    checkpoint=json.loads((LAB/'checkpoint.json').read_text())
    if checkpoint.get('device')!=previous:
        raise RuntimeError('Lab checkpoint and enrolled device do not agree')
    effects=STATE/'effects.sqlite'
    if effects.exists():
        with closing(sqlite3.connect(effects)) as db:
            if db.execute("SELECT 1 FROM local_state WHERE key='deleted'").fetchone():
                raise RuntimeError('Deleted device requires explicit administrative recovery')
    before=preserve_rows(STATE)
    # A backend restart loads the reviewed API change, with the same lab DB/CA.
    powershell('Stop-ScheduledTask OGK-TV2-LabBackend; Start-ScheduledTask OGK-TV2-LabBackend')
    client,private=parent_client()
    try:
        recovered=enroll(client,private)
        if recovered!=previous:
            raise RuntimeError('Reauthorization changed device identity; do not resume measurements')
        verify_rows(STATE,before)
    finally:
        client.close()
    return {'fresh_parent_code_used':True,'same_device':True,'usage_and_queues_preserved':True,
            'backend_restarted':True}
