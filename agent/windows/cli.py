"""Source/frozen Windows agent entry point; never accepts credentials in argv."""
from __future__ import annotations
from contextlib import closing
import argparse
import getpass
import json
import os
from pathlib import Path
import sys

if not getattr(sys,'frozen',False):
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]))


def main():
    parser=argparse.ArgumentParser(description='OpenGuard Kids Windows agent')
    parser.add_argument('action',choices=('service','helper','enroll','restore-dns','diagnostics'))
    parser.add_argument('--state',type=Path,default=Path(os.environ.get('ProgramData',r'C:\ProgramData'))/'OpenGuardKidsB05')
    parser.add_argument('--code-file',type=Path)
    args=parser.parse_args()
    if args.action=='service':
        from agent.windows.service import main as service
        return service()
    if args.action=='helper':
        from agent.windows.helper import main as helper
        return helper()
    if args.action=='enroll':
        import ctypes
        if not ctypes.windll.shell32.IsUserAnAdmin():
            raise PermissionError('Enrollment requires an elevated administrator terminal')
        import win32serviceutil,win32service
        if win32serviceutil.QueryServiceStatus('OpenGuardKidsB05')[1]!=win32service.SERVICE_STOPPED:
            raise RuntimeError('Stop the agent service before enrollment')
        from agent.net.https import PinnedHTTPSClient
        from agent.sync.credentials import CredentialVault,DeviceIdentity,ReenrollmentRequired
        config=json.loads((args.state/'config.json').read_text(encoding='utf-8-sig'))
        network=config['server']
        client=PinnedHTTPSClient(network['url'],network['pins'],ca_bundle=network.get('ca_bundle'))
        if args.code_file:
            code=args.code_file.read_text(encoding='utf-8-sig').strip()
        elif sys.stdin is None:
            raise ValueError('Windowless enrollment requires --code-file')
        else:
            code=getpass.getpass('Enrollment code: ') if sys.stdin.isatty() else sys.stdin.readline().strip()
        identity=DeviceIdentity(client,CredentialVault(args.state/'credentials.dpapi'))
        try:
            previous_device=identity.vault.load().device_id
        except ReenrollmentRequired:
            previous_device=None
        import sqlite3
        deleted=False
        if (args.state/'effects.sqlite').exists():
            with closing(sqlite3.connect(args.state/'effects.sqlite')) as db:
                deleted=db.execute("SELECT 1 FROM local_state WHERE key='deleted'").fetchone() is not None
        device=identity.enroll(code,os.environ.get('COMPUTERNAME','Windows agent'),config['child_sid'])
        # A new device identity must not replay the previous device's queues.
        # Reauthorizing the same device preserves its unsent measured events.
        if device!=previous_device or deleted:
            for name in ('policy.sqlite','events.sqlite','commands.sqlite','requests.sqlite','effects.sqlite','usage.sqlite'):
                for suffix in ('','-wal','-shm'):
                    (args.state/(name+suffix)).unlink(missing_ok=True)
        print('Enrollment completed; credentials protected with DPAPI.')
    elif args.action=='restore-dns':
        from agent.windows.connection_blocker import clear_firewall_rules
        from agent.windows.dns_adapter import load_backup,restore_dns
        from agent.windows.dns_driver import WindowsDNSDriver
        clear_firewall_rules()
        driver=WindowsDNSDriver('1.1.1.1',lambda:False)
        for path in (args.state/'dns-backups').glob('*.json'):
            original=load_backup(path)
            restore_dns(driver,original.adapter_guid,path)
            path.unlink()
        print('DNS backups restored.')
    else:
        path=args.state/'status.json'
        print(path.read_text(encoding='utf-8') if path.exists() else '{"state":"not_started"}')
    return 0


if __name__=='__main__':
    raise SystemExit(main())
