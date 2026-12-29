"""Background network scheduler; enforcement never waits for network I/O."""
from __future__ import annotations
import base64
from concurrent.futures import Future,TimeoutError
from datetime import datetime,timezone
import json
import logging
from pathlib import Path
import queue
import random
import threading
import time

from agent.core.clock import SystemClock
from agent.core.server_time import ServerTimeGuard
from agent.net.https import PinnedHTTPSClient
from agent.net.notify import CommandNotifications
from agent.sync.commands import CommandInbox,ExecutionResult
from agent.sync.credentials import CredentialVault,DeviceIdentity
from agent.sync.cycle import AgentSyncCycle
from agent.sync.outbox import EventOutbox
from agent.sync.policy_cache import SignedPolicyCache
from agent.sync.requests import RequestOutbox


class SyncBridge:
    def __init__(self):
        self.lock=threading.RLock()
        self.policy=None
        self.grants=None
        self.device_id=None
        self.applied_version=0
        self.network='offline'
        self.token=None
        self.deleted=False
        self.delete_acknowledged=False
        self.health={}
        self.commands=queue.Queue(maxsize=64)
        self.enforcement_wake=threading.Event()
        self.wake=threading.Event()
        self.time_guard=ServerTimeGuard(SystemClock())
        self.effects_path=None

    def recover(self,command):
        from agent.sync.effects import CommandEffects
        return CommandEffects.recovered(self.effects_path,command) if self.effects_path else None

    def execute(self,command):
        if self.deleted:
            return ExecutionResult('failed','AGENT_DISABLED')
        future=Future()
        self.commands.put((dict(command),future),timeout=1)
        self.enforcement_wake.set()
        try:
            return future.result(timeout=8)
        except TimeoutError:
            future.cancel()
            raise ConnectionError('Session execution not confirmed') from None


class SyncWorker:
    def __init__(self,config,state: Path,bridge: SyncBridge,stop):
        self.config,self.state,self.bridge,self.stop=config,state,bridge,stop
        self.transport=PinnedHTTPSClient(config['url'],config['pins'],ca_bundle=config.get('ca_bundle'),timeout=3)
        self.identity=DeviceIdentity(self.transport,CredentialVault(state/'credentials.dpapi'))
        self.thread=threading.Thread(target=self.run,name='ogk-sync',daemon=True)
        self.notification=None
        self.command_wake=threading.Event()
        self.command_thread=None
        self.notification_thread=None
        self.data_pause_requested=threading.Event()
        self.data_paused=threading.Event()

    def pause_data(self):
        """Quiesce ordinary cache/outbox writes before a privacy purge."""
        self.data_pause_requested.set()
        self.bridge.wake.set()
        if self.thread.is_alive() and not self.data_paused.wait(20):
            raise TimeoutError('Ordinary sync did not quiesce before deletion')

    def start(self):
        self.thread.start()

    def notify(self):
        while not self.stop.is_set():
            with self.bridge.lock:
                token=self.bridge.token
            if not token:
                self.stop.wait(1)
                continue
            try:
                self.notification=CommandNotifications(self.transport,token)
                connected=time.monotonic()
                while not self.stop.is_set() and time.monotonic()-connected<60:
                    self.notification.receive()
                    self.command_wake.set()
            except Exception as exc:
                logging.debug('command_notify_disconnected kind=%s',type(exc).__name__)
            finally:
                if self.notification is not None:
                    self.notification.close()
                    self.notification=None
            self.stop.wait(1)

    def command_loop(self):
        # This thread exclusively owns the durable inbox. An event upload,
        # policy fetch or grants request must not delay urgent delivery/ACK.
        inbox=CommandInbox(self.state/'commands.sqlite',SystemClock(),time_guard=self.bridge.time_guard)
        failures=0
        try:
            while not self.stop.is_set():
                with self.bridge.lock:
                    token=self.bridge.token
                if not token:
                    self.stop.wait(.2)
                    continue
                try:
                    inbox.poll(self.transport,token)
                    if not self.bridge.time_guard.suspect:
                        inbox.process(self.bridge)
                    inbox.flush_acks(self.transport,token)
                    with self.bridge.lock:
                        # Only this owner may confirm deletion. It has processed
                        # recovery intents and successfully flushed their ACKs.
                        if self.bridge.deleted and not self.bridge.time_guard.suspect:
                            self.bridge.delete_acknowledged=True
                    failures=0
                    delay=1
                except Exception as exc:
                    failures+=1
                    logging.warning('command_sync_failed kind=%s',type(exc).__name__)
                    delay=min(30,2**min(failures,5))+random.uniform(0,.5)
                self.command_wake.wait(delay)
                self.command_wake.clear()
        finally:
            inbox.close()
            self.transport.close()

    def run(self):
        resources=[]
        try:
            credentials=self.identity.vault.load()
            with self.bridge.lock:
                self.bridge.device_id=credentials.device_id
            keys={key:base64.b64decode(value,validate=True) for key,value in self.config['policy_keys'].items()}
            cache=SignedPolicyCache(self.state/'policy.sqlite',credentials.device_id,keys)
            outbox=EventOutbox(self.state/'events.sqlite')
            requests=RequestOutbox(self.state/'requests.sqlite')
            resources=[cache,outbox,requests]
            cached=cache.load()
            with self.bridge.lock:
                self.bridge.policy=cached
            self.notification_thread=threading.Thread(target=self.notify,name='ogk-notify',daemon=True)
            self.command_thread=threading.Thread(target=self.command_loop,name='ogk-commands',daemon=True)
            self.notification_thread.start()
            self.command_thread.start()
            cycle=AgentSyncCycle(self.transport,cache,outbox,None,self.bridge.time_guard,requests)
            heartbeat_at=0
            policy_at=0
            policy_interval=max(1,min(30,float(self.config.get('policy_poll_seconds',15))))
            failures=0
            force_refresh=False
            while not self.stop.is_set():
                if self.data_pause_requested.is_set() or self.bridge.deleted:
                    self.data_paused.set()
                    if not self.bridge.deleted:
                        self.stop.wait(.1)
                        continue
                try:
                    token=self.identity.token(self.bridge.time_guard.estimated_server_time,force_refresh=force_refresh)
                    force_refresh=False
                    with self.bridge.lock:
                        self.bridge.token=token
                        applied=self.bridge.applied_version
                        health=dict(self.bridge.health)
                        deleted=self.bridge.deleted
                    now=time.monotonic()
                    if deleted:
                        # Preserve the DELETE_ALL_DATA ACK while deleting caches;
                        # do not refetch the server's former policy afterward.
                        self.command_wake.set()
                    elif now>=heartbeat_at:
                        cycle.run(access_token=token,applied_policy_version=applied,
                            agent_version='ogk-windows-1',health=health,executor=self.bridge)
                        heartbeat_at=now+60
                        loaded=cache.load()
                        with self.bridge.lock:
                            previous_version=self.bridge.policy['policy_version'] if self.bridge.policy else 0
                            self.bridge.policy=loaded
                        if loaded and loaded['policy_version']!=previous_version:
                            self.bridge.enforcement_wake.set()
                    else:
                        requests.flush(self.transport,token)
                        outbox.flush(self.transport,token)
                    if not deleted and now>=policy_at:
                        cache.fetch(self.transport,token)
                        loaded=cache.load()
                        with self.bridge.lock:
                            previous_version=self.bridge.policy['policy_version'] if self.bridge.policy else 0
                            self.bridge.policy=loaded
                        if loaded and loaded['policy_version']!=previous_version:
                            self.bridge.enforcement_wake.set()
                        policy_at=now+policy_interval
                    if not deleted:
                        status,_,body=self.transport.request('GET','/api/v1/agent/grants',headers={'Authorization':'Bearer '+token})
                        if status!=200:
                            raise ConnectionError(f'Grant fetch failed: HTTP {status}')
                        grants=json.loads(body)
                        if not isinstance(grants,list) or len(grants)>1024:
                            raise ValueError('Invalid grant response')
                        with self.bridge.lock:
                            self.bridge.grants=grants
                    with self.bridge.lock:
                        self.bridge.network='online'
                    failures=0
                    delay=2
                except Exception as exc:
                    if isinstance(exc,ConnectionError) and 'HTTP 401' in str(exc):
                        force_refresh=True
                    failures+=1
                    with self.bridge.lock:
                        self.bridge.network='offline'
                    logging.warning('sync_failed kind=%s',type(exc).__name__)
                    delay=min(60,2**min(failures,6))+random.uniform(0,.5)
                self.bridge.wake.wait(delay)
                self.bridge.wake.clear()
        except Exception as exc:
            logging.error('sync_start_failed kind=%s',type(exc).__name__)
        finally:
            if self.notification is not None:
                self.notification.close()
            self.command_wake.set()
            if self.command_thread is not None:
                self.command_thread.join(15)
            if self.notification_thread is not None:
                self.notification_thread.join(5)
            self.transport.close()
            for resource in resources:
                resource.close()

    def close(self):
        self.stop.set()
        self.bridge.wake.set()
        self.command_wake.set()
        if self.notification is not None:
            self.notification.close()
        if self.thread.ident is not None:
            self.thread.join(25)
