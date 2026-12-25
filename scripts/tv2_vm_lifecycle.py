"""Disposable-VM B10: retain data, uninstall/restore DNS, reinstall and reboot.

Runs as SYSTEM from protected local source. A checkpoint prevents repeating
installation actions on startup or after an interrupted recovery.
"""
from __future__ import annotations
from datetime import datetime,timezone
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import traceback
from uuid import uuid4

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))


def copy_retained_state(source,destination):
    """Retain databases/credentials while keeping the new installer config/CA."""
    source,destination=Path(source).absolute(),Path(destination).absolute()
    pending=[source,destination]
    while pending:
        node=pending.pop()
        if node.resolve()!=node.absolute() or node.is_symlink():
            raise ValueError('Refusing redirected lifecycle state')
        if node.is_dir() and node!=destination:
            pending.extend(node.iterdir())
    for node in source.iterdir():
        if node.name in ('config.json','server-ca.pem'):
            continue
        target=destination/node.name
        if target.exists():
            raise ValueError('Unexpected existing state in fresh installation')
        if node.is_dir():
            shutil.copytree(node,target)
        else:
            shutil.copy2(node,target)


def write_json(path,value):
    path=Path(path)
    temporary=path.with_suffix('.tmp')
    with temporary.open('w',encoding='utf-8') as stream:
        json.dump(value,stream,indent=2)
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)


def main():
    import psutil,winreg,win32serviceutil,win32service
    from scripts.tv2_vm_acceptance import ROOT,STATE,LAB,REPO,identity,parent_client,enroll,ps_file,current_ready,wait,status,command
    from scripts.tv2_lab_preflight import preserve_rows,verify_rows
    from agent.sync.credentials import CredentialVault
    from agent.windows.dns_adapter import load_backup,same_configuration
    from agent.windows.dns_driver import WindowsDNSDriver
    if identity(os.getpid())[:2]!=('S-1-5-18',0):
        raise PermissionError('Lifecycle requires LocalSystem Session 0')
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'HARDWARE\DESCRIPTION\System\BIOS') as key:
        if 'virtualbox' not in winreg.QueryValueEx(key,'SystemProductName')[0].casefold():
            raise RuntimeError('Lifecycle is restricted to the disposable VirtualBox lab')
    assert ROOT.resolve()==Path(r'C:\Program Files\OpenGuardKidsB05')
    assert STATE.resolve()==Path(r'C:\ProgramData\OpenGuardKidsB05')
    assert LAB.resolve()==Path(r'C:\lab\tv2-lab')
    public=Path(r'C:\lab\tv2-lifecycle-progress.json')
    output=Path(r'C:\lab\tv2-lifecycle-acceptance.json')
    checkpoint=LAB/'lifecycle-checkpoint.json'
    def progress(step): write_json(public,{'step':step,'network_link':'on'})
    def machine_total():
        with closing(sqlite3.connect(STATE/'usage.sqlite')) as db:
            return db.execute("SELECT COALESCE(SUM(seconds),0) FROM usage WHERE app_id=''").fetchone()[0]
    saved=json.loads(checkpoint.read_text()) if checkpoint.exists() else {'phase':'new'}
    report=json.loads(output.read_text()) if output.exists() else {'started_at':datetime.now(timezone.utc).isoformat(),'passed':False}
    if saved['phase']=='complete':
        progress('completed')
        return
    if saved['phase']=='needs_manual_recovery':
        raise RuntimeError('Review retained state and checkpoint before another lifecycle attempt')
    client=None
    try:
        if saved['phase']=='new':
            installed=ROOT/'bin/OpenGuardKids.exe'
            bundle=REPO/'runtime/dist/OpenGuardKids'
            digest=hashlib.sha256(installed.read_bytes()).hexdigest()
            assert hashlib.sha256((bundle/'OpenGuardKids.exe').read_bytes()).hexdigest()==digest
            report['binary_sha256']=digest
            original=load_backup(LAB/'original-dns.json')
            progress('waiting_for_Child_before_lifecycle')
            initial=wait(current_ready,600,'Child ready before lifecycle test')
            progress('stopping_agent_for_retained_state_install_test')
            service_pid=initial['service_pid']
            process=psutil.Process(service_pid)
            win32serviceutil.StopService('OpenGuardKidsB05')
            win32serviceutil.WaitForServiceStatus('OpenGuardKidsB05',win32service.SERVICE_STOPPED,180)
            process.wait(30)
            before=preserve_rows(STATE)
            device=CredentialVault(STATE/'credentials.dpapi').load().device_id
            client,private=parent_client()
            progress('uninstalling_and_verifying_DNS_restore')
            ps_file('uninstall_agent.ps1')
            assert not ROOT.exists()
            driver=WindowsDNSDriver('10.0.2.3',lambda:False)
            assert same_configuration(driver.read(original.adapter_guid),original)
            report['uninstall_dns_restored']=True
            retained=LAB/('lifecycle-retained-'+uuid4().hex)
            assert retained.resolve().parent==LAB.resolve() and not retained.exists()
            STATE.rename(retained)
            saved={'phase':'state_retained','backup':str(retained),'device':device,'binary_sha256':digest}
            write_json(checkpoint,saved)
            progress('installing_same_bundle_and_restoring_retained_state')
            ps_file('install_agent.ps1','-AgentDirectory',bundle,'-ChildAccount','Child','-NetworkConfig',LAB/'network.json')
            copy_retained_state(retained,STATE)
            assert enroll(client,private)==device
            verify_rows(STATE,before)
            report.update(same_device=True,usage_and_queues_preserved=True,private_state_backup_retained=True)
            win32serviceutil.StartService('OpenGuardKidsB05')
            progress('waiting_for_Child_after_reinstall')
            value=wait(current_ready,600,'Child ready after reinstall')
            assert identity(value['service_pid'])[:2]==('S-1-5-18',0)
            command(client,device,'CLEAR_MANUAL_LOCK')
            report['reinstalled_bundle_running']=True
            report['before_reboot_usage_seconds']=machine_total()
            saved.update(phase='reboot_requested',before_boot_time=psutil.boot_time())
            write_json(checkpoint,saved)
            report['reboot_requested']=True
            write_json(output,report)
            progress('rebooting_VM_for_lifecycle')
            subprocess.run(['shutdown.exe','/r','/t','5'],check=True)
            return
        if saved['phase']!='reboot_requested':
            raise RuntimeError('Incomplete lifecycle requires manual recovery')
        if psutil.boot_time()<=saved['before_boot_time']+1:
            progress('rebooting_VM_for_lifecycle')
            return
        progress('waiting_for_Child_after_reboot')
        value=wait(current_ready,600,'Child and verified agent ready after reboot')
        assert identity(value['service_pid'])[:2]==('S-1-5-18',0)
        assert hashlib.sha256((ROOT/'bin/OpenGuardKids.exe').read_bytes()).hexdigest()==saved['binary_sha256']
        assert CredentialVault(STATE/'credentials.dpapi').load().device_id==saved['device']
        assert machine_total()>=report['before_reboot_usage_seconds']
        report.update(passed=True,guest_reboot_recovered=True,service_session_after_reboot=0,
            host_must_confirm_no_cold_start=True)
        saved['phase']='complete'
        write_json(checkpoint,saved)
        write_json(output,report)
        progress('completed')
    except BaseException:
        report['error']=traceback.format_exc()
        report['passed']=False
        if saved['phase']!='reboot_requested':
            saved['phase']='needs_manual_recovery'
            write_json(checkpoint,saved)
        write_json(output,report)
        progress('failed')
        raise
    finally:
        if client is not None: client.close()


if __name__=='__main__':
    main()
