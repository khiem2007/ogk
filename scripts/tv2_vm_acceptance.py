"""Destructive only to the named disposable VM agent install; run as SYSTEM.

Preserves the previous B05 installation, retains DNS recovery files on failure,
and records actual outcomes. Never run this lab harness on a family computer.
"""
from __future__ import annotations
from contextlib import closing
from dataclasses import asdict
from datetime import datetime,timedelta,timezone
import json
import hashlib
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import time
import traceback
from uuid import uuid4

REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO))
from scripts.tv2_lab_backend import LAB,configure
from agent.windows.dns_driver import WindowsDNSDriver,powershell
from agent.windows.dns_adapter import load_backup,same_configuration
from agent.windows.pipe import identity

ROOT=Path(os.environ['ProgramFiles'])/'OpenGuardKidsB05'
STATE=Path(os.environ['ProgramData'])/'OpenGuardKidsB05'
PUBLIC=Path(r'C:\lab\tv2-progress.json')
REPORT=Path(r'C:\lab\tv2-acceptance.json')
DEMO=Path(r'C:\lab\OGKDemo\ogk-renamed-demo.exe')


def progress(step,**values):
    PUBLIC.write_text(json.dumps({'step':step,**values}),encoding='utf-8')


def wait(predicate,seconds=60,description='condition'):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        value=predicate()
        if value:
            return value
        time.sleep(.2)
    raise TimeoutError(description)


def status():
    try:
        return json.loads((STATE/'status.json').read_text())
    except (FileNotFoundError,json.JSONDecodeError):
        return {}


def ps_file(name,*arguments):
    result=subprocess.run(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',str(REPO/'scripts'/name),*map(str,arguments)],
        capture_output=True,timeout=300,creationflags=subprocess.CREATE_NO_WINDOW)
    (LAB/(name+'.log')).write_bytes(result.stdout+result.stderr)
    if result.returncode:
        raise RuntimeError(name+' failed; inspect protected lab log')


def parent_client():
    import httpx
    private=configure()
    client=httpx.Client(base_url='https://localhost:8443',verify=str(LAB/'ca.pem'),timeout=10,trust_env=False)
    wait(lambda:health(client),60,'TLS backend startup')
    response=client.post('/api/v1/auth/login',json={'email':'parent@windows-lab.test','password':private['password']})
    response.raise_for_status()
    client.headers['X-CSRF-Token']=response.headers['X-CSRF-Token']
    return client,private


def health(client):
    try:
        return client.get('/api/v1/health').status_code==200
    except Exception:
        return False


def enroll(client,private):
    response=client.post('/api/v1/enrollment-codes',json={'child_id':private['child_id']})
    response.raise_for_status()
    code=STATE/'lab-enrollment-code.tmp'
    code.write_text(response.json()['code'])
    try:
        result=subprocess.run([str(ROOT/'bin/OpenGuardKids.exe'),'enroll','--code-file',str(code)],timeout=60)
        if result.returncode:
            raise RuntimeError('Frozen enrollment failed')
    finally:
        code.unlink(missing_ok=True)
    from agent.sync.credentials import CredentialVault
    return CredentialVault(STATE/'credentials.dpapi').load().device_id


def install(report,client,private):
    import win32serviceutil,win32service
    progress('preserving_previous_B05')
    backup=LAB/'pre-tv2'
    if not backup.exists():
        backup.mkdir()
        if ROOT.exists():
            win32serviceutil.StopService('OpenGuardKidsB05')
            win32serviceutil.WaitForServiceStatus('OpenGuardKidsB05',win32service.SERVICE_STOPPED,180)
            subprocess.run(['sc.exe','delete','OpenGuardKidsB05'],check=True,capture_output=True)
            time.sleep(2)
            # Only these two literal agent directories are moved. Other lab
            # accounts, installed applications and VM disks are preserved.
            shutil.move(str(ROOT),str(backup/'install'))
            shutil.move(str(STATE),str(backup/'state'))
    progress('DNS_DHCP_static_transactions')
    try:
        with (LAB/'dns-transactions.log').open('w') as log:
            result=subprocess.run([sys.executable,str(REPO/'scripts/windows_dns_lab.py'),'--execute-lab'],stdout=log,stderr=log,timeout=900)
    except Exception:
        original=load_backup(LAB/'original-dns.json')
        WindowsDNSDriver('10.0.2.3',lambda:False).apply(original)
        raise
    if result.returncode:
        raise RuntimeError('Live DNS transactions failed; inspect protected recovery log')
    report['dns_dhcp_static_restore']=True
    progress('installing_frozen_agent')
    ps_file('install_agent.ps1','-AgentDirectory',REPO/'runtime/dist/OpenGuardKids','-ChildAccount','Child','-NetworkConfig',LAB/'network.json')
    report['frozen_installed']=True
    device=enroll(client,private)
    report['enrolled_device']=device
    report['dpapi_credentials']=True
    policy=json.loads((REPO/'contracts/fixtures/policy.valid.json').read_text())['policy']
    policy.update(timezone='Asia/Bangkok',schedule=[],quotas={'total_daily_seconds':14400,'category_daily_seconds':{}},manual_lock=False)
    demo=Path(r'C:\lab\ogk-renamed-demo.exe')
    shutil.copy2(Path(os.environ['SystemRoot'])/'System32/ping.exe',demo)
    from agent.windows.process_rules import sha256_file
    policy['apps']=[{'app_id':str(uuid4()),'executable_name':demo.name,'executable_sha256':sha256_file(demo),'category':'games','decision':'block'}]
    policy['domains']={'mode':'blocklist','hard_block':['blocked.example.test'],'explicit_allow':[], 'category_rules':[],'safesearch_enabled':True}
    response=client.put(f'/api/v1/devices/{device}/policy',json={'expected_version':0,'policy':policy})
    response.raise_for_status()
    (LAB/'policy.json').write_text(json.dumps(policy))
    win32serviceutil.StartService('OpenGuardKidsB05')
    (LAB/'checkpoint.json').write_text(json.dumps({'phase':'installed','device':device}))


def ready(seconds=600):
    progress('waiting_for_visible_Child_helper')
    return wait(current_ready,seconds,'Visible enrolled Child helper/DNS')


def current_ready():
    import win32service,pywintypes
    value=status()
    if not (value.get('connectivity')=='online' and value.get('helper_pid') and value.get('applied_policy_version') and value.get('dns_active')):
        return None
    manager=service=None
    try:
        if not 0<=time.time()-(STATE/'status.json').stat().st_mtime<5:
            return None
        manager=win32service.OpenSCManager(None,None,win32service.SC_MANAGER_CONNECT)
        service=win32service.OpenService(manager,'OpenGuardKidsB05',win32service.SERVICE_QUERY_STATUS)
        live=win32service.QueryServiceStatusEx(service)
        if live['CurrentState']!=win32service.SERVICE_RUNNING or live['ProcessId']!=value.get('service_pid'):
            return None
        if identity(live['ProcessId'])[:2]!=('S-1-5-18',0):
            return None
        child=json.loads((STATE/'config.json').read_text(encoding='utf-8-sig'))['child_sid']
        if identity(value['helper_pid'])[:2]!=(child,value['session_id']):
            return None
        return value
    except (OSError,pywintypes.error):
        return None
    finally:
        if service is not None: win32service.CloseServiceHandle(service)
        if manager is not None: win32service.CloseServiceHandle(manager)


def clock_rollback_lab(report):
    import ctypes,winreg
    from ctypes import wintypes
    from zoneinfo import ZoneInfo
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'HARDWARE\DESCRIPTION\System\BIOS') as key:
        product=winreg.QueryValueEx(key,'SystemProductName')[0]
    if 'virtualbox' not in product.casefold():
        raise RuntimeError('Refusing clock changes outside the disposable VirtualBox guest')
    class SYSTEMTIME(ctypes.Structure):
        _fields_=[(name,wintypes.WORD) for name in ('year','month','weekday','day','hour','minute','second','millisecond')]
    setter=ctypes.WinDLL('kernel32',use_last_error=True).SetSystemTime
    setter.argtypes=[ctypes.POINTER(SYSTEMTIME)]
    setter.restype=wintypes.BOOL
    def set_utc(value):
        fields=SYSTEMTIME(value.year,value.month,0,value.day,value.hour,value.minute,value.second,value.microsecond//1000)
        if not setter(ctypes.byref(fields)):
            raise ctypes.WinError(ctypes.get_last_error())
    before=datetime.now(timezone.utc)
    mono=time.monotonic()
    day=before.astimezone(ZoneInfo('Asia/Bangkok')).date().isoformat()
    def measured():
        with closing(sqlite3.connect(STATE/'usage.sqlite')) as db:
            row=db.execute("SELECT seconds FROM usage WHERE day=? AND app_id=''",(day,)).fetchone()
            return row[0] if row else 0
    used=measured()
    progress('testing_three_hour_clock_rollback_in_guest')
    try:
        set_utc(before-timedelta(hours=3))
        wait(lambda:status().get('reason_code')=='CLOCK_SUSPECT',8,'Native clock anomaly detection')
        frozen=measured()
        assert frozen>=used,'Clock rollback reset the persisted daily usage'
        time.sleep(2)
        assert measured()==frozen,'Usage was credited while the clock was suspect'
        with closing(sqlite3.connect(STATE/'events.sqlite')) as db:
            events=[json.loads(row[0]) for row in db.execute('SELECT body FROM events')]
        assert any(event['payload'].get('reason_code')=='CLOCK_SUSPECT' for event in events)
        report['clock_rollback_three_hours_detected_and_not_credited']=True
    finally:
        set_utc(before+timedelta(seconds=time.monotonic()-mono))
    wait(lambda:status().get('reason_code')!='CLOCK_SUSPECT',15,'Corrected clock resumes policy evaluation')
    progress('unlock_Child_after_clock_test')
    wait(lambda:not status().get('locked',True),600,'Child unlock after clock guard')


def spawn(session,args):
    import win32ts,win32profile,win32process,win32con
    token=win32ts.WTSQueryUserToken(session)
    try:
        env=win32profile.CreateEnvironmentBlock(token,False)
        startup=win32process.STARTUPINFO()
        startup.lpDesktop='winsta0\\default'
        handle,thread,pid,_=win32process.CreateProcessAsUser(token,str(args[0]),subprocess.list2cmdline(list(map(str,args))),None,None,False,
            win32con.CREATE_UNICODE_ENVIRONMENT|win32con.CREATE_NO_WINDOW,env,str(REPO),startup)
        thread.Close()
        return handle,pid
    finally:
        token.Close()


def command(client,device,kind,payload=None):
    started=time.monotonic()
    response=client.post(f'/api/v1/devices/{device}/commands',json={'command_type':kind,
        'expires_at':(datetime.now(timezone.utc)+timedelta(minutes=2)).isoformat(),'payload':payload or {}})
    response.raise_for_status()
    identifier=response.json()['command_id']
    def resolved():
        import httpx
        try:
            response=client.get(f'/api/v1/devices/{device}/commands')
        except httpx.TransportError:
            # Read-only observation can retry after a transient disconnect.
            # The measured interval includes it; mutation POSTs are not retried.
            return None
        response.raise_for_status()
        return next((item for item in response.json() if item['command_id']==identifier and item['status'] in ('executed','failed','expired')),None)
    result=wait(resolved,30,'Command ACK '+kind)
    if result['status']!='executed':
        raise AssertionError('Command did not execute: '+json.dumps(result))
    return time.monotonic()-started


def assert_demo_blocked(session):
    import pywintypes,win32event,win32api
    sequence=status().get('block_sequence',0)
    handle=None
    try:
        try:
            handle,_=spawn(session,[DEMO,'--wait','120'])
        except pywintypes.error as exc:
            # Enforcement can terminate the new process before the Windows
            # creation API returns. An access error alone is never a pass.
            if exc.winerror!=5:
                raise
            # Some guest builds deny cross-session console creation from a
            # scheduled SYSTEM token. The host driver can start this fixture
            # through the actual Child guest-control logon instead. A pass
            # still requires a new confirmed service enforcement event.
            progress('launch_demo_as_child',sequence=sequence,executable=str(DEMO))
        if handle is not None:
            assert win32event.WaitForSingleObject(handle,10000)==0
        wait(lambda:status().get('block_sequence',0)>sequence and status().get('target')==DEMO.name,
            120 if handle is None else 10,'Confirmed native hash block event')
    finally:
        if handle is not None:
            if win32event.WaitForSingleObject(handle,0)==258:
                win32api.TerminateProcess(handle,0)
            handle.Close()


def measure_latency(report,client,device):
    import psutil
    progress('measuring_policy_and_command_latency_30_samples')
    policy=json.loads((LAB/'policy.json').read_text())
    samples=[]
    commands=[]
    resources=[]
    for index in range(30):
        version=status()['applied_policy_version']
        # Change a real enforced parameter, then observe service apply, rather
        # than timing a round trip that leaves the local policy unchanged.
        policy['idle_threshold_seconds']=300+index%2
        started=time.monotonic()
        response=client.put(f'/api/v1/devices/{device}/policy',json={'expected_version':version,'policy':policy})
        response.raise_for_status()
        target=response.json()['policy_version']
        wait(lambda:status().get('applied_policy_version')==target,65,'Signed policy apply')
        samples.append(time.monotonic()-started)
        commands.append(command(client,device,'CLEAR_MANUAL_LOCK'))
        process=psutil.Process(status()['service_pid'])
        resources.append({'rss_bytes':process.memory_info().rss,'cpu_seconds':sum(process.cpu_times()[:2]),'at':time.monotonic()})
        report.update(policy_latency_seconds=list(samples),command_ack_seconds=list(commands),service_resources=list(resources))
        REPORT.write_text(json.dumps(report,indent=2),encoding='utf-8')
        progress('latency_samples',completed=index+1,total=30)
    report.update(policy_latency_seconds=samples,command_ack_seconds=commands,service_resources=resources)
    assert max(samples)<=60
    assert max(commands)<5


def verify(report,client,device):
    import win32event,win32api,win32serviceutil,win32service,psutil
    value=ready()
    if value.get('manual_lock'):
        command(client,device,'CLEAR_MANUAL_LOCK')
    if value.get('locked'):
        progress('unlock_Child_before_campaign')
        wait(lambda:not status().get('locked',True),600,'Unlock Child after a previous lab lock')
        value=ready()
    report['service_identity']=identity(value['service_pid'])[:2]
    report['helper_session']=identity(value['helper_pid'])[1]
    report['tray_visible']=True
    assert report['service_identity']==('S-1-5-18',0)
    progress('checking_real_DNS_and_SafeSearch')
    from dnslib import DNSRecord
    dns_samples=[]
    for address in ('127.0.0.1','::1'):
        for tcp in (False,True):
            reply=DNSRecord.parse(DNSRecord.question('blocked.example.test').send(address,53,tcp=tcp,ipv6=':' in address,timeout=3))
            assert reply.header.rcode==3
            safe=DNSRecord.parse(DNSRecord.question('www.google.com').send(address,53,tcp=tcp,ipv6=':' in address,timeout=3))
            assert any(str(record.rdata).lower()=='forcesafesearch.google.com.' for record in safe.rr)
    for _ in range(30):
        started=time.perf_counter()
        DNSRecord.parse(DNSRecord.question('www.google.com').send('127.0.0.1',53,timeout=3))
        dns_samples.append((time.perf_counter()-started)*1000)
    report['dns_udp_tcp_v4_v6_and_safesearch']=True
    report['dns_latency_ms']=dns_samples
    lookup=subprocess.run(['nslookup.exe','www.google.com','127.0.0.1'],capture_output=True,timeout=15)
    (LAB/'nslookup.txt').write_bytes(lookup.stdout+lookup.stderr)
    report['nslookup_exit_code']=lookup.returncode
    progress('checking_live_hash_block')
    DEMO.parent.mkdir(exist_ok=True)
    powershell("icacls C:\\lab\\OGKDemo /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' '*S-1-5-32-545:(OI)(CI)RX' | Out-Null; icacls C:\\lab\\OGKDemo /inheritance:r | Out-Null")
    shutil.copytree(REPO/'runtime/lab-dist/OGKDemo',DEMO.parent,dirs_exist_ok=True)
    shutil.copy2(DEMO.parent/'OGKDemo.exe',DEMO)
    from agent.windows.process_rules import sha256_file
    response=client.get(f'/api/v1/devices/{device}/policy')
    response.raise_for_status()
    snapshot=response.json()
    policy=snapshot['policy']
    policy['apps'][0].update(executable_name='different-name.exe',executable_sha256=sha256_file(DEMO))
    response=client.put(f'/api/v1/devices/{device}/policy',json={'expected_version':snapshot['policy_version'],'policy':policy})
    response.raise_for_status()
    wait(lambda:status().get('applied_policy_version')==response.json()['policy_version'],65,'Demo hash policy apply')
    (LAB/'policy.json').write_text(json.dumps(policy))
    assert_demo_blocked(value['session_id'])
    report['signed_policy_hash_blocked']=True
    measure_latency(report,client,device)
    progress('confirming_native_session_lock')
    report['lock_ack_seconds']=command(client,device,'LOCK_SESSION')
    assert status().get('locked') is True
    assert report['lock_ack_seconds']<5
    command(client,device,'CLEAR_MANUAL_LOCK')
    progress('unlock_Child_to_continue')
    wait(lambda:not status().get('locked',True),600,'Child unlock after native LOCK_SESSION')
    progress('checking_grant_survives_restart')
    command(client,device,'TEMPORARY_TIME_EXEMPTION',{'grant_id':str(uuid4()),'scope':'time_limits','duration_seconds':900})
    with closing(sqlite3.connect(STATE/'effects.sqlite')) as db:
        before=db.execute('SELECT * FROM local_grants').fetchall()
    win32serviceutil.RestartService('OpenGuardKidsB05',waitSeconds=180)
    ready()
    with closing(sqlite3.connect(STATE/'effects.sqlite')) as db:
        assert db.execute('SELECT * FROM local_grants').fetchall()==before
    report['grant_deadline_preserved_after_service_restart']=True
    progress('testing_service_crash_recovery')
    old=ready()
    old_process=psutil.Process(old['service_pid'])
    assert Path(old_process.exe()).resolve()==(ROOT/'bin/OpenGuardKids.exe').resolve()
    old_helper=psutil.Process(old['helper_pid'])
    used=old['measured_active_seconds']
    started=time.monotonic()
    old_process.terminate()
    old_process.wait(10)
    recovered=wait(lambda:(value if (value:=current_ready()) and value['service_pid']!=old['service_pid'] else None),600,'SCM recovery with a fresh service/helper')
    wait(lambda:not old_helper.is_running(),30,'Superseded helper exits')
    assert recovered['measured_active_seconds']>=used
    report['service_crash_recovered_seconds']=time.monotonic()-started
    report['service_crash_preserved_usage_and_retired_orphan']=True
    progress('testing_server_down_cached_policy')
    powershell('Stop-ScheduledTask OGK-TV2-LabBackend')
    try:
        wait(lambda:status().get('connectivity')=='offline',30,'Offline UI status')
        assert status().get('applied_policy_version')==target
        assert_demo_blocked(status()['session_id'])
        report['offline_signed_policy_enforced']=True
        clock_rollback_lab(report)
    finally:
        powershell('Start-ScheduledTask OGK-TV2-LabBackend')
    ready()
    report['reconnected']=True
    (LAB/'checkpoint.json').write_text(json.dumps({'phase':'reboot_pending','device':device}))
    REPORT.write_text(json.dumps(report,indent=2),encoding='utf-8')
    progress('rebooting_VM_for_autostart_test')
    subprocess.run(['shutdown.exe','/r','/t','5'],check=True)


def checkpoint_phase(phase,device):
    path=LAB/'checkpoint.json'
    temporary=path.with_suffix('.tmp')
    temporary.write_text(json.dumps({'phase':phase,'device':device}))
    temporary.replace(path)


def finish(report,device,phase='reboot_pending'):
    import win32serviceutil,win32service
    client,private=parent_client()
    if phase=='reboot_pending':
        value=ready()
        report['windows_reboot_autostart']=True
        report['after_reboot_service_session']=identity(value['service_pid'])[1]
        progress('verifying_local_data_deletion_and_ack')
        report['delete_ack_seconds']=command(client,device,'DELETE_ALL_DATA')
        win32serviceutil.WaitForServiceStatus('OpenGuardKidsB05',win32service.SERVICE_STOPPED,180)
        assert not (STATE/'credentials.dpapi').exists()
        for name,table in (('usage.sqlite','usage'),('events.sqlite','events'),('requests.sqlite','requests'),('policy.sqlite','policy_cache')):
            # sqlite3's transaction context does not close its connection.
            # Close explicitly before the uninstall/rename checks on Windows.
            with closing(sqlite3.connect(STATE/name)) as db:
                assert db.execute('SELECT COUNT(*) FROM '+table).fetchone()[0]==0
        report['delete_all_data_local_acknowledged']=True
        checkpoint_phase('data_deleted',device)
        phase='data_deleted'
    if phase=='data_deleted':
        progress('uninstall_and_DNS_restore')
        original=load_backup(LAB/'original-dns.json')
        ps_file('uninstall_agent.ps1')
        driver=WindowsDNSDriver('10.0.2.3',lambda:False)
        restored=driver.read(original.adapter_guid)
        assert same_configuration(restored,original)
        assert not ROOT.exists()
        report['uninstall_DNS_restored']=True
        report['restored_DNS']=asdict(restored)
        checkpoint_phase('uninstalled',device)
        phase='uninstalled'
    # Keep the tested VM usable. Reinstall the same build and recover its
    # machine-bound identity; the uninstall test above already completed.
    if phase=='uninstalled':
        assert not ROOT.exists()
        retained=LAB/('uninstalled-state-'+uuid4().hex)
        assert STATE.resolve()==Path(r'C:\ProgramData\OpenGuardKidsB05')
        assert retained.resolve().parent==LAB.resolve()
        # Atomic same-volume rename has no copy/delete fallback on failure.
        if STATE.exists():
            STATE.rename(retained)
        checkpoint_phase('reinstall_pending',device)
    progress('reinstalling_same_device')
    if not ROOT.exists():
        ps_file('install_agent.ps1','-AgentDirectory',REPO/'runtime/dist/OpenGuardKids','-ChildAccount','Child','-NetworkConfig',LAB/'network.json')
    # The privacy test deliberately removed the former local state. A fresh
    # parent-issued code is explicit consent to activate this same device again.
    assert enroll(client,private)==device
    win32serviceutil.StartService('OpenGuardKidsB05')
    ready()
    report['final_frozen_agent_running']=True
    report['not_run']=['Physical S3 sleep/resume on real hardware','One-hour measured usage accuracy','Browser UI SafeSearch rendering','Seven-bypass acceptance matrix','Packet capture for M1']
    checkpoint_phase('complete',device)


def complete(report):
    ready()
    sha=hashlib.sha256((ROOT/'bin/OpenGuardKids.exe').read_bytes()).hexdigest()
    if report.get('final_frozen_executable_sha256')!=sha:
        import socket
        from dnslib import DNSRecord,QTYPE
        progress('verifying_final_build_recursive_SafeSearch')
        for address in ('127.0.0.1','::1'):
            for tcp in (False,True):
                for kind in ('A','AAAA'):
                    answer=DNSRecord.parse(DNSRecord.question('www.google.com',kind).send(
                        address,53,tcp=tcp,ipv6=':' in address,timeout=3))
                    assert answer.header.rcode==0
                    assert any(rr.rtype==QTYPE.CNAME and str(rr.rdata)=='forcesafesearch.google.com.' for rr in answer.rr)
                    assert any(rr.rtype==QTYPE.reverse[kind] for rr in answer.rr)
        assert socket.getaddrinfo('www.google.com',443)
        client,_=parent_client()
        device=json.loads((LAB/'checkpoint.json').read_text())['device']
        measure_latency(report,client,device)
        report['lock_ack_seconds']=command(client,device,'LOCK_SESSION')
        assert status().get('locked') is True and report['lock_ack_seconds']<5
        command(client,device,'CLEAR_MANUAL_LOCK')
        progress('unlock_Child_to_continue')
        wait(lambda:not status().get('locked',True),600,'Unlock after final-build native lock')
        report['final_build_recursive_safesearch_and_windows_stub']=True
        report['final_frozen_executable_sha256']=sha
    # Enumerating then filtering makes absence an expected no-op, including
    # when a completed checkpoint is resumed after interrupted task cleanup.
    powershell("Get-ScheduledTask | Where-Object TaskName -in @('OGK-TV2-LabUpdate','OGK-TV2-Acceptance') | Unregister-ScheduledTask -Confirm:$false")
    report['passed']=True
    for key in ('error','last_status','service_tail'):
        report.pop(key,None)
    REPORT.write_text(json.dumps(report,indent=2),encoding='utf-8')
    progress('completed',passed=True)


def main():
    if identity(os.getpid())[:2]!=('S-1-5-18',0):
        raise PermissionError('Run this disposable VM harness as LocalSystem')
    import win32security,win32api
    token=win32security.OpenProcessToken(win32api.GetCurrentProcess(),0x28)
    try:
        win32security.AdjustTokenPrivileges(token,False,[(win32security.LookupPrivilegeValue(None,name),2)
            for name in ('SeTcbPrivilege','SeAssignPrimaryTokenPrivilege','SeIncreaseQuotaPrivilege','SeSystemtimePrivilege')])
    finally:
        token.Close()
    report=json.loads(REPORT.read_text()) if REPORT.exists() else {'started_at':datetime.now(timezone.utc).isoformat(),'passed':False}
    report.pop('error',None)
    try:
        # An ambiguous refresh always requires a new parent-issued code.
        # A server DB snapshot cannot prove that no request is in flight.
        from agent.sync.credentials import CredentialVault
        vault=CredentialVault(STATE/'credentials.dpapi')
        client,private=parent_client()
        if vault.pending.exists():
            import win32serviceutil,win32service
            previous=vault.load().device_id
            win32serviceutil.StopService('OpenGuardKidsB05')
            win32serviceutil.WaitForServiceStatus('OpenGuardKidsB05',win32service.SERVICE_STOPPED,180)
            preserved={}
            for name,table in (('usage.sqlite','usage'),('events.sqlite','events'),('requests.sqlite','requests')):
                path=STATE/name
                if path.exists():
                    with closing(sqlite3.connect(path)) as db:
                        preserved[name]=(table,db.execute('SELECT * FROM '+table+' ORDER BY rowid').fetchall())
            recovered=enroll(client,private)
            assert recovered==previous,'Reauthorization changed the existing device identity'
            for name,(table,rows) in preserved.items():
                with closing(sqlite3.connect(STATE/name)) as db:
                    assert db.execute('SELECT * FROM '+table+' ORDER BY rowid').fetchall()==rows
            win32serviceutil.StartService('OpenGuardKidsB05')
            report['lab_reenrolled_same_device_after_ambiguous_reply']=True
            report['reenrollment_preserved_local_usage_and_queues']=True
        checkpoint=json.loads((LAB/'checkpoint.json').read_text()) if (LAB/'checkpoint.json').exists() else {}
        if not checkpoint:
            install(report,client,private)
            checkpoint=json.loads((LAB/'checkpoint.json').read_text())
        if checkpoint['phase']=='installed':
            verify(report,client,checkpoint['device'])
        elif checkpoint['phase'] in ('reboot_pending','data_deleted','uninstalled','reinstall_pending'):
            # Recover the old, pre-checkpoint harness only when its completed
            # uninstall is proven by both its report and the absent install.
            phase=checkpoint['phase']
            if (phase=='reboot_pending' and report.get('uninstall_DNS_restored')
                    and report.get('delete_all_data_local_acknowledged') and not ROOT.exists()):
                phase='uninstalled'
                checkpoint_phase(phase,checkpoint['device'])
            finish(report,checkpoint['device'],phase)
        if json.loads((LAB/'checkpoint.json').read_text()).get('phase')=='complete':
            complete(report)
    except Exception:
        report['passed']=False
        report['error']=traceback.format_exc()
        report['last_status']=status()
        log=STATE/'service.log'
        if log.exists():
            report['service_tail']=log.read_text(encoding='utf-8',errors='replace').splitlines()[-60:]
        progress('failed',error=report['error'])
        raise
    finally:
        REPORT.write_text(json.dumps(report,indent=2),encoding='utf-8')


if __name__=='__main__':
    main()
