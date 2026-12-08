"""Real TLS/WebSocket agent-to-FastAPI integration, separate from Windows APIs."""
import base64
from datetime import datetime,timedelta,timezone
import json
import os
from pathlib import Path
import threading
import time
from uuid import uuid4

import pytest
import uvicorn
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat

from agent.tests.test_https_pinning import local_tls_server
from server.tests.test_enrollment import enrolled_api,create_code
from server.app.main import app
from server.app.models.entities import UsageInterval,Request
from agent.net.https import PinnedHTTPSClient,spki_sha256_pin
from agent.net.notify import CommandNotifications
from agent.sync.credentials import CredentialVault,DeviceIdentity
from agent.sync.commands import CommandInbox
from agent.sync.commands import ExecutionResult
from agent.sync.effects import CommandEffects
from agent.sync.outbox import EventOutbox
from agent.sync.policy_cache import SignedPolicyCache
from agent.sync.requests import RequestOutbox
from agent.sync.cycle import AgentSyncCycle
from agent.core.clock import SystemClock
from agent.core.server_time import ServerTimeGuard
from agent.sync.worker import SyncBridge,SyncWorker


@pytest.fixture
def live_agent(enrolled_api,local_tls_server,tmp_path,monkeypatch):
    parent,sessions,_,child=enrolled_api
    private=Ed25519PrivateKey.generate()
    raw=private.private_bytes_raw()
    public=private.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)
    monkeypatch.setenv('OGK_POLICY_SIGNING_KEY_ID','live-agent-test')
    monkeypatch.setenv('OGK_POLICY_SIGNING_PRIVATE_KEY',base64.b64encode(raw).decode())
    server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=0,log_level='error',access_log=False,
        lifespan='off',ssl_certfile=str(tmp_path/'server.pem'),ssl_keyfile=str(tmp_path/'server-key.pem')))
    thread=threading.Thread(target=server.run,daemon=True)
    thread.start()
    transport=None
    try:
        deadline=time.monotonic()+30
        while not server.started and thread.is_alive() and time.monotonic()<deadline:
            time.sleep(.02)
        assert server.started
        port=server.servers[0].sockets[0].getsockname()[1]
        network={'url':f'https://localhost:{port}','pins':[spki_sha256_pin(local_tls_server[2])],
            'ca_bundle':str(local_tls_server[1]),'policy_keys':{'live-agent-test':base64.b64encode(public).decode()}}
        state=tmp_path/'agent'
        state.mkdir()
        transport=PinnedHTTPSClient(network['url'],network['pins'],ca_bundle=network['ca_bundle'],timeout=2)
        from agent.tests.test_device_credentials import Protector
        vault=CredentialVault(state/'credentials.dpapi',None if os.name=='nt' else Protector())
        identity=DeviceIdentity(transport,vault)
        device=identity.enroll(create_code(parent,child),'TLS agent lab',None)
        policy=json.loads(Path('contracts/fixtures/policy.valid.json').read_text())['policy']
        response=parent.put(f'/api/v1/devices/{device}/policy',json={'expected_version':0,'policy':policy})
        assert response.status_code==200,response.text
        yield network,state,transport,identity,device,public,parent,sessions,server
    finally:
        if transport is not None:
            transport.close()
        server.should_exit=True
        thread.join(10)


def test_tls_enrollment_signed_policy_notify_event_request_and_ack(live_agent):
    network,state,transport,identity,device,key,parent,sessions,_=live_agent
    token=identity.token()
    refreshed=identity.token(force_refresh=True)
    assert refreshed!=token
    if os.name=='nt':
        assert DeviceIdentity(transport,CredentialVault(state/'credentials.dpapi')).token()==refreshed
    token=refreshed
    notifications=CommandNotifications(transport,token)
    # An accepted long-lived socket must not reserve a database connection.
    assert sessions.kw['bind'].pool.checkedout()==0
    expires=(datetime.now(timezone.utc)+timedelta(minutes=5)).isoformat()
    response=parent.post(f'/api/v1/devices/{device}/commands',json={
        'command_type':'TEMPORARY_TIME_EXEMPTION','expires_at':expires,
        'payload':{'grant_id':str(uuid4()),'scope':'time_limits','duration_seconds':900}})
    assert response.status_code==201,response.text
    command_id=response.json()['command_id']
    try:
        assert notifications.receive()['command_id']==command_id
    finally:
        notifications.close()
    clock=SystemClock()
    guard=ServerTimeGuard(clock)
    cache=SignedPolicyCache(state/'policy.sqlite',device,{'live-agent-test':key})
    events=EventOutbox(state/'events.sqlite')
    requests=RequestOutbox(state/'requests.sqlite')
    inbox=CommandInbox(state/'commands.sqlite',clock,time_guard=guard)
    effects=CommandEffects(state/'effects.sqlite',clock,'Asia/Bangkok')
    now=datetime.now(timezone.utc)
    event={'schema_version':1,'event_id':str(uuid4()),'boot_id':str(uuid4()),'sequence':1,
        'observed_at':now.isoformat(),'event_type':'usage.interval','payload':{
            'started_at':(now-timedelta(seconds=10)).isoformat(),'ended_at':now.isoformat(),
            'active_seconds':10,'telemetry_quality':'measured'}}
    events.enqueue(event)
    requests.enqueue({'schema_version':1,'request_id':str(uuid4()),'request_type':'false_positive',
        'created_at':now.isoformat(),'reason':'Lab request','payload':{'domain':'example.org'}})
    class Executor:
        def execute(self,command): return effects.apply(command)
        def recover(self,command): return CommandEffects.recovered(state/'effects.sqlite',command)
    try:
        cycle=AgentSyncCycle(transport,cache,events,inbox,guard,requests)
        result=cycle.run(access_token=token,applied_policy_version=0,agent_version='integration',health={},executor=Executor())
        assert result.policy_fetched and result.events_acknowledged==1
        assert result.requests_acknowledged==1 and result.commands_acknowledged==1
        assert cache.load()['device_id']==device
        assert len(effects.grants())==1
        events.enqueue(event)  # Simulate lost ACK/restart with the same UUID.
        assert events.flush(transport,token)==1
        with sessions() as db:
            assert db.query(UsageInterval).count()==1
            assert db.query(Request).count()==1
        assert not events.pending()
    finally:
        for resource in (cache,events,requests,inbox,effects): resource.close()


def test_background_scheduler_applies_verified_cache_without_blocking_caller(live_agent):
    network,state,_,_,_,_,_,_,server=live_agent
    stop=threading.Event()
    bridge=SyncBridge()
    worker=SyncWorker(network,state,bridge,stop)
    worker.start()
    deadline=time.monotonic()+15
    try:
        while bridge.policy is None and time.monotonic()<deadline:
            time.sleep(.05)
        assert bridge.policy is not None
        with bridge.lock:
            bridge.applied_version=bridge.policy['policy_version']
        server.should_exit=True
        deadline=time.monotonic()+15
        while bridge.network!='offline' and time.monotonic()<deadline:
            time.sleep(.1)
        assert bridge.network=='offline'
        assert bridge.policy['policy_version']==1
        cache_path=state/'policy.sqlite'
        assert cache_path.exists()
    finally:
        stop.set()
        worker.close()


def test_urgent_command_ack_does_not_wait_for_blocked_event_upload(live_agent,monkeypatch):
    network,state,_,_,device,_,parent,_,_=live_agent
    events=EventOutbox(state/'events.sqlite')
    now=datetime.now(timezone.utc)
    events.enqueue({'schema_version':1,'event_id':str(uuid4()),'boot_id':str(uuid4()),'sequence':1,
        'observed_at':now.isoformat(),'event_type':'usage.interval','payload':{
            'started_at':(now-timedelta(seconds=1)).isoformat(),'ended_at':now.isoformat(),
            'active_seconds':1,'telemetry_quality':'measured'}})
    events.close()
    bridge=SyncBridge()
    stop=threading.Event()
    blocked=threading.Event()
    release=threading.Event()
    worker=SyncWorker(network,state,bridge,stop)
    original=worker.transport.request
    def request(method,path,**kwargs):
        if path.endswith('/events/batch'):
            blocked.set()
            if not release.wait(30): raise TimeoutError('Test did not release event upload')
        return original(method,path,**kwargs)
    monkeypatch.setattr(worker.transport,'request',request)
    monkeypatch.setattr(bridge,'execute',lambda command:ExecutionResult('executed','MANUAL_LOCK_CLEARED'))
    worker.start()
    try:
        assert blocked.wait(15)
        response=parent.post(f'/api/v1/devices/{device}/commands',json={
            'command_type':'CLEAR_MANUAL_LOCK','expires_at':(now+timedelta(minutes=2)).isoformat(),'payload':{}})
        assert response.status_code==201
        identifier=response.json()['command_id']
        deadline=time.monotonic()+10
        resolved=False
        while time.monotonic()<deadline:
            rows=parent.get(f'/api/v1/devices/{device}/commands').json()
            if any(row['command_id']==identifier and row['status']=='executed' for row in rows):
                resolved=True
                break
            time.sleep(.05)
        assert resolved,'Command ACK was blocked behind ordinary event traffic'
        assert not release.is_set()
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=1) as pool:
            paused=pool.submit(worker.pause_data)
            assert worker.data_pause_requested.wait(2)
            assert not paused.done(),'Privacy purge could race an in-flight data write'
            release.set()
            paused.result(timeout=15)
            assert worker.data_paused.is_set()
    finally:
        release.set()
        worker.close()


def test_deleted_device_recovers_pending_ack_without_resuming_data_sync(live_agent,monkeypatch):
    network,state,_,_,device,_,parent,_,_=live_agent
    now=datetime.now(timezone.utc)
    response=parent.post(f'/api/v1/devices/{device}/commands',json={
        'command_type':'DELETE_ALL_DATA','expires_at':(now+timedelta(minutes=2)).isoformat(),'payload':{}})
    assert response.status_code==201
    command=response.json()
    effects=CommandEffects(state/'effects.sqlite',SystemClock(),'Asia/Bangkok')
    effects.apply(command,delete_data=lambda:None)
    effects.close()
    inbox=CommandInbox(state/'commands.sqlite',SystemClock())
    inbox.ingest(command)
    inbox.close()
    bridge=SyncBridge()
    bridge.deleted=True
    bridge.effects_path=state/'effects.sqlite'
    def must_not_execute(command):
        raise AssertionError('Deletion must recover its durable result without repeating effects')
    monkeypatch.setattr(bridge,'execute',must_not_execute)
    worker=SyncWorker(network,state,bridge,threading.Event())
    original=worker.transport.request
    def request(method,path,**kwargs):
        assert '/agent/policy' not in path and '/events/' not in path and '/grants' not in path
        return original(method,path,**kwargs)
    monkeypatch.setattr(worker.transport,'request',request)
    worker.start()
    try:
        deadline=time.monotonic()+15
        while not bridge.delete_acknowledged and time.monotonic()<deadline:
            time.sleep(.05)
        assert bridge.delete_acknowledged and bridge.token
        rows=parent.get(f'/api/v1/devices/{device}/commands').json()
        assert next(row for row in rows if row['command_id']==command['command_id'])['status']=='executed'
        assert bridge.policy is None
    finally:
        worker.close()
