"""B05 supervisor: LocalSystem owns rules; child helper supplies observations."""
from __future__ import annotations
from collections import deque,OrderedDict
from dataclasses import asdict,replace
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import subprocess
import sys
import time
import os
import queue

from agent.core.clock import SystemClock
from agent.core.counter import Sample, UsageCounter
from agent.windows.broker import Broker
from agent.windows.pipe import PipeServer, identity
from agent.windows.process_rules import AppBlockRule, ProcessIdentity, ProcessHashCache, matching_rule
from agent.windows.process_executor import WindowsProcessExecutor
from agent.windows.diagnostics import timed
from agent.windows import wts

TRAY_UNAVAILABLE_EXIT_CODE = 78


class RestartBudget:
    def __init__(self):
        self.attempts=deque()
        self.next_at=0.0

    def permit(self,now):
        while self.attempts and self.attempts[0]<now-300:
            self.attempts.popleft()
        if now<self.next_at or len(self.attempts)>=5:
            return False
        self.attempts.append(now)
        self.next_at=now+min(60,2**len(self.attempts))
        return True


def child_session(child_sid,*,known_session=None,known_active=False):
    import win32ts,win32security,pywintypes
    console=wts.active_console_session()
    # Runtime supplies a pinned, already authenticated live helper. Console
    # identity cannot change without a session change or loss of that process.
    if known_session and (console==known_session or console is None and known_active):
        return known_session
    for session in wts.enumerate_sessions():
        session_id=session['SessionId']
        if session_id<=0 or session['State']!=0:
            continue
        try:
            token=wts.query_user_token(session_id)
        except (OSError,pywintypes.error) as exc:
            if exc.winerror==1008:
                continue
            raise
        try:
            sid=win32security.ConvertSidToStringSid(win32security.GetTokenInformation(token,win32security.TokenUser)[0])
            if sid==child_sid:
                groups=win32security.GetTokenInformation(token,win32security.TokenGroups)
                if any(win32security.ConvertSidToStringSid(group[0])=='S-1-5-32-544' for group in groups):
                    raise PermissionError('Child must be a standard account')
                return session_id
        finally:
            token.Close()
    return None


def launch_helper(session_id,root,*,child_sid,timing_trace=False):
    import win32ts,win32security,win32process,win32profile,win32con
    token=wts.query_user_token(session_id)
    try:
        sid=win32security.ConvertSidToStringSid(win32security.GetTokenInformation(token,win32security.TokenUser)[0])
        if sid!=child_sid or win32security.GetTokenInformation(token,win32security.TokenSessionId)!=session_id:
            raise PermissionError('Helper target changed after session discovery')
        groups=win32security.GetTokenInformation(token,win32security.TokenGroups)
        if any(win32security.ConvertSidToStringSid(group[0])=='S-1-5-32-544' for group in groups):
            raise PermissionError('Helper target must remain a standard child')
        environment=win32profile.CreateEnvironmentBlock(token,False)
        # Do not inherit a parent/service's credentials or Python module paths.
        for key in list(environment):
            if key.upper().startswith(('OGK_','PYTHON')):
                environment.pop(key)
        if timing_trace:
            environment['OGK_TIMING_TRACE']='1'
        startup=win32process.STARTUPINFO()
        startup.lpDesktop='winsta0\\default'
        arguments=[sys.executable,'helper'] if getattr(sys,'frozen',False) else [sys.executable,str(root/'agent/windows/helper.py')]
        command=subprocess.list2cmdline(arguments)
        process,thread,pid,_=win32process.CreateProcessAsUser(token,sys.executable,command,None,None,False,
            win32con.CREATE_UNICODE_ENVIRONMENT|win32con.CREATE_NO_WINDOW,environment,str(root),startup)
        thread.Close()
        return process,pid
    finally:
        token.Close()


def child_cache_directory(profile):
    expected=(profile/'AppData/Local/OpenGuardKidsB05').absolute()
    if expected.resolve()!=expected or not expected.is_relative_to(profile):
        raise ValueError('Refusing a redirected child cache directory')
    return expected


class Runtime:
    def __init__(self,config_path,stop):
        self.config=json.loads(Path(config_path).read_text(encoding='utf-8-sig'))
        if self.config.get('timing_trace'):
            os.environ['OGK_TIMING_TRACE']='1'
        self.root=Path(__file__).resolve().parents[2]
        self.state=Path(config_path).parent
        self.stop=stop
        self.broker=Broker(self.config['child_sid'])
        self.broker.status['service_pid']=os.getpid()
        self.pipe=PipeServer(self.broker)
        self.counter=UsageCounter(self.state/'usage.sqlite',SystemClock(),self.config.get('timezone','Asia/Bangkok'))
        self.rules=tuple(AppBlockRule(**rule) for rule in self.config.get('app_rules',[]))
        self.process_hash_cache=ProcessHashCache()
        self.budget=RestartBudget()
        self.helper=None
        self.helper_pid=0
        self.session=None
        self.started_at=0
        self.processed_sample=None
        self.coordinator=None
        self.dns=None
        self.domain_notices=queue.Queue(maxsize=64)
        self.recent_domain_notices=OrderedDict()
        self.domain_queries=queue.Queue(maxsize=128)
        self.recent_domain_queries=OrderedDict()
        if self.config.get('server'):
            from agent.windows.coordinator import Coordinator
            self.coordinator=Coordinator(self.config,self.state,self.counter,self.broker,self.stop)
            from agent.windows.session_control import WindowsSessionControl
            self.coordinator.session_control=WindowsSessionControl(self.config['child_sid'])
            self.coordinator.delete_hook=self.delete_child_cache
            self.broker.enforcement_wake=self.coordinator.bridge.enforcement_wake

    def domain_blocked(self,domain):
        try:
            self.domain_notices.put_nowait(domain)
        except queue.Full:
            pass  # Notification pressure must never delay a DNS block reply.

    def domain_allowed(self,domain):
        try:
            self.domain_queries.put_nowait(domain)
        except queue.Full:
            pass  # Query telemetry must never delay an allowed DNS reply.

    def dns_filtering_active(self):
        with self.broker.lock:
            return bool(
                self.session is not None and self.session == self.broker.session_id
                and self.broker.fresh() and self.broker.sample['session_active']
                and not self.broker.sample['sleeping']
                # DNS listeners call this on their own threads. The bridge's
                # in-memory flag avoids accessing the service-owned SQLite connection.
                and not (self.coordinator and self.coordinator.bridge.deleted)
            )

    def publish_domain_notices(self):
        for _ in range(16):
            try:
                domain=self.domain_notices.get_nowait()
            except queue.Empty:
                break
            now=time.monotonic()
            with self.broker.lock:
                sample=self.broker.sample
                if not self.broker.fresh() or not sample['session_active'] or sample['locked'] or sample['sleeping']:
                    continue
                previous=self.recent_domain_notices.get(domain)
                if previous is not None and now-previous<60:
                    continue
                self.recent_domain_notices[domain]=now
                self.recent_domain_notices.move_to_end(domain)
                if len(self.recent_domain_notices)>64:
                    self.recent_domain_notices.popitem(last=False)
                self.broker.status.update(last_block_reason='DOMAIN_BLOCKED',rule_owner='Phụ huynh',
                    target=domain,block_sequence=self.broker.status.get('block_sequence',0)+1)
            if self.coordinator is not None:
                self.coordinator.record_domain_block(domain)

    def publish_domain_queries(self):
        from contracts.telemetry import extract_report_domain
        for _ in range(32):
            try:
                domain=self.domain_queries.get_nowait()
            except queue.Empty:
                break
            try:
                subject=extract_report_domain(domain)
            except ValueError:
                continue
            now=time.monotonic()
            with self.broker.lock:
                sample=self.broker.sample
                if not self.broker.fresh() or not sample['session_active'] or sample['locked'] or sample['sleeping']:
                    continue
                # Deduplicate parallel A/AAAA/HTTPS lookups for the same domain in a 5s window.
                previous=self.recent_domain_queries.get(subject)
                if previous is not None and now-previous<5:
                    continue
                self.recent_domain_queries[subject]=now
                self.recent_domain_queries.move_to_end(subject)
                if len(self.recent_domain_queries)>128:
                    self.recent_domain_queries.popitem(last=False)
            if self.coordinator is not None:
                self.coordinator.record_domain_query(subject)

    def delete_child_cache(self):
        import winreg,shutil
        self.close_helper()
        if self.dns is not None:
            self.dns.clear_runtime_state()
        key_path=r'SOFTWARE\Microsoft\Windows NT\CurrentVersion\ProfileList'+'\\'+self.config['child_sid']
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,key_path) as key:
            profile=Path(os.path.expandvars(winreg.QueryValueEx(key,'ProfileImagePath')[0])).resolve()
        target=child_cache_directory(profile)
        if target.exists():
            shutil.rmtree(target)
        self.recent_domain_notices.clear()
        self.recent_domain_queries.clear()
        while not self.domain_notices.empty():
            try:
                self.domain_notices.get_nowait()
            except queue.Empty:
                break
        while not self.domain_queries.empty():
            try:
                self.domain_queries.get_nowait()
            except queue.Empty:
                break
        with self.broker.lock:
            self.broker.status.clear()
            self.broker.status.update(connectivity='offline',source='deleted',authorized=False,
                agent_disabled=True,service_pid=os.getpid())

    def handle_helper_exit(self,exit_code):
        """F5.9 / NT1: If the tray cannot be displayed, fail-stop monitoring and restore DNS."""
        if exit_code!=TRAY_UNAVAILABLE_EXIT_CODE:
            return False
        logging.error('service_stopping_tray_unavailable exit_code=%d',exit_code)
        self.close_helper()
        if self.dns is not None:
            try:
                self.dns.shutdown()
            except Exception:
                logging.exception('dns_shutdown_failed_on_tray_unavailable')
        with self.broker.lock:
            self.broker.status.update(
                connectivity='offline',
                source='tray_unavailable',
                authorized=False,
                agent_disabled=True,
                tray_visible=False,
                locked=False,
                session_active=False,
            )
            snapshot=dict(self.broker.status)
        try:
            (self.state/'status.json').write_text(json.dumps(snapshot),encoding='utf-8')
        except OSError:
            logging.exception('status_write_failed_on_tray_unavailable')
        self.stop.set()
        return True

    def close_helper(self):
        import win32api,win32event,pywintypes
        self.broker.bind(0,0)
        self.process_hash_cache.clear()
        if self.helper is not None:
            if win32event.WaitForSingleObject(self.helper,0)==258:
                try:
                    win32api.TerminateProcess(self.helper,0)
                except pywintypes.error:
                    if win32event.WaitForSingleObject(self.helper,0)==258:
                        raise
                win32event.WaitForSingleObject(self.helper,3000)
            self.helper.Close()
        self.helper=None
        self.helper_pid=0
        self.session=None

    def enforce(self,session):
        with timed('service.enforce', helper_pid=self.helper_pid):
            self._enforce(session)

    def _enforce(self,session):
        import psutil,win32api,win32process,win32ts,pywintypes
        if not self.rules:
            return
        executor=WindowsProcessExecutor(self.config['child_sid'],session,protected_pids=frozenset({self.helper_pid}))
        for process in psutil.process_iter(['pid','name']):
            try:
                if process.pid<=4 or process.pid==self.helper_pid or win32ts.ProcessIdToSessionId(process.pid)!=session:
                    continue
                sid,_,_=identity(process.pid)
                if sid!=self.config['child_sid']:
                    continue
                path=Path(process.exe())
                if path.is_relative_to(Path(__import__('os').environ['SystemRoot'])):
                    continue
                if not any(r.executable_sha256 or r.executable_name.casefold()==process.info['name'].casefold() for r in self.rules):
                    continue
                handle=win32api.OpenProcess(0x1000,False,process.pid)
                try:
                    created=win32process.GetProcessTimes(handle)['CreationTime'].timestamp()
                finally:
                    handle.Close()
                observed=ProcessIdentity(process.pid,session,sid,str(path),None,created)
                if not any(rule.executable_name.casefold()==observed.executable_name for rule in self.rules):
                    observed=replace(observed,executable_sha256=self.process_hash_cache.digest(observed))
                matched=matching_rule(observed,self.rules,child_sid=self.config['child_sid'],
                    child_session_id=session,protected_pids=frozenset({self.helper_pid}))
                if matched is not None and executor.terminate(observed,self.rules):
                    logging.info('app_blocked pid=%d session=%d owner=parent',process.pid,session)
                    if self.coordinator is not None:
                        app_meta=self.coordinator.app(path.name)
                        self.coordinator.record_app_block(matched.rule_id,category=app_meta.get('category') if app_meta else None)
                    with self.broker.lock:
                        self.broker.status.update(reason_code='APP_BLOCKED',last_block_reason='APP_BLOCKED',rule_owner='Phụ huynh',
                            target=path.name,block_sequence=self.broker.status.get('block_sequence',0)+1)
            except (psutil.Error,OSError,pywintypes.error):
                continue

    def run(self):
        import os,win32event,win32api,win32security,pywintypes
        if identity(os.getpid())[:2]!=('S-1-5-18',0):
            raise PermissionError('B05 runtime must run as LocalSystem in Session 0')
        token=win32security.OpenProcessToken(win32api.GetCurrentProcess(),0x28)
        try:
            privileges=[(win32security.LookupPrivilegeValue(None,name),2) for name in (
                'SeTcbPrivilege','SeAssignPrimaryTokenPrivilege','SeIncreaseQuotaPrivilege')]
            win32security.AdjustTokenPrivileges(token,False,privileges)
        finally:
            token.Close()
        self.pipe.start()
        if (self.config.get('dns') or {}).get('enabled'):
            from urllib.parse import urlparse
            from agent.windows.dns_lifecycle import DNSLifecycle
            excluded_ips=[]
            server_url=(self.config.get('server') or {}).get('url')
            if server_url:
                host=urlparse(server_url).hostname
                if host:
                    excluded_ips.append(host)
            self.dns=DNSLifecycle(self.config['dns'],self.state/'dns-backups',
                lambda:self.coordinator.policy if self.coordinator else None,self.domain_blocked,
                filtering_source=self.dns_filtering_active,excluded_ips=excluded_ips,
                on_allow=self.domain_allowed)
            if any((self.state/'dns-backups').glob('*.json')):
                self.dns.recover()
        if self.coordinator:
            self.coordinator.start()
        (self.state/'status.json').write_text(json.dumps(self.broker.status),encoding='utf-8')
        logging.info('service_started session=0')
        try:
            while not self.stop.is_set():
                if self.coordinator:
                    # Urgent work must not wait for the next measurement tick.
                    self.coordinator.bridge.enforcement_wake.wait(1)
                    self.coordinator.bridge.enforcement_wake.clear()
                else:
                    self.stop.wait(1)
                if self.stop.is_set():
                    break
                if self.pipe.error:
                    raise RuntimeError(self.pipe.error)
                if self.dns is not None and self.dns.active and not self.dns.healthy():
                    logging.error('dns_listener_failed_restoring_adapters')
                    self.dns.close()
                if self.coordinator and self.coordinator.effects.deleted:
                    self.close_helper()
                    with self.broker.lock:
                        self.broker.status.update(connectivity='offline',source='deleted',agent_disabled=True)
                    (self.state/'status.json').write_text(json.dumps(self.broker.status),encoding='utf-8')
                    if self.coordinator.bridge.delete_acknowledged:
                        self.stop.set()
                    continue
                alive=self.helper is not None and win32event.WaitForSingleObject(self.helper,0)==258
                if self.helper is not None and not alive:
                    import win32process
                    try:
                        exit_code=win32process.GetExitCodeProcess(self.helper)
                    except pywintypes.error:
                        exit_code=None
                    if self.handle_helper_exit(exit_code):
                        break
                with self.broker.lock:
                    known_active=bool(self.broker.fresh() and self.broker.sample['session_active'])
                with timed('service.session'):
                    session=child_session(self.config['child_sid'],known_session=self.session if alive else None,known_active=known_active)
                with self.broker.lock:
                    fresh=self.broker.fresh()
                stalled=alive and time.monotonic()-self.started_at>60 and not fresh
                if self.session!=session or not alive or stalled:
                    logging.info('helper_replacing pid=%d alive=%s stale=%s age_ms=%.0f',
                        self.helper_pid,alive,stalled,max(0,time.monotonic()-self.broker.received_at)*1000)
                    self.close_helper()
                    if session is not None and self.budget.permit(time.monotonic()):
                        try:
                            self.helper,self.helper_pid=launch_helper(session,self.root,child_sid=self.config['child_sid'],timing_trace=bool(self.config.get('timing_trace')))
                            self.session=session
                            self.started_at=time.monotonic()
                            self.broker.bind(session,self.helper_pid)
                            logging.info('helper_started pid=%d session=%d',self.helper_pid,session)
                        except (OSError,pywintypes.error):
                            logging.exception('helper_launch_failed')
                with self.broker.lock:
                    fresh=self.broker.fresh() and self.session==session
                    sample=self.broker.sample if fresh else None
                    self.broker.status.update(connectivity='online' if fresh else 'degraded',
                        source='measured' if fresh else 'missing_helper',session_id=session,
                        helper_pid=self.helper_pid,service_session_id=0,
                        locked=bool(sample is None or sample['locked']),session_active=bool(sample and sample['session_active']),
                        telemetry_age_ms=round((time.monotonic()-self.broker.received_at)*1000) if self.broker.sample else None)
                    snapshot=dict(self.broker.status)
                if self.coordinator:
                    try:
                        self.coordinator.ingest_policy()
                    except (ValueError,KeyError,TypeError):
                        logging.warning('policy_or_grant_apply_rejected')
                    if self.coordinator.policy:
                        self.rules=self.coordinator.rules()
                    if self.dns is not None and self.coordinator.policy:
                        version=self.coordinator.policy['policy_version']
                        self.dns.start_async()
                        if self.dns.active:
                            self.dns.refresh_policy(version)
                        with self.coordinator.bridge.lock:
                            self.coordinator.bridge.applied_version=self.dns.policy_version if self.dns.active else 0
                key=(self.helper_pid,sample['monotonic_ms']) if sample else None
                measured=sample if key is not None and key!=self.processed_sample else None
                self.processed_sample=key
                previous=self.counter._previous_wall
                mapped=self.coordinator.app(measured.get('foreground_executable')) if self.coordinator and measured else None
                # A healthy helper may publish slightly slower than this loop.
                # Re-reading its current sample is neither new measured usage
                # nor a telemetry gap. Break continuity only when it is stale.
                credited=0
                if measured is not None or not fresh:
                    with timed('service.counter', helper_pid=self.helper_pid, sample_age_ms=round((time.monotonic()-self.broker.received_at)*1000) if sample else -1):
                        credited=self.counter.observe(Sample(bool(measured and measured['session_active']),bool(measured and not measured['locked']),
                            bool(measured and not measured['sleeping']),measured['idle_seconds'] if measured else 0,bool(measured),
                            mapped['app_id'] if mapped else (measured.get('foreground_executable') if measured else None)))
                if self.coordinator:
                    self.coordinator.observe_health(fresh)
                    self.coordinator.usage_event(previous,self.clock_utc(),credited,measured)
                    self.coordinator.commands(sample,session,self.helper_pid)
                    self.coordinator.decision(sample,session=session)
                    with self.coordinator.bridge.lock:
                        self.coordinator.bridge.health={'helper':'online' if fresh else 'degraded',
                            'dns':'online' if self.dns and self.dns.active else 'disabled',
                            'clock':'degraded' if self.counter.clock_rollback_detected or self.coordinator.bridge.time_guard.suspect else 'online'}
                        network=self.coordinator.bridge.network
                    with self.broker.lock:
                        self.broker.status['connectivity']=network if fresh else 'degraded'
                        self.broker.status['applied_policy_version']=self.coordinator.bridge.applied_version
                        self.broker.status['dns_active']=bool(self.dns and self.dns.active)
                        snapshot=dict(self.broker.status)
                day=datetime.now(timezone.utc).astimezone(self.counter.zone).date().isoformat()
                snapshot['measured_active_seconds']=self.counter.seconds(day)
                with self.broker.lock:
                    self.broker.status['measured_active_seconds']=snapshot['measured_active_seconds']
                (self.state/'status.json').write_text(json.dumps(snapshot),encoding='utf-8')
                if fresh and sample['session_active'] and not sample['locked'] and not (self.coordinator and self.coordinator.effects.deleted):
                    self.enforce(session)
                self.publish_domain_notices()
                self.publish_domain_queries()
        finally:
            self.close_helper()
            self.pipe.close()
            if self.dns is not None:
                self.dns.shutdown()
            if self.coordinator:
                self.coordinator.close()
            self.counter.close()
            logging.info('service_stopped')

    @staticmethod
    def clock_utc():
        return datetime.now(timezone.utc)
