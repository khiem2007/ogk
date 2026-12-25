"""Disposable Windows VM backend. Private material stays outside the repository."""
from __future__ import annotations
import base64
from datetime import datetime,timedelta,timezone
import json
import os
from pathlib import Path
import secrets
import sys
from uuid import uuid4

REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO))
LAB=Path(r'C:\lab\tv2-lab')


def configure():
    values=json.loads((LAB/'private.json').read_text())
    os.environ.update(OGK_DATABASE_URL='sqlite:///'+(LAB/'server.db').as_posix(),
        OGK_ENROLLMENT_PEPPER=values['pepper'],OGK_POLICY_SIGNING_KEY_ID='windows-lab',
        OGK_POLICY_SIGNING_PRIVATE_KEY=values['policy_private'],OGK_ENV='test')
    return values


def prepare():
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes,serialization
    from cryptography.hazmat.primitives.asymmetric import rsa,ed25519
    from cryptography.x509.oid import NameOID,ExtendedKeyUsageOID
    from agent.net.https import spki_sha256_pin
    from agent.windows.dns_driver import WindowsDNSDriver,powershell
    if (LAB/'network.json').exists() and (LAB/'certificate-v2').exists():
        return
    LAB.mkdir(parents=True,exist_ok=True)
    # No network.json means preparation never completed and no enrollment was
    # offered. Recreate only this harness's partial disposable database.
    for name in ('server.db','server.db-wal','server.db-shm'):
        (LAB/name).unlink(missing_ok=True)
    now=datetime.now(timezone.utc)
    ca_key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    ca_name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'OGK disposable VM CA')])
    ca=(x509.CertificateBuilder().subject_name(ca_name).issuer_name(ca_name).public_key(ca_key.public_key())
        .serial_number(x509.random_serial_number()).not_valid_before(now-timedelta(minutes=5))
        .not_valid_after(now+timedelta(days=30)).add_extension(x509.BasicConstraints(ca=True,path_length=None),True)
        .add_extension(x509.KeyUsage(False,False,False,False,False,True,True,None,None),True)
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key()),False)
        .sign(ca_key,hashes.SHA256()))
    cert=(x509.CertificateBuilder().subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'localhost')]))
        .issuer_name(ca_name).public_key(key.public_key()).serial_number(x509.random_serial_number())
        .not_valid_before(now-timedelta(minutes=5)).not_valid_after(now+timedelta(days=30))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName('localhost')]),False)
        .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()),False)
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]),False).sign(ca_key,hashes.SHA256()))
    (LAB/'ca.pem').write_bytes(ca.public_bytes(serialization.Encoding.PEM))
    (LAB/'server.pem').write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    (LAB/'server-key.pem').write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
    private=ed25519.Ed25519PrivateKey.generate()
    values={'pepper':secrets.token_urlsafe(48),'policy_private':base64.b64encode(private.private_bytes_raw()).decode(),
        'parent_id':str(uuid4()),'child_id':str(uuid4()),'password':secrets.token_urlsafe(32)}
    (LAB/'private.json').write_text(json.dumps(values))
    configure()
    from alembic import command
    from alembic.config import Config
    config=Config(str(REPO/'server/alembic.ini'))
    config.set_main_option('sqlalchemy.url',os.environ['OGK_DATABASE_URL'])
    command.upgrade(config,'head')
    from server.app.db.session import SessionLocal
    from server.app.models.entities import User,Child
    from server.app.auth.security import hash_password,utc_now
    with SessionLocal() as db:
        db.add(User(id=values['parent_id'],email='parent@windows-lab.test',password_hash=hash_password(values['password']),role='parent',created_at=utc_now()))
        db.flush()
        db.add(Child(id=values['child_id'],owner_id=values['parent_id'],display_name='Windows lab Child',timezone='Asia/Bangkok'))
        db.commit()
    guid=json.loads(powershell("@((Get-NetAdapter | Where-Object Status -eq 'Up').InterfaceGuid | ForEach-Object { ([Guid]$_).ToString().ToUpperInvariant() }) | ConvertTo-Json -Compress"))
    if not isinstance(guid,str):
        raise RuntimeError('Exactly one active adapter is required for this disposable lab')
    driver=WindowsDNSDriver('10.0.2.3',lambda:False)
    original=driver.read(guid)
    from dataclasses import asdict
    (LAB/'original-dns.json').write_text(json.dumps(asdict(original)))
    network={'server':{'url':'https://localhost:8443','pins':[spki_sha256_pin(cert.public_bytes(serialization.Encoding.DER))],
        'ca_bundle':str(LAB/'ca.pem'),'policy_poll_seconds':2,'policy_keys':{'windows-lab':base64.b64encode(private.public_key().public_bytes_raw()).decode()}},
        'dns':{'enabled':True,'upstream':'10.0.2.3','adapter_guids':[guid]}}
    (LAB/'network.json').write_text(json.dumps(network))
    (LAB/'certificate-v2').touch()


def selector_loop():
    import asyncio
    return asyncio.SelectorEventLoop()


def serve():
    configure()
    import uvicorn
    # The configured HTTPS origin is localhost. Bind both loopback families:
    # Windows otherwise spends about two seconds refusing ::1 before IPv4.
    uvicorn.run('server.app.main:app',host='localhost',port=8443,ssl_certfile=str(LAB/'server.pem'),
        ssl_keyfile=str(LAB/'server-key.pem'),loop='scripts.tv2_lab_backend:selector_loop',http='h11',
        log_level='warning',access_log=False)


if __name__=='__main__':
    os.chdir(REPO)
    if '--prepare' in sys.argv:
        prepare()
    else:
        from contextlib import redirect_stdout,redirect_stderr
        import faulthandler
        with open(r'C:\lab\tv2-backend-output.log','w') as output,open(r'C:\lab\tv2-backend-errors.log','w') as errors:
            with redirect_stdout(output),redirect_stderr(errors):
                with open(r'C:\lab\tv2-backend-stacks.log','w') as stacks:
                    faulthandler.dump_traceback_later(60,repeat=True,file=stacks)
                    try:
                        serve()
                    finally:
                        faulthandler.cancel_dump_traceback_later()
