"""Own both DNS listeners and restore adapters on startup recovery/stop/error."""
from __future__ import annotations
from contextlib import ExitStack
import logging
import os
from pathlib import Path
import subprocess
import threading
import time
from uuid import UUID

from agent.dns.proxy import DNSProxy,DNSProxyServer
from agent.dns.rules import DomainPolicy
from agent.windows.connection_blocker import WindowsConnectionBlocker
from agent.windows.dns_adapter import activate_loopback,restore_dns
from agent.windows.dns_driver import WindowsDNSDriver,canonical_guid

DEFAULT_CLIENT_MAX_TTL = 5


class DNSLifecycle:
    def __init__(self,config,state: Path,policy_source,notice=None,*,filtering_source=lambda: True,
                 excluded_ips=(),connection_blocker=None,on_allow=None):
        self.config,self.state,self.policy_source=config,state,policy_source
        self.notice=notice
        self.on_allow=on_allow
        self.filtering_source=filtering_source
        self.excluded_ips=tuple(excluded_ips)
        self.connection_blocker=connection_blocker or WindowsConnectionBlocker()
        self.last_filtering=None
        self.cache_generation=0
        self.flushed_generation=-1
        self._block_sync_needed=threading.Event()
        self.state.mkdir(parents=True,exist_ok=True)
        self.proxy=None
        self.servers=[]
        self.stack=ExitStack()
        self.changed=[]
        self.active=False
        self.policy_version=0
        self.flush_thread=None
        self.start_thread=None
        self.closing=False
        self.next_start_at=0
        self.driver=WindowsDNSDriver(config['upstream'],self.healthy)
        self.adapters=tuple(canonical_guid(value) for value in config['adapter_guids'])
        if not self.adapters or len(set(self.adapters))!=len(self.adapters):
            raise ValueError('DNS requires unique adapter GUIDs')

    def _on_domain_blocked(self,domain):
        self._block_sync_needed.set()
        if self.notice is not None:
            self.notice(domain)

    def clear_runtime_state(self):
        if self.proxy is not None:
            self.proxy.clear_cache()
            self.proxy.clear_resolved_ips()
        self.connection_blocker.clear()

    def policy(self):
        # Adapter DNS is machine-wide. Only the supervised active Child
        # session may enable filtering; other sessions use ordinary forwarding.
        if not self.filtering_source():
            return None
        snapshot=self.policy_source()
        if snapshot is None:
            return None
        return DomainPolicy.from_mapping(snapshot['policy'].get('domains',{'mode':'blocklist'}),snapshot['policy']['timezone'])

    def healthy(self):
        return len(self.servers)==2 and all(
            len(server._threads)==2 and all(thread.is_alive() for thread in server._threads)
            for server in self.servers)

    def refresh_policy(self,version):
        filtering=bool(self.filtering_source())
        if filtering!=self.last_filtering:
            self.last_filtering=filtering
            self.cache_generation+=1
        if self._block_sync_needed.is_set() and self.proxy is not None:
            self._block_sync_needed.clear()
            current_policy=self.policy()
            if current_policy is not None:
                firewall_ips,_=self.proxy.blocked_ip_targets(
                    current_policy,excluded_ips=self.excluded_ips)
                if not firewall_ips.issubset(self.connection_blocker.applied_ips):
                    self.cache_generation+=1
        generation=self.cache_generation
        if (version==self.policy_version and generation==self.flushed_generation) or self.flush_thread and self.flush_thread.is_alive():
            return
        if self.proxy is not None:
            # Drop in-memory DNS answers synchronously so queries immediately
            # reflect the updated policy without waiting for subprocess flush.
            self.proxy.clear_cache()
        def flush():
            try:
                if self.proxy is not None:
                    current_policy=self.policy()
                    if current_policy is None:
                        self.connection_blocker.sync_blocked_ips(frozenset(),frozenset())
                    else:
                        firewall_ips,reset_ips=self.proxy.blocked_ip_targets(
                            current_policy,excluded_ips=self.excluded_ips)
                        self.connection_blocker.sync_blocked_ips(firewall_ips,reset_ips)
                # Windows may retain an answer obtained under an older policy.
                # Keep process creation/cache flushing off the enforcement loop.
                result=subprocess.run([str(Path(os.environ['SystemRoot'])/'System32/ipconfig.exe'),'/flushdns'],
                    capture_output=True,timeout=10,creationflags=subprocess.CREATE_NO_WINDOW)
                if result.returncode:
                    raise RuntimeError('Windows DNS cache flush failed')
                self.policy_version=version
                self.flushed_generation=generation
            except Exception as exc:
                logging.warning('dns_cache_flush_failed kind=%s',type(exc).__name__)
        self.flush_thread=threading.Thread(target=flush,name='ogk-dns-cache',daemon=True)
        self.flush_thread.start()

    def recover(self):
        # Recover a previous unclean stop before creating a new backup. Never
        # treat our own loopback override as the user's original configuration.
        self.connection_blocker.clear()
        for guid in self.adapters:
            backup=self.state/(guid+'.json')
            if backup.exists():
                restore_dns(self.driver,guid,backup)
                backup.unlink()

    def start_async(self):
        if self.active or self.closing or self.start_thread and self.start_thread.is_alive() or time.monotonic()<self.next_start_at:
            return
        self.next_start_at=time.monotonic()+60
        def start():
            try:
                self.start()
            except Exception as exc:
                logging.error('dns_start_failed kind=%s listeners=%d os_error=%s',
                              type(exc).__name__,len(self.servers),getattr(exc,'winerror',None))
        self.start_thread=threading.Thread(target=start,name='ogk-dns-start',daemon=True)
        self.start_thread.start()

    def shutdown(self):
        self.closing=True
        # Never race adapter restoration against an in-flight activation.
        if self.start_thread is not None:
            self.start_thread.join()
        if self.flush_thread is not None:
            self.flush_thread.join(12)
        self.close()

    def start(self):
        if self.servers:
            self.close()
        self.recover()
        self.policy_version=0
        self.flushed_generation=-1
        client_max_ttl=int(self.config.get('client_max_ttl',DEFAULT_CLIENT_MAX_TTL))
        proxy=DNSProxy(
            upstream_host=self.config['upstream'],
            policy=self.policy,
            client_max_ttl=client_max_ttl,
            on_block=self._on_domain_blocked,
            on_allow=self.on_allow,
        )
        self.proxy=proxy
        try:
            for address in ('127.0.0.1','::1'):
                self.servers.append(self.stack.enter_context(DNSProxyServer(proxy,address,53)))
            for guid in self.adapters:
                backup=self.state/(guid+'.json')
                try:
                    activate_loopback(self.driver,guid,backup)
                finally:
                    # An apply error can leave DNS partially changed if the
                    # driver's immediate rollback also failed.
                    if backup.exists():
                        self.changed.append((guid,backup))
            self.active=True
        except Exception:
            self.close()
            raise

    def close(self):
        self.connection_blocker.clear()
        if self.proxy is not None:
            self.proxy.clear_cache()
            self.proxy.clear_resolved_ips()
        failure=None
        pending=[]
        # Restore while the proxy still answers any outstanding loopback query.
        for guid,backup in reversed(self.changed):
            try:
                restore_dns(self.driver,guid,backup)
                backup.unlink()
            except Exception as exc:
                logging.error('dns_restore_failed adapter=%s kind=%s',guid,type(exc).__name__)
                failure=exc
                pending.append((guid,backup))
        self.changed=list(reversed(pending))
        self.active=False
        self.policy_version=0
        self.last_filtering=None
        self.flushed_generation=-1
        if failure is None:
            self.stack.close()
            self.servers=[]
            self.proxy=None
        else:
            # Keep listeners alive for this process while reporting failure;
            # backups remain available to the elevated recovery/uninstall CLI.
            raise RuntimeError('DNS restoration failed; recovery backup retained') from failure
