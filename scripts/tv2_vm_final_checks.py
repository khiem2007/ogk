"""Final native schedule/grace check in the enrolled disposable VM only."""
from __future__ import annotations
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.tv2_vm_acceptance import LAB,ROOT,identity,parent_client,ready,status,wait

PUBLIC=Path(r'C:\lab\tv2-final-progress.json')
REPORT=Path(r'C:\lab\tv2-final-checks.json')


def progress(step,**values):
    PUBLIC.write_text(json.dumps({'step':step,**values}),encoding='utf-8')


def main():
    import winreg
    from zoneinfo import ZoneInfo
    from agent.windows.session_events import query_session_locked
    if identity(os.getpid())[:2]!=('S-1-5-18',0):
        raise PermissionError('Use the LocalSystem task in the disposable VM')
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'HARDWARE\DESCRIPTION\System\BIOS') as key:
        if 'virtualbox' not in winreg.QueryValueEx(key,'SystemProductName')[0].casefold():
            raise RuntimeError('Refusing to alter schedule outside the VirtualBox lab')
    report={'started_at':datetime.now(timezone.utc).isoformat(),'passed':False}
    client=None
    original=None
    device=json.loads((LAB/'checkpoint.json').read_text())['device']
    try:
        initial=ready()
        assert not initial.get('locked',True)
        report['frozen_executable_sha256']=hashlib.sha256((ROOT/'bin/OpenGuardKids.exe').read_bytes()).hexdigest()
        power=subprocess.run(['powercfg.exe','/a'],capture_output=True,timeout=20)
        report['power_capabilities']=power.stdout.decode('cp437',errors='replace')
        report['power_capabilities_exit_code']=power.returncode
        client,_=parent_client()
        response=client.get(f'/api/v1/devices/{device}/policy')
        response.raise_for_status()
        snapshot=response.json()
        original=snapshot['policy']
        (LAB/'before-final-schedule.json').write_text(json.dumps({'device':device,'policy':original}))
        policy=json.loads(json.dumps(original))
        local=datetime.now(timezone.utc).astimezone(ZoneInfo(policy['timezone']))
        policy['schedule']=[{'day_of_week':(local.weekday()+1)%7,'start':'10:00','end':'10:30'}]
        progress('applying_outside_schedule_policy')
        response=client.put(f'/api/v1/devices/{device}/policy',json={'expected_version':snapshot['policy_version'],'policy':policy})
        response.raise_for_status()
        target=response.json()['policy_version']
        wait(lambda:status().get('applied_policy_version')==target,65,'Schedule policy applied')
        value=wait(lambda:(value if (value:=status()).get('reason_code')=='OUTSIDE_SCHEDULE' and value.get('grace_remaining_seconds',0)>0 else None),10,'Outside schedule enters grace')
        observed=time.monotonic()
        remaining=value['grace_remaining_seconds']
        deadline=observed+remaining
        report['initial_grace_remaining_seconds']=remaining
        progress('waiting_for_native_schedule_lock',grace_remaining_seconds=remaining)
        wait(lambda:status().get('locked') is True,remaining+10,'Native lock after schedule grace')
        delay=time.monotonic()-deadline
        report['native_lock_delay_after_observed_grace_seconds']=delay
        assert -1.5<=delay<=5,'Native schedule lock missed its grace deadline'
        assert query_session_locked(initial['session_id']) is True
        used=status()['measured_active_seconds']
        time.sleep(5)
        assert status()['measured_active_seconds']==used
        report['locked_session_does_not_accrue_usage']=True
        report['native_schedule_lock_passed']=True
    except BaseException:
        report['error']=traceback.format_exc()
        raise
    finally:
        if original is not None and client is not None:
            try:
                progress('restoring_original_schedule')
                response=client.get(f'/api/v1/devices/{device}/policy')
                response.raise_for_status()
                version=response.json()['policy_version']
                response=client.put(f'/api/v1/devices/{device}/policy',json={'expected_version':version,'policy':original})
                response.raise_for_status()
                target=response.json()['policy_version']
                wait(lambda:status().get('applied_policy_version')==target,65,'Original schedule restored')
                report['original_policy_restored']=True
            except BaseException:
                report['restore_error']=traceback.format_exc()
                report.setdefault('error',report['restore_error'])
        REPORT.write_text(json.dumps(report,indent=2),encoding='utf-8')
        if report.get('error'):
            progress('failed',error=report['error'])
    if report.get('error'):
        raise RuntimeError('Final checks failed; inspect the recorded report and protected schedule backup')
    progress('unlock_Child_to_finish')
    wait(lambda:not status().get('locked',True),600,'Child unlock after schedule check')
    ready()
    report['passed']=True
    REPORT.write_text(json.dumps(report,indent=2),encoding='utf-8')
    from agent.windows.dns_driver import powershell
    powershell("Get-ScheduledTask | Where-Object TaskName -eq 'OGK-TV2-FinalChecks' | Unregister-ScheduledTask -Confirm:$false")
    progress('completed',passed=True)


if __name__=='__main__':
    main()
