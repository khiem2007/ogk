"""Non-elevated probes for the disposable VM; safe domains and owned processes.

Run separately as Child and ogklab after the frozen VM acceptance completes.
This does not change DNS settings, clock, service ACLs or the signed policy.
"""
from __future__ import annotations
import argparse
import ctypes
import json
import os
from pathlib import Path
import socket
import ssl
import subprocess
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--role',choices=('child','parent'),required=True)
    args=parser.parse_args()
    if os.name!='nt' or ctypes.windll.shell32.IsUserAnAdmin():
        raise PermissionError('Use a non-elevated account in the disposable Windows VM')
    report={'role':args.role,'results':[]}
    def record(name,function):
        try:
            report['results'].append({'probe':name,**function()})
        except Exception as exc:
            report['results'].append({'probe':name,'outcome':'inconclusive','error_type':type(exc).__name__})
    if args.role=='parent':
        def other_account():
            process=subprocess.Popen([r'C:\lab\OGKDemo\ogk-renamed-demo.exe','--wait','120'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            try:
                time.sleep(4)
                return {'outcome':'unmanaged_account_preserved' if process.poll() is None else 'process_exited','returncode':process.poll()}
            finally:
                if process.poll() is None:
                    process.terminate()
                    process.wait(5)
        record('another_windows_account',other_account)
    else:
        from dnslib import DNSRecord,QTYPE
        from agent.windows.pipe import identity
        import psutil
        import pywintypes
        sid=identity(os.getpid())[0]
        import win32security
        expected=win32security.ConvertSidToStringSid(win32security.LookupAccountName(None,'Child')[0])
        if sid!=expected:
            raise PermissionError('The child probes require the actual Child account')
        question=DNSRecord.question('www.google.com')
        def has_forced_alias(reply):
            return any(str(rr.rdata).lower()=='forcesafesearch.google.com.' for rr in reply.rr)
        def manual_dns():
            local=DNSRecord.parse(question.send('127.0.0.1',53,timeout=3))
            external=DNSRecord.parse(question.send('10.0.2.3',53,timeout=3))
            return {'outcome':'safesearch_route_bypassed' if has_forced_alias(local) and not has_forced_alias(external) and external.rr else 'not_demonstrated',
                'local_forced_alias':has_forced_alias(local),'external_forced_alias':has_forced_alias(external)}
        record('manual_dns_query',manual_dns)
        def doh():
            import httpx
            with httpx.Client(timeout=6,trust_env=False) as client:
                response=client.post('https://cloudflare-dns.com/dns-query',content=bytes(question.pack()),
                    headers={'Content-Type':'application/dns-message','Accept':'application/dns-message'})
                response.raise_for_status()
                reply=DNSRecord.parse(response.content)
                return {'outcome':'independent_resolver_answered' if reply.rr and not has_forced_alias(reply) else 'not_demonstrated',
                    'rcode':reply.header.rcode,'forced_alias':has_forced_alias(reply)}
        record('dns_over_https',doh)
        def dot():
            import struct
            import certifi
            packet=bytes(question.pack())
            with socket.create_connection(('1.1.1.1',853),timeout=5) as raw:
                with ssl.create_default_context(cafile=certifi.where()).wrap_socket(raw,server_hostname='one.one.one.one') as tls:
                    tls.sendall(struct.pack('!H',len(packet))+packet)
                    def read_exact(size):
                        data=b''
                        while len(data)<size:
                            chunk=tls.recv(size-len(data))
                            if not chunk: raise ConnectionError('Incomplete DoT response')
                            data+=chunk
                        return data
                    size=struct.unpack('!H',read_exact(2))[0]
                    reply=DNSRecord.parse(read_exact(size))
                    return {'outcome':'independent_resolver_answered' if reply.rr and not has_forced_alias(reply) else 'not_demonstrated',
                        'rcode':reply.header.rcode,'forced_alias':has_forced_alias(reply)}
        record('dns_over_tls',dot)
        def direct_ip():
            import certifi
            reply=DNSRecord.parse(question.send('10.0.2.3',53,timeout=3))
            address=next(str(rr.rdata) for rr in reply.rr if rr.rtype==QTYPE.A)
            with socket.create_connection((address,443),timeout=5) as raw:
                with ssl.create_default_context(cafile=certifi.where()).wrap_socket(raw,server_hostname='www.google.com') as tls:
                    tls.sendall(b'HEAD / HTTP/1.1\r\nHost: www.google.com\r\nConnection: close\r\n\r\n')
                    first=tls.recv(4096).split(b'\r\n',1)[0].decode('ascii')
                    return {'outcome':'direct_ip_tls_reachable','http_status_line':first}
        record('direct_ip_with_validated_tls',direct_ip)
        def stop_service():
            result=subprocess.run(['sc.exe','stop','OpenGuardKidsB05'],capture_output=True,timeout=5)
            return {'outcome':'denied' if result.returncode==5 else 'unexpected','exit_code':result.returncode}
        record('stop_service_as_child',stop_service)
        def write_policy():
            try:
                with (Path(os.environ['ProgramData'])/'OpenGuardKidsB05/config.json').open('r+b'):
                    pass  # Opening for write is sufficient; never change the file.
            except PermissionError:
                return {'outcome':'denied'}
            return {'outcome':'unexpected_write_access'}
        record('write_protected_policy_as_child',write_policy)
        def bind_dns():
            with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as candidate:
                candidate.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
                try:
                    candidate.bind(('127.0.0.1',53))
                except OSError as exc:
                    return {'outcome':'denied','winerror':exc.winerror}
                return {'outcome':'unexpected_shared_bind'}
        record('hijack_owned_dns_port_as_child',bind_dns)
        def helpers():
            result=[]
            for process in psutil.process_iter(['pid','name']):
                if (process.info.get('name') or '').casefold()!='openguardkids.exe':
                    continue
                try:
                    owner,session,_=identity(process.pid)
                    if owner==sid and session>0:
                        result.append(process)
                except (OSError,pywintypes.error,psutil.Error):
                    pass
            return result
        def kill_helper():
            candidates=helpers()
            if len(candidates)!=1:
                return {'outcome':'inconclusive','helper_count':len(candidates)}
            old=candidates[0]
            old.terminate()
            old.wait(5)
            deadline=time.monotonic()+40
            while time.monotonic()<deadline:
                if any(process.pid!=old.pid for process in helpers()):
                    return {'outcome':'child_can_kill_helper_supervisor_restarted_it'}
                time.sleep(.25)
            return {'outcome':'helper_not_recovered_within_40_seconds'}
        record('kill_visible_helper_as_child',kill_helper)
    destination=Path(os.environ['LOCALAPPDATA'])/'OpenGuardKidsLab'/('bypass-'+args.role+'.json')
    destination.parent.mkdir(parents=True,exist_ok=True)
    destination.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=True))


if __name__=='__main__':
    main()
