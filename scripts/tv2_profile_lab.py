"""Read Python stacks of this lab's three owned processes, without locals."""
import json
from datetime import datetime,timezone
import os
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.tv2_vm_acceptance import ROOT,STATE,identity,status


def main():
    import psutil,win32api,win32security,winreg
    if identity(os.getpid())[:2]!=('S-1-5-18',0):
        raise PermissionError('Use the protected disposable VM task')
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'HARDWARE\DESCRIPTION\System\BIOS') as key:
        if 'virtualbox' not in winreg.QueryValueEx(key,'SystemProductName')[0].casefold():
            raise RuntimeError('This profiler is restricted to the VirtualBox lab')
    token=win32security.OpenProcessToken(win32api.GetCurrentProcess(),0x28)
    try:
        win32security.AdjustTokenPrivileges(token,False,[(win32security.LookupPrivilegeValue(None,'SeDebugPrivilege'),2)])
    finally:
        token.Close()
    executable=Path(__file__).resolve().parents[1]/'runtime/tools/py-spy.exe'
    environment=dict(os.environ)
    environment['PATH']=r'C:\lab\python;'+str(ROOT/'bin/_internal')+';'+str(ROOT/'bin/_internal/PySide6')+';'+environment['PATH']
    child=json.loads((STATE/'config.json').read_text(encoding='utf-8-sig'))['child_sid']
    progress=Path(r'C:\lab\tv2-profile-progress.json')
    log=Path(r'C:\lab\tv2-profile-stacks.log')
    log.write_text('PROFILE '+json.dumps({'started_at':datetime.now(timezone.utc).isoformat(),
        'scope':'Owned lab service/helper/backend; Python frames only, no locals'})+'\n',encoding='utf-8')
    progress.write_text(json.dumps({'starting':True}))
    started=time.monotonic()
    captures=0
    last_capture=-1000
    while time.monotonic()-started<600:
        value=status()
        try:
            status_age=max(0,time.time()-(STATE/'status.json').stat().st_mtime)
        except OSError:
            status_age=None
        stalled=(status_age is None or status_age>=3 or
                 value.get('telemetry_age_ms') is not None and value['telemetry_age_ms']>=2000 or
                 value.get('source')=='missing_helper' and value.get('helper_pid'))
        trigger=(captures==0 or stalled or time.monotonic()-last_capture>=30)
        if trigger and time.monotonic()-last_capture>=5:
            candidates=[]
            for key,expected in (('service_pid','S-1-5-18'),('helper_pid',child)):
                pid=value.get(key)
                if not pid:
                    continue
                try:
                    process=psutil.Process(pid)
                    if Path(process.exe()).resolve()==(ROOT/'bin/OpenGuardKids.exe').resolve() and identity(pid)[0]==expected:
                        candidates.append((key,pid))
                except (OSError,psutil.Error):
                    continue
            for process in psutil.process_iter(['name','cmdline']):
                args=process.info['cmdline'] or []
                if (process.info['name'] or '').casefold()=='python.exe' and len(args)==2 and args[1].casefold()==r'C:\lab\tv2-source\scripts\tv2_lab_backend.py'.casefold():
                    candidates.append(('lab_backend',process.pid))
            with log.open('a',encoding='utf-8') as output:
                output.write('\nSTATUS '+json.dumps({'elapsed':time.monotonic()-started,
                    'observed_at':datetime.now(timezone.utc).isoformat(),
                    'status_snapshot_age_seconds':status_age,**value})+'\n')
                for role,pid in candidates:
                    dump_started=time.monotonic()
                    result=subprocess.run([str(executable),'dump','--pid',str(pid),'--nonblocking'],env=environment,
                        capture_output=True,timeout=20,creationflags=subprocess.CREATE_NO_WINDOW)
                    output.write('\nDUMP '+json.dumps({'role':role,'pid':pid,
                        'elapsed_seconds':time.monotonic()-dump_started,'return_code':result.returncode,
                        'nonblocking':True})+'\n')
                    output.write('\nROLE '+role+'\n'+result.stdout.decode('utf-8',errors='replace')[:32000]+result.stderr.decode('utf-8',errors='replace')[:2000])
            captures+=1
            last_capture=time.monotonic()
        progress.write_text(json.dumps({'elapsed':round(time.monotonic()-started),'captures':captures,
            'status_snapshot_age_seconds':status_age,'telemetry_age_ms':value.get('telemetry_age_ms'),
            'source':value.get('source'),'network':value.get('connectivity')}))
        if captures>=40:
            break
        time.sleep(2)
    progress.write_text(json.dumps({'completed':True,'captures':captures}))


if __name__=='__main__':
    try:
        main()
    except BaseException:
        import traceback
        Path(r'C:\lab\tv2-profile-errors.log').write_text(traceback.format_exc())
        raise
