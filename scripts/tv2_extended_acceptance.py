"""Long-running measurements for the dedicated VirtualBox Windows lab only.

Run as SYSTEM through setup_tv2_vm_lab.ps1 -ExtendedOnly, with the matching
host watcher. Uses only the existing benign fixture and safe DNS names.
"""
from __future__ import annotations
from contextlib import closing
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
import sys
import time
import traceback
import hashlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.tv2_vm_acceptance import STATE, LAB, DEMO, ROOT, identity, current_ready, status, wait
from agent.windows.dns_driver import powershell

PUBLIC=Path(r'C:\lab\tv2-extended-progress.json')
REPORT=Path(r'C:\lab\tv2-extended-acceptance.json')
link='on'


def progress(step, **values):
    PUBLIC.write_text(json.dumps({'step':step,'network_link':link,**values}),encoding='utf-8')


def dns_samples(address):
    from dnslib import DNSRecord
    samples=[]
    for _ in range(30):
        start=time.perf_counter()
        answer=DNSRecord.parse(DNSRecord.question('www.google.com').send(address,53,timeout=3))
        assert answer.header.rcode==0 and answer.rr
        samples.append((time.perf_counter()-start)*1000)
    return samples


def resources(loaded=False):
    import psutil
    from concurrent.futures import ThreadPoolExecutor
    from dnslib import DNSRecord
    value=wait(current_ready,180,'Fresh running service and Child helper')
    processes=[psutil.Process(value[key]) for key in ('service_pid','helper_pid')]
    result=[]
    pool=ThreadPoolExecutor(max_workers=4)
    def query(_):
        return DNSRecord.question('www.google.com').send('127.0.0.1',53,timeout=3)
    try:
        for index in range(30):
            before=sum(sum(process.cpu_times()[:2]) for process in processes)
            start=time.perf_counter()
            jobs=[pool.submit(query,i) for i in range(40)] if loaded else []
            time.sleep(1)
            for job in jobs: job.result()
            elapsed=time.perf_counter()-start
            after=sum(sum(process.cpu_times()[:2]) for process in processes)
            result.append({'duration_seconds':elapsed,'cpu_percent_one_core':100*(after-before)/elapsed,
                'rss_bytes':sum(process.memory_info().rss for process in processes)})
            progress('resource_samples_loaded' if loaded else 'resource_samples_idle',completed=index+1,total=30)
    finally:
        pool.shutdown(wait=True)
    return result


def confirmed_hash_block():
    sequence=status().get('block_sequence',0)
    progress('launch_demo_as_child',sequence=sequence,executable=str(DEMO))
    wait(lambda:status().get('block_sequence',0)>sequence and status().get('target')==DEMO.name,
         120,'New native hash enforcement event')


def pending_event_ids():
    with closing(sqlite3.connect(STATE/'events.sqlite')) as db:
        return {row[0] for row in db.execute('SELECT event_id FROM events')}


def warm_up(report):
    """Keep cold-start/helper recovery outside the timed sample population."""
    started=time.monotonic()
    stable_since=None
    previous=None
    changes=[]
    while time.monotonic()-started<360:
        value=current_ready()
        pair=(value['service_pid'],value['helper_pid']) if value else None
        if pair!=previous:
            changes.append({'elapsed_seconds':time.monotonic()-started,'processes':pair})
            previous=pair
            stable_since=time.monotonic() if pair else None
        if stable_since is not None and time.monotonic()-stable_since>=120:
            report['warmup']={'elapsed_seconds':time.monotonic()-started,'process_changes':changes,
                'condition':'Same service/helper and continuously ready for 120 seconds before resource sampling'}
            return
        progress('warming_up_after_baseline',stable_seconds=round(time.monotonic()-stable_since) if stable_since else 0)
        time.sleep(2)
    raise TimeoutError('No stable 120-second service/helper window after baseline')


def verify_uploaded_once(event_ids):
    assert event_ids,'The API outage must produce a measurable event backlog'
    wait(lambda:not (event_ids & pending_event_ids()),180,'Offline event backlog acknowledged')
    counts={}
    ids=sorted(event_ids)
    with closing(sqlite3.connect((LAB/'server.db').as_uri()+'?mode=ro',uri=True)) as db:
        for offset in range(0,len(ids),100):
            batch=ids[offset:offset+100]
            placeholders=','.join('?' for _ in batch)
            for table in ('usage_intervals','device_events'):
                for event_id,count in db.execute('SELECT event_id,COUNT(*) FROM '+table+
                        ' WHERE event_id IN ('+placeholders+') GROUP BY event_id',batch):
                    counts[event_id]=counts.get(event_id,0)+count
    assert set(counts)==event_ids and all(count==1 for count in counts.values())
    return len(event_ids)


def main():
    global link
    import winreg,win32serviceutil,win32service,win32ts,psutil
    from agent.windows.session_events import query_session_locked
    from dnslib import DNSRecord
    if identity(os.getpid())[:2]!=('S-1-5-18',0):
        raise PermissionError('This disposable VM harness requires LocalSystem Session 0')
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'HARDWARE\DESCRIPTION\System\BIOS') as key:
        if 'virtualbox' not in winreg.QueryValueEx(key,'SystemProductName')[0].casefold():
            raise RuntimeError('Refusing extended fault injection outside VirtualBox')
    report={'started_at':datetime.now(timezone.utc).isoformat(),'passed':False}
    report['frozen_executable_sha256']=hashlib.sha256((ROOT/'bin/OpenGuardKids.exe').read_bytes()).hexdigest()
    report['windows_version']=str(sys.getwindowsversion())
    report['logical_cpu_count']=psutil.cpu_count()
    report['physical_memory_bytes']=psutil.virtual_memory().total
    backend_stopped=False
    try:
        wait(current_ready,180,'Online lab service before measurements')
        progress('baseline_without_agent')
        win32serviceutil.StopService('OpenGuardKidsB05')
        win32serviceutil.WaitForServiceStatus('OpenGuardKidsB05',win32service.SERVICE_STOPPED,180)
        report['dns_direct_upstream_ms']=dns_samples('10.0.2.3')
        report['machine_cpu_without_agent']=[psutil.cpu_percent(interval=1) for _ in range(30)]
        win32serviceutil.StartService('OpenGuardKidsB05')
        wait(current_ready,600,'Service restarts after baseline')
        warm_up(report)
        report['dns_proxy_warm_ms']=dns_samples('127.0.0.1')
        report['machine_cpu_with_agent']=[psutil.cpu_percent(interval=1) for _ in range(30)]
        report['idle_resources']=resources()
        report['loaded_resources']=resources(loaded=True)
        REPORT.write_text(json.dumps(report,indent=2),encoding='utf-8')
        start_status=wait(current_ready,180,'Stable helper for one-hour usage measurement')
        # The lab policy timezone is fixed to Asia/Bangkok, independently of
        # the guest display/timezone configuration.
        from zoneinfo import ZoneInfo
        day=datetime.now(timezone.utc).astimezone(ZoneInfo('Asia/Bangkok')).date().isoformat()
        def usage():
            with closing(sqlite3.connect(STATE/'usage.sqlite')) as db:
                # Sum machine rows across dates so an hour spanning midnight
                # is still compared with its complete monotonic duration.
                return db.execute("SELECT COALESCE(SUM(seconds),0) FROM usage WHERE app_id=''").fetchone()[0]
        before=usage()
        start=time.monotonic()
        service_pid,helper_pid=start_status['service_pid'],start_status['helper_pid']
        session_id=start_status['session_id']
        child_sid=identity(helper_pid)[0]
        process_changes=[]
        degraded_at=None
        degraded_seconds=0.0
        link='off'
        progress('disconnecting_lab_network')
        from uuid import UUID
        guid=str(UUID(json.loads((STATE/'config.json').read_text(encoding='utf-8-sig'))['dns']['adapter_guids'][0]))
        def adapter_status():
            return powershell("(Get-NetAdapter | Where-Object { ([Guid]$_.InterfaceGuid).ToString() -eq '"+guid+"' }).Status").strip()
        wait(lambda:adapter_status() in ('Disconnected','Down'),
             60,'Host watcher disconnects the dedicated VM NIC')
        disconnected_at=time.monotonic()
        confirmed_hash_block()
        reply=DNSRecord.parse(DNSRecord.question('blocked.example.test').send('127.0.0.1',53,timeout=3))
        assert reply.header.rcode==3
        report['network_disconnected_cached_domain_and_hash_enforced']=True
        # The backend is deliberately local. NIC loss tests upstream/network
        # failure; the distinct following phase tests actual API unavailability.
        report['network_loss_backend_is_loopback']=True
        server_down_at=None
        reconnected=False
        while time.monotonic()-start<3600:
            now=time.monotonic()
            value=wait(lambda:(value if (value:=status()).get('service_pid') else None),
                       2,'Complete service status sample')
            # A supervised replacement is an observation, not an excuse to
            # discard its lost seconds. Count the whole active hour and apply
            # the original +/-30-second accuracy threshold at the end.
            pair=(value.get('service_pid'),value.get('helper_pid'))
            if pair!=(service_pid,helper_pid):
                if pair[0]:
                    assert identity(pair[0])[:2]==('S-1-5-18',0)
                if pair[1]:
                    assert identity(pair[1])[:2]==(child_sid,session_id)
                process_changes.append({'elapsed_seconds':now-start,'service_pid':pair[0],'helper_pid':pair[1]})
                service_pid,helper_pid=pair
            assert win32ts.WTSQuerySessionInformation(0,session_id,win32ts.WTSConnectState)==0
            assert query_session_locked(session_id) is False,'Measurement invalid: native Child session locked or unknown'
            # The service deliberately reports locked=True when telemetry is
            # missing. Use WTS above to distinguish that sentinel from a real
            # user lock, while retaining the missing telemetry as lost usage.
            if value.get('source')!='measured' and degraded_at is None:
                degraded_at=now
            elif value.get('source')=='measured' and degraded_at is not None:
                degraded_seconds+=now-degraded_at
                degraded_at=None
            assert time.time()-(STATE/'status.json').stat().st_mtime<10,'Missing service telemetry'
            if link=='off' and now-disconnected_at>=600:
                report['network_disconnected_seconds']=now-disconnected_at
                link='on'
                restoring_at=time.monotonic()
                progress('restoring_lab_network')
                wait(lambda:adapter_status()=='Up',
                     60,'Host watcher restores VM NIC')
                def upstream_ready():
                    try:
                        return bool(DNSRecord.parse(DNSRecord.question('www.google.com').send('10.0.2.3',53,timeout=3)).rr)
                    except (OSError,ValueError):
                        return False
                wait(upstream_ready,30,'Upstream DNS restored')
                report['network_restore_seconds']=time.monotonic()-restoring_at
                powershell('Stop-ScheduledTask OGK-TV2-LabBackend')
                backend_stopped=True
                wait(lambda:status().get('connectivity')=='offline',45,'Agent reports API unavailable')
                server_down_at=time.monotonic()
                confirmed_hash_block()
            if backend_stopped and now-server_down_at>=600:
                report['server_down_seconds']=now-server_down_at
                offline_events=pending_event_ids()
                report['offline_event_backlog_count']=len(offline_events)
                restarting_at=time.monotonic()
                powershell('Start-ScheduledTask OGK-TV2-LabBackend')
                backend_stopped=False
                wait(current_ready,180,'Reconnect after ten minutes API outage')
                report['api_reconnect_seconds']=time.monotonic()-restarting_at
                report['offline_events_uploaded_exactly_once']=verify_uploaded_once(offline_events)
                reconnected=True
            report['usage_measurement']={'elapsed_seconds':time.monotonic()-start,'credited_seconds':usage()-before,
                'process_changes':list(process_changes),
                'observed_degraded_seconds':degraded_seconds+(now-degraded_at if degraded_at is not None else 0),
                'expected_activity':'Host watcher sends one Shift press/release every 30 seconds in the visible Child desktop'}
            REPORT.write_text(json.dumps(report,indent=2),encoding='utf-8')
            progress('measuring_one_hour_usage',elapsed_seconds=round(time.monotonic()-start),
                     total_seconds=3600,api_offline=backend_stopped)
            time.sleep(2)
        elapsed=time.monotonic()-start
        credited=usage()-before
        report['usage_measurement'].update(elapsed_seconds=elapsed,credited_seconds=credited,error_seconds=credited-elapsed)
        report['usage_measurement']['start_local_date']=day
        report['usage_measurement']['end_local_date']=datetime.now(timezone.utc).astimezone(ZoneInfo('Asia/Bangkok')).date().isoformat()
        assert elapsed>=3600 and abs(credited-elapsed)<=30
        assert reconnected and report['network_disconnected_seconds']>=600 and report['server_down_seconds']>=600
        report['passed']=True
        REPORT.write_text(json.dumps(report,indent=2),encoding='utf-8')
        progress('completed',passed=True)
    except BaseException:
        report['error']=traceback.format_exc()
        report['last_status']=status()
        log=STATE/'service.log'
        if log.exists():
            report['service_tail']=log.read_text(encoding='utf-8',errors='replace').splitlines()[-60:]
        REPORT.write_text(json.dumps(report,indent=2),encoding='utf-8')
        progress('failed',error=report['error'])
        raise
    finally:
        if backend_stopped:
            powershell('Start-ScheduledTask OGK-TV2-LabBackend')
        if win32serviceutil.QueryServiceStatus('OpenGuardKidsB05')[1]==win32service.SERVICE_STOPPED:
            win32serviceutil.StartService('OpenGuardKidsB05')
        REPORT.write_text(json.dumps(report,indent=2),encoding='utf-8')
        if report['passed']:
            powershell('Unregister-ScheduledTask OGK-TV2-ExtendedAcceptance -Confirm:$false')


if __name__=='__main__':
    main()
