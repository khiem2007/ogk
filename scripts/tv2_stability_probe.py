"""Five-minute timing probe of the dedicated VM's installed agent, no fault injection.

Run through setup_tv2_vm_lab.ps1 -StabilityOnly. Never exports configuration,
credentials, IPC bodies, foreground names, query names, or Python locals.
"""
from __future__ import annotations
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import re
import statistics
import sys
import time
import traceback

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.tv2_vm_acceptance import STATE,ROOT,identity,current_ready,status,wait
from scripts.tv2_trace_logs import log_position,read_rotated_trace

PUBLIC=Path(r'C:\lab\tv2-stability-progress.json')
REPORT=Path(r'C:\lab\tv2-stability.json')
TIMING=re.compile(r'timing stage=([a-z.]+) pid=(\d+) thread=([^ ]+) elapsed_ms=([\d.]+)')


def progress(step,**fields):
    PUBLIC.write_text(json.dumps({'step':step,**fields}),encoding='utf-8')


def main():
    import winreg,win32serviceutil,win32service,psutil
    if identity(os.getpid())[:2]!=('S-1-5-18',0):
        raise PermissionError('Use the protected disposable VM task')
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'HARDWARE\DESCRIPTION\System\BIOS') as key:
        if 'virtualbox' not in winreg.QueryValueEx(key,'SystemProductName')[0].casefold():
            raise RuntimeError('Timing configuration is restricted to the VirtualBox lab')
    config_path=STATE/'config.json'
    original=config_path.read_bytes()
    config=json.loads(original.decode('utf-8-sig'))
    report={'started_at':datetime.now(timezone.utc).isoformat(),'passed':False,
        'binary_sha256':hashlib.sha256((ROOT/'bin/OpenGuardKids.exe').read_bytes()).hexdigest(),
        'duration_required_seconds':300,'samples':[],'timings':{},'network_errors':{}}
    logs={}
    helper_path=None
    try:
        win32serviceutil.StopService('OpenGuardKidsB05')
        win32serviceutil.WaitForServiceStatus('OpenGuardKidsB05',win32service.SERVICE_STOPPED,180)
        progress('reauthorizing_existing_lab_device')
        from scripts.tv2_lab_preflight import prepare_existing_device
        report['preflight']=prepare_existing_device()
        config['timing_trace']=True
        config_path.write_text(json.dumps(config),encoding='utf-8')
        logs[STATE/'service.log']=log_position(STATE/'service.log')
        win32serviceutil.StartService('OpenGuardKidsB05')
        progress('waiting_for_Child')
        initial=wait(current_ready,300,'Signed-in Child, verified policy, network and DNS ready')
        # Resolve only this configured child profile; never inspect another user.
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'SOFTWARE\Microsoft\Windows NT\CurrentVersion\ProfileList'+'\\'+config['child_sid']) as key:
            profile=Path(os.path.expandvars(winreg.QueryValueEx(key,'ProfileImagePath')[0]))
        helper_path=profile/'AppData/Local/OpenGuardKidsB05/helper.log'
        logs[helper_path]=log_position(helper_path)
        pair=(initial['service_pid'],initial['helper_pid'])
        report['initial_pids']=pair
        processes=[psutil.Process(pid) for pid in pair]
        cpu_before=sum(sum(p.cpu_times()[:2]) for p in processes)
        start=time.monotonic()
        report['measurement_started_at']=datetime.now(timezone.utc).isoformat()
        max_age=0
        while time.monotonic()-start<300:
            value=status()
            age=value.get('telemetry_age_ms')
            snapshot_age=max(0,(time.time()-(STATE/'status.json').stat().st_mtime)*1000)
            effective_age=age+snapshot_age if age is not None else None
            if effective_age is not None: max_age=max(max_age,effective_age)
            report['max_telemetry_age_ms']=max_age
            row={'elapsed_seconds':time.monotonic()-start,**{key:value.get(key) for key in
                ('service_pid','helper_pid','source','connectivity','telemetry_age_ms','locked','measured_active_seconds')}}
            row['status_snapshot_age_ms']=snapshot_age
            report['samples'].append(row)
            REPORT.write_text(json.dumps(report,indent=2),encoding='utf-8')
            progress('measuring_stability',elapsed_seconds=round(row['elapsed_seconds']),total_seconds=300)
            assert (value.get('service_pid'),value.get('helper_pid'))==pair,'Unexpected service/helper replacement'
            assert value.get('source')=='measured','Telemetry degraded'
            assert value.get('connectivity')=='online','Unexpected API outage'
            assert effective_age is not None and 0<=effective_age<=5000,'Telemetry or its status snapshot exceeded the unchanged 5-second limit'
            time.sleep(1)
        report['elapsed_seconds']=time.monotonic()-start
        report['measurement_ended_at']=datetime.now(timezone.utc).isoformat()
        report['max_telemetry_age_ms']=max_age
        report['cpu_percent_one_core']=100*(sum(sum(p.cpu_times()[:2]) for p in processes)-cpu_before)/report['elapsed_seconds']
        report['passed']=True
    except BaseException:
        report['error']=traceback.format_exc()
    finally:
        values={}
        report['trace_complete']=True
        for path,position in logs.items():
            lines,complete=read_rotated_trace(path,position)
            report['trace_complete']=report['trace_complete'] and complete
            for line in lines:
                match=TIMING.search(line)
                if match:
                    values.setdefault(match[1],[]).append(float(match[4]))
                failure=re.search(r'timing stage=(https\.[a-z]+).*elapsed_ms=([\d.]+) error=([A-Za-z]+).*route=([a-z._]+)',line)
                if failure and failure[3]!='none':
                    report.setdefault('https_failures',[]).append({'stage':failure[1],
                        'elapsed_ms':float(failure[2]),'error':failure[3],'route':failure[4],
                        'local_log_time':line[:23]})
                match=re.search(r'(?:command_sync_failed|sync_failed|ipc_poll_failed) kind=([A-Za-z]+)',line)
                if match:
                    report['network_errors'][match[1]]=report['network_errors'].get(match[1],0)+1
        for stage,samples in values.items():
            report['timings'][stage]={'n':len(samples),'p50_ms':statistics.median(samples),
                'p95_ms':sorted(samples)[__import__('math').ceil(.95*len(samples))-1],'max_ms':max(samples),'samples_ms':samples}
        required={'helper.collect','helper.ipc','service.ipc','service.counter','service.enforce','https.request'}
        report['missing_timing_stages']=sorted(required-set(values))
        if report['missing_timing_stages']:
            report['passed']=False
        if not report['trace_complete']:
            report['passed']=False
        try:
            win32serviceutil.StopService('OpenGuardKidsB05')
            win32serviceutil.WaitForServiceStatus('OpenGuardKidsB05',win32service.SERVICE_STOPPED,180)
            config_path.write_bytes(original)
            win32serviceutil.StartService('OpenGuardKidsB05')
            report['trace_configuration_restored']=True
        except BaseException:
            report['restore_error']=traceback.format_exc()
            report['passed']=False
        REPORT.write_text(json.dumps(report,indent=2),encoding='utf-8')
        progress('completed' if report['passed'] else 'failed',passed=report['passed'])
    if not report['passed']:
        raise RuntimeError('Stability probe failed; inspect public report')


if __name__=='__main__':
    main()
