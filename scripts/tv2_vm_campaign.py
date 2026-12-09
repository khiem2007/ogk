"""Fixed lab sequence: stability -> 30 latency samples -> one hour -> native checks.

Runs only from the protected local VM source as SYSTEM. The host watcher
handles only the dedicated VM NIC and the existing benign Child fixture.
"""
from __future__ import annotations
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import sys
import threading
import time
import traceback

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.tv2_vm_acceptance import ROOT,LAB,identity,current_ready,wait,status,parent_client,command

PUBLIC=Path(r'C:\lab\tv2-campaign-progress.json')
REPORT=Path(r'C:\lab\tv2-campaign-acceptance.json')
LATENCY_PROGRESS=Path(r'C:\lab\tv2-campaign-latency-progress.json')


def latency_samples():
    """Measure real policy changes and command ACKs, restore the starting policy."""
    wait(current_ready,300,'Child ready for latency measurement')
    device=json.loads((LAB/'checkpoint.json').read_text())['device']
    client,_=parent_client()
    original=None
    report={'policy_seconds':[],'command_seconds':[]}
    try:
        response=client.get(f'/api/v1/devices/{device}/policy')
        response.raise_for_status()
        original=response.json()['policy']
        for index in range(30):
            snapshot=client.get(f'/api/v1/devices/{device}/policy')
            snapshot.raise_for_status()
            policy=json.loads(json.dumps(original))
            policy['idle_threshold_seconds']=300+index%2
            started=time.monotonic()
            response=client.put(f'/api/v1/devices/{device}/policy',json={
                'expected_version':snapshot.json()['policy_version'],'policy':policy})
            response.raise_for_status()
            version=response.json()['policy_version']
            wait(lambda:status().get('applied_policy_version')==version,65,'Policy applied')
            report['policy_seconds'].append(time.monotonic()-started)
            report['command_seconds'].append(command(client,device,'CLEAR_MANUAL_LOCK'))
            LATENCY_PROGRESS.write_text(json.dumps({'step':'measuring_latency','completed':index+1,'total':30}))
        assert max(report['policy_seconds'])<=60
        assert max(report['command_seconds'])<5
        report['passed']=True
        return report
    finally:
        try:
            if original is not None:
                response=client.get(f'/api/v1/devices/{device}/policy')
                response.raise_for_status()
                response=client.put(f'/api/v1/devices/{device}/policy',json={
                    'expected_version':response.json()['policy_version'],'policy':original})
                response.raise_for_status()
                version=response.json()['policy_version']
                wait(lambda:status().get('applied_policy_version')==version,65,'Original latency policy restored')
        finally:
            client.close()
            (LAB/'campaign-latency.json').write_text(json.dumps(report,indent=2))


def main():
    import winreg
    if identity(os.getpid())[:2]!=('S-1-5-18',0):
        raise PermissionError('Campaign requires LocalSystem Session 0')
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'HARDWARE\DESCRIPTION\System\BIOS') as key:
        if 'virtualbox' not in winreg.QueryValueEx(key,'SystemProductName')[0].casefold():
            raise RuntimeError('Campaign is restricted to the disposable VirtualBox lab')
    report={'started_at':datetime.now(timezone.utc).isoformat(),'passed':False,
        'binary_sha256':hashlib.sha256((ROOT/'bin/OpenGuardKids.exe').read_bytes()).hexdigest()}
    done=threading.Event()
    selected={'phase':'stability','path':Path(r'C:\lab\tv2-stability-progress.json')}
    def mirror():
        previous=None
        while not done.is_set():
            try:
                phase,path=selected['phase'],selected['path']
                values=json.loads(path.read_text(encoding='utf-8-sig'))
                # A phase's completed marker is not the whole campaign's result.
                if values.get('step') in ('completed','failed'):
                    values['step']=phase+'_finishing'
                output=json.dumps({'phase':phase,'network_link':'on',**values})
                if output!=previous:
                    PUBLIC.write_text(output,encoding='utf-8')
                    previous=output
            except (OSError,ValueError):
                pass
            done.wait(.5)
    thread=threading.Thread(target=mirror,daemon=True)
    thread.start()
    try:
        from scripts import tv2_stability_probe,tv2_extended_acceptance,tv2_vm_final_checks
        tv2_stability_probe.main()
        report['stability']=json.loads(Path(r'C:\lab\tv2-stability.json').read_text())
        selected.update(phase='latency',path=LATENCY_PROGRESS)
        LATENCY_PROGRESS.write_text(json.dumps({'step':'starting_latency'}))
        report['latency']=latency_samples()
        selected.update(phase='extended',path=Path(r'C:\lab\tv2-extended-progress.json'))
        selected['path'].write_text(json.dumps({'step':'starting_extended','network_link':'on'}))
        tv2_extended_acceptance.main()
        report['extended']=json.loads(Path(r'C:\lab\tv2-extended-acceptance.json').read_text())
        selected.update(phase='final',path=Path(r'C:\lab\tv2-final-progress.json'))
        selected['path'].write_text(json.dumps({'step':'starting_native_checks'}))
        tv2_vm_final_checks.main()
        report['final']=json.loads(Path(r'C:\lab\tv2-final-checks.json').read_text())
        assert hashlib.sha256((ROOT/'bin/OpenGuardKids.exe').read_bytes()).hexdigest()==report['binary_sha256']
        report['passed']=True
    except BaseException:
        report['failed_phase']=selected['phase']
        report['error']=traceback.format_exc()
    finally:
        done.set()
        thread.join(2)
        REPORT.write_text(json.dumps(report,indent=2),encoding='utf-8')
        PUBLIC.write_text(json.dumps({'step':'completed' if report['passed'] else 'failed',
            'network_link':'on','passed':report['passed'],'error':report.get('error')}),encoding='utf-8')
    if not report['passed']:
        raise RuntimeError('Campaign failed; inspect its phase report')


if __name__=='__main__':
    main()
