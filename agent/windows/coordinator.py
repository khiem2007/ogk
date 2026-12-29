"""Main-thread policy, command, request and measured-event integration."""
from __future__ import annotations
from datetime import datetime,timedelta,timezone
import json
from pathlib import Path
import queue
import sqlite3
import threading
import time
from uuid import uuid4,uuid5,NAMESPACE_DNS
from zoneinfo import ZoneInfo
from contracts.telemetry import executable_basename, extract_report_domain, report_domain, validate_activity_subject

from agent.core.clock import SystemClock
from agent.core.engine import evaluate
from agent.core.enforcement import GraceController
from agent.core.policy_adapter import core_policy
from agent.core.models import Decision,ReasonCode
from agent.sync.commands import ExecutionResult,_parse_time
from agent.sync.effects import CommandEffects
from agent.sync.outbox import EventOutbox
from agent.sync.requests import RequestOutbox
from agent.sync.worker import SyncBridge,SyncWorker
from agent.windows.process_rules import AppBlockRule


class Coordinator:
    def __init__(self,config,state,counter,broker,stop):
        self.config,self.state,self.counter,self.broker=config,state,counter,broker
        self.clock=SystemClock()
        self.bridge=SyncBridge()
        self.effects=CommandEffects(state/'effects.sqlite',self.clock,config.get('timezone','Asia/Bangkok'))
        self.bridge.effects_path=state/'effects.sqlite'
        self.bridge.deleted=self.effects.deleted
        self.bridge.delete_acknowledged=self.effects.deleted and not (state/'credentials.dpapi').exists()
        self.worker=SyncWorker(config['server'],state,self.bridge,stop)
        self.grace=GraceController(self.clock)
        self.policy=None
        self.pending_lock=None
        self.pending_lock_started=None
        self.pending_lock_session=None
        self.disconnect_requested=False
        self.session_control=None
        self.policy_lock_started=None
        self.policy_lock_session=None
        self.policy_disconnect_requested=False
        self.boot=str(uuid4())
        self.sequence=0
        self._event_lock=threading.Lock()
        self.events=EventOutbox(state/'events.sqlite')
        self.last_gap=None
        self.last_clock_event=0
        self.delete_hook=None
        self.counter.server_time_guard=self.bridge.time_guard
        self.broker.request_sink=self.submit_request

    def start(self):
        if not self.bridge.delete_acknowledged:
            self.worker.start()

    def submit_request(self,payload):
        with self.bridge.lock:
            if self.bridge.deleted:
                raise PermissionError('Device data has been deleted')
        kind=payload.get('request_type')
        allowed={'time_extension':{'amount_seconds','local_date'},'app_exception':{'app_id','duration_seconds'},'false_positive':{'domain'}}
        if kind not in allowed or set(payload)-allowed[kind]-{'request_id','request_type','reason'}:
            raise ValueError('Invalid request type or fields')
        data={key:payload[key] for key in allowed[kind] if key in payload}
        if kind=='app_exception' and self.policy:
            apps=self.policy['policy'].get('apps',[])
            # The shared Tray accepts an executable name. Resolve its stable
            # local lookup UUID to the actual signed policy app identifier.
            match=next((app for app in apps if data.get('app_id') in
                (app['app_id'],str(uuid5(NAMESPACE_DNS,app['executable_name'].lower())))),None)
            if match is None:
                raise ValueError('Application is not present in the verified policy')
            data['app_id']=match['app_id']
        if kind=='false_positive' and 'domain' in data:
            from agent.dns.domain import normalize_domain
            data['domain']=normalize_domain(data['domain'])
        request={'schema_version':1,'request_id':payload['request_id'],'request_type':kind,
            'created_at':self.clock.now_utc().isoformat(),'reason':payload['reason'],'payload':data}
        # This callback runs on the pipe thread: use its own SQLite connection.
        store=RequestOutbox(self.state/'requests.sqlite')
        try:
            previous=store.connection.execute('SELECT body FROM requests WHERE request_id=?',(request['request_id'],)).fetchone()
            if previous:
                request['created_at']=json.loads(previous[0])['created_at']
            store.enqueue(request)
        finally:
            store.close()
        self.bridge.wake.set()

    def event(self,kind,payload):
        with self._event_lock:
            self.sequence+=1
            seq=self.sequence
        observed=self.bridge.time_guard.estimated_server_time if self.bridge.time_guard.suspect else None
        self.events.enqueue({'schema_version':1,'event_id':str(uuid4()),'boot_id':self.boot,'sequence':seq,
            'observed_at':(observed or self.clock.now_utc()).isoformat(),'event_type':kind,'payload':payload})

    def record_app_block(self,rule_id,category=None):
        if not self.policy or self.bridge.deleted or self.effects.deleted:
            return
        try:
            normalized_id=str(uuid5(NAMESPACE_DNS,f'ogk-app-block:{rule_id}')) if len(str(rule_id))!=36 else str(rule_id)
            from uuid import UUID
            normalized_id=str(UUID(normalized_id))
        except ValueError:
            normalized_id=str(uuid5(NAMESPACE_DNS,f'ogk-app-block:{rule_id}'))
        payload={'rule_id':normalized_id,'reason_code':'APP_BLOCKED','subject_type':'app'}
        if category in {'education','entertainment','games','other'}:
            payload['category']=category
        self.event('app.blocked',payload)

    def record_domain_block(self,domain,category=None):
        with self.bridge.lock:
            if self.bridge.deleted:
                return
        if not self.policy:
            return
        try:
            domain = extract_report_domain(domain)
        except ValueError:
            return
        payload={'rule_id':str(uuid5(NAMESPACE_DNS,f'ogk-domain-block:{domain}')), 'domain':domain,
                 'reason_code':'DOMAIN_BLOCKED','subject_type':'domain'}
        if category in {'education','entertainment','games','other'}:
            payload['category']=category
        # DNSProxy calls on_block from UDP/TCP worker threads: use a thread-local SQLite connection.
        with self._event_lock:
            self.sequence+=1
            seq=self.sequence
            observed=self.bridge.time_guard.estimated_server_time if self.bridge.time_guard.suspect else None
            ev={'schema_version':1,'event_id':str(uuid4()),'boot_id':self.boot,'sequence':seq,
                'observed_at':(observed or self.clock.now_utc()).isoformat(),'event_type':'domain.blocked','payload':payload}
            store=EventOutbox(self.state/'events.sqlite')
            try:
                store.enqueue(ev)
            finally:
                store.close()

    def record_domain_query(self,domain):
        """Ghi nhận truy vấn tên miền được phép trong phiên trẻ (F3.1/F3.2), chỉ giữ miền cấp hai."""
        with self.bridge.lock:
            if self.bridge.deleted:
                return
        if not self.policy:
            return
        try:
            subject=extract_report_domain(domain)
        except ValueError:
            return
        policy_version=self.policy.get('policy_version')
        payload={'subject':subject,'duration_sec':0,'policy_id':f'v{policy_version}' if policy_version is not None else None}
        with self._event_lock:
            self.sequence+=1
            seq=self.sequence
            observed=self.bridge.time_guard.estimated_server_time if self.bridge.time_guard.suspect else None
            ev={'schema_version':1,'event_id':str(uuid4()),'boot_id':self.boot,'sequence':seq,
                'observed_at':(observed or self.clock.now_utc()).isoformat(),'event_type':'domain_query','payload':payload}
            store=EventOutbox(self.state/'events.sqlite')
            try:
                store.enqueue(ev)
            finally:
                store.close()

    def record_activity_event(self,event_type,subject,*,duration_sec=0):
        """Ghi nhận một trong 9 loại sự kiện F3.1 với trường subject đã kiểm tra NT2."""
        with self.bridge.lock:
            if self.bridge.deleted:
                return
        if not self.policy:
            return
        validated_subject=validate_activity_subject(event_type,subject)
        policy_version=self.policy.get('policy_version')
        self.event(event_type,{
            'subject':validated_subject,
            'duration_sec':max(0,int(duration_sec)),
            'policy_id':f'v{policy_version}' if policy_version is not None else None,
        })

    def observe_health(self,fresh):
        now=self.bridge.time_guard.estimated_server_time or self.clock.now_utc()
        if not fresh and self.last_gap is None:
            self.last_gap=now
        elif fresh and self.last_gap is not None:
            if now>=self.last_gap:
                self.event('telemetry.gap',{'started_at':self.last_gap.isoformat(),'ended_at':now.isoformat(),'reason_code':'HELPER_UNAVAILABLE'})
            self.last_gap=None
        if (self.counter.clock_rollback_detected or self.bridge.time_guard.suspect) and time.monotonic()-self.last_clock_event>60:
            self.event('telemetry.gap',{'started_at':(now-timedelta(seconds=1)).isoformat(),'ended_at':now.isoformat(),'reason_code':'CLOCK_SUSPECT'})
            self.last_clock_event=time.monotonic()

    def ingest_policy(self):
        with self.bridge.lock:
            snapshot=self.bridge.policy
            values=list(self.bridge.grants) if self.bridge.grants is not None else None
            device=self.bridge.device_id
        if snapshot is not None and (self.policy is None or snapshot['policy_version']!=self.policy['policy_version']):
            core_policy(snapshot)  # Reject semantic conversion errors before apply.
            from agent.dns.rules import DomainPolicy
            DomainPolicy.from_mapping(snapshot['policy'].get('domains',{'mode':'blocklist'}),snapshot['policy']['timezone'])
            self.policy=snapshot
            self.effects.policy_changed(snapshot['policy_version'])
            self.counter.zone=ZoneInfo(snapshot['policy']['timezone'])
            self.effects.zone=self.counter.zone
            self.counter.idle_threshold_seconds=snapshot['policy'].get('idle_threshold_seconds',300)
            self.counter.reset_observation()
            with self.bridge.lock:
                self.bridge.applied_version=snapshot['policy_version']
        if device and values is not None:
            self.effects.update_server_grants(values,device)

    def app(self,executable):
        if self.policy:
            return next((app for app in self.policy['policy'].get('apps',[]) if app['executable_name'].casefold()==(executable or '').casefold()),None)
        return None

    def rules(self):
        if not self.policy:
            return ()
        exceptions={g.app_id for g in self.effects.grants() if g.scope=='APP_EXCEPTION'} if not self.bridge.time_guard.suspect and not self.counter.clock_rollback_detected else set()
        return tuple(AppBlockRule(app['app_id'],app['executable_name'],app.get('executable_sha256'))
            for app in self.policy['policy'].get('apps',[]) if app['decision']=='block' and app['app_id'] not in exceptions)

    def delete_data(self):
        # A policy response already in flight must not recreate cleared data.
        # The independent command thread remains available to persist the ACK.
        self.worker.pause_data()
        if self.delete_hook is not None:
            self.delete_hook()
        self.counter.connection.execute('PRAGMA secure_delete=ON')
        self.counter.connection.execute('DELETE FROM usage')
        self.counter.connection.execute('DELETE FROM state')
        self.counter.connection.commit()
        self.counter.connection.execute('VACUUM')
        self.counter.reset_observation()
        for name,table in (('events.sqlite','events'),('requests.sqlite','requests'),('policy.sqlite','policy_cache')):
            path=self.state/name
            if path.exists():
                with sqlite3.connect(path) as connection:
                    connection.execute('PRAGMA secure_delete=ON')
                    connection.execute('DELETE FROM '+table)
                    connection.commit()
                    connection.execute('PRAGMA wal_checkpoint(TRUNCATE)')
                    connection.execute('VACUUM')
        self.policy=None
        import logging
        for handler in logging.getLogger().handlers:
            if getattr(handler,'baseFilename',None) and Path(handler.baseFilename).parent==self.state:
                handler.acquire()
                try:
                    handler.flush()
                    handler.stream.seek(0)
                    handler.stream.truncate(0)
                finally:
                    handler.release()
                for index in range(1,4):
                    Path(str(handler.baseFilename)+'.'+str(index)).unlink(missing_ok=True)
        with self.bridge.lock:
            self.bridge.policy=None
            self.bridge.applied_version=0
            self.bridge.deleted=True

    def commands(self,sample,session,helper_pid):
        now=self.clock.now_utc()
        if self.pending_lock:
            command,future,target_pid=self.pending_lock
            if now>=_parse_time(command['expires_at']) or self.bridge.time_guard.suspect or self.counter.clock_rollback_detected:
                if not future.done():
                    future.set_result(ExecutionResult('failed','SESSION_LOCK_NOT_CONFIRMED'))
                self.pending_lock=None
            elif sample and sample['locked'] and helper_pid==target_pid:
                result=self.effects.apply(command,session_locked=True)
                if not future.done():
                    future.set_result(result)
                self.pending_lock=None
            elif self.session_control is not None and self.pending_lock_session is not None:
                try:
                    if self.session_control.disconnected(self.pending_lock_session):
                        result=self.effects.apply(command,session_disconnected=True)
                        with self.broker.lock:
                            self.broker.status.update(session_state='disconnected',lock_result='SESSION_DISCONNECTED')
                        if not future.done():
                            future.set_result(result)
                        self.pending_lock=None
                    elif self.pending_lock_started is not None and self.clock.monotonic()-self.pending_lock_started>=2 and not self.disconnect_requested:
                        self.session_control.request_disconnect(self.pending_lock_session)
                        self.disconnect_requested=True
                except (OSError,RuntimeError) as exc:
                    # Native failures cannot become a successful lock ACK.
                    if not future.done():
                        future.set_result(ExecutionResult('failed','SESSION_DISCONNECT_FAILED'))
                    self.pending_lock=None
        while self.pending_lock is None:
            try:
                command,future=self.bridge.commands.get_nowait()
            except queue.Empty:
                break
            if not future.set_running_or_notify_cancel():
                continue
            try:
                if self.bridge.time_guard.suspect or self.counter.clock_rollback_detected:
                    future.set_result(ExecutionResult('failed','CLOCK_SUSPECT'))
                elif now>=_parse_time(command['expires_at']):
                    future.set_result(ExecutionResult('failed','COMMAND_EXPIRED'))
                elif command['command_type']=='LOCK_SESSION' and not (sample and sample['locked']):
                    if session and session>0 and (sample is None or sample['session_active']):
                        self.pending_lock=(command,future,helper_pid)
                        self.pending_lock_started=self.clock.monotonic()
                        self.pending_lock_session=session
                        self.disconnect_requested=False
                    elif self.session_control is not None and self.session_control.disconnected_child() is not None:
                        # The inbox intent survives a crash between the native
                        # effect and effects commit. Observe; never disconnect twice.
                        result=self.effects.apply(command,session_disconnected=True)
                        with self.broker.lock:
                            self.broker.status.update(session_state='disconnected',lock_result='SESSION_DISCONNECTED')
                        future.set_result(result)
                    else:
                        future.set_result(ExecutionResult('failed','CHILD_SESSION_UNAVAILABLE'))
                else:
                    future.set_result(self.effects.apply(command,session_locked=bool(sample and sample['locked']),delete_data=self.delete_data))
            except Exception as exc:
                future.set_exception(exc)
        with self.broker.lock:
            self.broker.status['lock_command']=({'command_id':self.pending_lock[0]['command_id'],
                'expires_at':self.pending_lock[0]['expires_at']} if self.pending_lock else None)

    def decision(self,sample,session=None):
        if not self.policy or self.effects.deleted:
            return None
        now=self.clock.now_utc()
        grants=() if self.bridge.time_guard.suspect or self.counter.clock_rollback_detected else self.effects.grants()
        model=core_policy(self.policy,manual_lock=self.effects.manual_override,grants=grants)
        app=self.app(sample.get('foreground_executable') if sample else None)
        local_day=now.astimezone(self.counter.zone).date()
        day=local_day.isoformat()
        quota=model.quota_for_weekday(local_day.weekday())
        category=app.get('category') if app else None
        category_used=sum(self.counter.seconds(day,item['app_id']) for item in self.policy['policy'].get('apps',[]) if item.get('category')==category) if category else 0
        result=evaluate(model,now=now,daily_used_seconds=self.counter.seconds(day),category_used_seconds=category_used,
            app_id=app['app_id'] if app else None,category_id=category)
        if self.bridge.time_guard.suspect or self.counter.clock_rollback_detected:
            result=Decision(False,ReasonCode.CLOCK_SUSPECT)
        step=self.grace.observe(result)
        deny_session=(not step.effective_allowed and result.reason_code.value!='APP_BLOCKED'
            or self.bridge.time_guard.suspect or self.counter.clock_rollback_detected)
        if not deny_session or session is None or (sample and sample['locked']) or self.pending_lock:
            self.policy_lock_started=None
            self.policy_lock_session=None
            self.policy_disconnect_requested=False
        elif session and session>0 and self.session_control is not None:
            if self.policy_lock_session!=session:
                self.policy_lock_started=self.clock.monotonic()
                self.policy_lock_session=session
                self.policy_disconnect_requested=False
            if self.clock.monotonic()-self.policy_lock_started>=2 and not self.policy_disconnect_requested:
                try:
                    self.session_control.request_disconnect(session)
                    self.policy_disconnect_requested=True
                except (OSError,RuntimeError):
                    import logging
                    logging.warning('policy_disconnect_failed session=%d',session)
        with self.broker.lock:
            extra=sum(g.amount_seconds or 0 for g in grants if g.scope=='EXTRA_TIME')
            remaining=result.remaining_seconds
            if remaining is None and quota is not None:
                remaining=max(0,quota+extra-self.counter.seconds(day))
            warning_remaining=remaining
            limit_source='daily_quota' if isinstance(remaining,int) else None
            if model.manual_lock:
                warning_remaining=0
                limit_source='manual_lock'
            elif step.grace_remaining_seconds is not None and step.grace_remaining_seconds>0:
                warning_remaining=0
                limit_source='grace'
            elif result.reason_code.value=='OUTSIDE_SCHEDULE':
                warning_remaining=0
                limit_source='outside_schedule'
            elif result.allowed:
                candidates=[('daily_quota',warning_remaining)] if isinstance(warning_remaining,int) else []
                time_exemption=any(g.scope in {'TIME_EXEMPTION','EXEMPT_15_MINUTES','EXEMPT_TODAY'} for g in grants)
                if result.next_transition_at is not None:
                    future=evaluate(model,now=result.next_transition_at,daily_used_seconds=self.counter.seconds(day),
                        category_used_seconds=category_used,app_id=app['app_id'] if app else None,category_id=category)
                    if not future.allowed:
                        transition_secs=max(0,int((result.next_transition_at-now).total_seconds()))
                        if time_exemption:
                            candidates=[('time_exemption',transition_secs)]
                        else:
                            candidates.append(('schedule',transition_secs))
                if category is not None and not time_exemption:
                    for cq in model.category_quotas:
                        if cq.category_id==category:
                            candidates.append(('category_quota',max(0,cq.limit_seconds-category_used)))
                if candidates:
                    limit_source,warning_remaining=min(candidates,key=lambda item:item[1])
            effective_quota=(quota+extra) if quota is not None else 0
            self.broker.status.update(quota_seconds=effective_quota,remaining_seconds=remaining,
                warning_remaining_seconds=warning_remaining,remaining_limit_source=limit_source,
                quota_available=quota is not None or warning_remaining is not None,reason_code=result.reason_code.value,
                grace_remaining_seconds=step.grace_remaining_seconds,manual_lock=model.manual_lock,rule_owner='Phụ huynh')
            desired=None
            if self.pending_lock:
                desired={'command_id':self.pending_lock[0]['command_id'],'expires_at':self.pending_lock[0]['expires_at']}
            elif sample and not sample['locked'] and deny_session:
                desired={'command_id':str(uuid4()),'expires_at':(now+timedelta(seconds=3)).isoformat()}
            self.broker.status['lock_command']=desired
        return step

    def usage_event(self,previous,now,credited,sample):
        if credited and not self.effects.deleted:
            for start,end,app_id,amount in self.counter.credited_intervals:
                app=next((item for item in self.policy['policy'].get('apps',[]) if item['app_id']==app_id),None) if self.policy else None
                payload={'started_at':start.isoformat(),'ended_at':end.isoformat(),'active_seconds':amount,'telemetry_quality':'measured'}
                if app:
                    payload.update(app_id=app['app_id'],category=app.get('category','other'))
                    payload['executable_name']=executable_basename(app['executable_name'])
                elif app_id:
                    # Counter attribution belongs to the credited interval,
                    # not to the foreground app from the following sample.
                    try:
                        payload['executable_name']=executable_basename(app_id)
                    except ValueError:
                        pass
                self.event('usage.interval',payload)

    def close(self):
        self.worker.close()
        erase_credentials=self.effects.deleted and self.bridge.delete_acknowledged
        self.effects.close()
        self.events.close()
        if erase_credentials:
            (self.state/'credentials.dpapi').unlink(missing_ok=True)
            (self.state/'credentials.refresh-pending').unlink(missing_ok=True)
