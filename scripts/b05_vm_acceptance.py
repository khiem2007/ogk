"""LocalSystem acceptance runner for the disposable B05 VM; no host changes."""
from __future__ import annotations
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import traceback

ROOT=Path(os.environ['ProgramFiles'])/'OpenGuardKidsB05'
STATE=Path(os.environ['ProgramData'])/'OpenGuardKidsB05'
sys.path.insert(0,str(ROOT))

from agent.windows.pipe import identity
from agent.windows.process_rules import sha256_file


def spawn(session,args):
    import win32ts,win32profile,win32process,win32con
    token=win32ts.WTSQueryUserToken(session)
    try:
        env=win32profile.CreateEnvironmentBlock(token,False)
        startup=win32process.STARTUPINFO()
        startup.lpDesktop='winsta0\\default'
        handle,thread,pid,_=win32process.CreateProcessAsUser(token,str(args[0]),subprocess.list2cmdline([str(a) for a in args]),
            None,None,False,win32con.CREATE_UNICODE_ENVIRONMENT|win32con.CREATE_NO_WINDOW,env,str(ROOT),startup)
        thread.Close()
        return handle,pid
    finally:
        token.Close()


def status():
    try:
        return json.loads((STATE/'status.json').read_text())
    except (FileNotFoundError,json.JSONDecodeError):
        return {}


def wait_ready(seconds=600):
    import win32service
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        value=status()
        Path(r'C:\lab\b05-progress.json').write_text(json.dumps(value),encoding='utf-8')
        if value.get('connectivity')=='online' and value.get('helper_pid'):
            manager=win32service.OpenSCManager(None,None,win32service.SC_MANAGER_CONNECT)
            service=win32service.OpenService(manager,'OpenGuardKidsB05',win32service.SERVICE_QUERY_STATUS)
            try:
                if value.get('service_pid')==win32service.QueryServiceStatusEx(service)['ProcessId']:
                    return value
            finally:
                win32service.CloseServiceHandle(service)
                win32service.CloseServiceHandle(manager)
        time.sleep(1)
    raise RuntimeError('No live visible Child helper: '+json.dumps(status()))


def main(report):
    import win32serviceutil,win32service,win32event,win32api,win32ts
    if identity(os.getpid())[:2]!=('S-1-5-18',0):
        raise PermissionError('Run this disposable VM test as LocalSystem')
    config_path=STATE/'config.json'
    original=config_path.read_bytes()
    demo=Path(r'C:\lab\ogk-renamed-demo.exe')
    shutil.copy2(Path(os.environ['SystemRoot'])/'System32/ping.exe',demo)
    config=json.loads(original.decode('utf-8-sig'))
    config['app_rules']=[{'rule_id':'b05-lab-hash','executable_name':'different-name.exe','executable_sha256':sha256_file(demo)}]
    children=[]
    try:
        config_path.write_text(json.dumps(config),encoding='utf-8')
        win32serviceutil.RestartService('OpenGuardKidsB05',waitSeconds=30)
        initial=wait_ready()
        report['initial_status']=initial
        session=initial['session_id']
        report['helper_identity']=identity(initial['helper_pid'])[:2]
        manager=win32service.OpenSCManager(None,None,win32service.SC_MANAGER_CONNECT)
        service=win32service.OpenService(manager,'OpenGuardKidsB05',win32service.SERVICE_QUERY_STATUS)
        try:
            process_id=win32service.QueryServiceStatusEx(service)['ProcessId']
            report['service_identity']=identity(process_id)[:2]
        finally:
            win32service.CloseServiceHandle(service)
            win32service.CloseServiceHandle(manager)
        handle,pid=spawn(session,[demo,'-t','127.0.0.1'])
        children.append(handle)
        assert win32event.WaitForSingleObject(handle,15000)==0,'Child demo was not blocked'
        report['renamed_child_hash_blocked']=True
        parent=next(s['SessionId'] for s in win32ts.WTSEnumerateSessions(0,1,0)
            if s['SessionId']>0 and s['SessionId']!=session and win32ts.WTSQuerySessionInformation(0,s['SessionId'],5))
        parent_process,parent_pid=spawn(parent,[demo,'-t','127.0.0.1'])
        children.append(parent_process)
        assert win32event.WaitForSingleObject(parent_process,4000)==258,'Parent demo was affected'
        report['parent_demo_preserved']=True
        report['parent_session']=parent
        system_demo,system_pid=spawn(session,[Path(os.environ['SystemRoot'])/'System32/ping.exe','-t','127.0.0.1'])
        children.append(system_demo)
        assert win32event.WaitForSingleObject(system_demo,4000)==258,'Windows-directory process was affected'
        report['windows_process_preserved']=True
        for _ in range(8):
            transient,_=spawn(session,[Path(os.environ['SystemRoot'])/'System32/cmd.exe','/c','exit'])
            win32event.WaitForSingleObject(transient,5000)
            transient.Close()
        time.sleep(2)
        assert status().get('service_pid')==initial['service_pid'],'Service failed during process churn'
        report['process_exit_races_survived']=True
        before=wait_ready()['helper_pid']
        helper=win32api.OpenProcess(1,False,before)
        try:
            win32api.TerminateProcess(helper,1)
        finally:
            helper.Close()
        missing=False
        deadline=time.monotonic()+60
        while time.monotonic()<deadline:
            current=status()
            missing|=current.get('connectivity')=='degraded'
            if current.get('connectivity')=='online' and current.get('helper_pid') not in (0,before):
                report['helper_restarted']=True
                break
            time.sleep(.3)
        assert report.get('helper_restarted'),'Helper recovery did not complete'
        report['degraded_observed']=missing
        assert missing,'Missing helper was not reported as degraded'
        report['final_status']=status()
        report['passed']=True
    finally:
        for handle in children:
            if win32event.WaitForSingleObject(handle,0)==258:
                win32api.TerminateProcess(handle,0)
                win32event.WaitForSingleObject(handle,5000)
            handle.Close()
        config_path.write_bytes(original)
        win32serviceutil.RestartService('OpenGuardKidsB05',waitSeconds=30)
        demo.unlink(missing_ok=True)


if __name__=='__main__':
    report={'started_at':datetime.now(timezone.utc).isoformat()}
    try:
        main(report)
    except Exception:
        report['error']=traceback.format_exc()
        report['passed']=False
        report['service_log']=(STATE/'service.log').read_text(encoding='utf-8')[-10000:]
    finally:
        Path(r'C:\lab\b05-acceptance.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
        if report.get('passed'):
            # Lab-only privileged tasks are removed after a successful run.
            import win32com.client
            scheduler=win32com.client.Dispatch('Schedule.Service')
            scheduler.Connect()
            folder=scheduler.GetFolder('\\')
            for name in ('OGK-B05-Acceptance','OGK-B05-LabUpdate'):
                try:
                    folder.DeleteTask(name,0)
                except Exception:
                    pass
