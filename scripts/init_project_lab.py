"""Initialize a fresh Windows lab directory already protected by the launcher ACL."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import base64, ipaddress, json, os, secrets
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ed25519, rsa
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

lab = Path(os.environ['OGK_LAB_DIR']).resolve()
if any(lab.iterdir()):
    raise SystemExit('Lab must be empty; existing material was not changed.')
now = datetime.now(timezone.utc)
ca_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
leaf_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
ca_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'OGK Project Lab CA')])
ca = (x509.CertificateBuilder().subject_name(ca_name).issuer_name(ca_name)
      .public_key(ca_key.public_key()).serial_number(x509.random_serial_number())
      .not_valid_before(now-timedelta(minutes=5)).not_valid_after(now+timedelta(days=30))
      .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
      .add_extension(x509.KeyUsage(False,False,False,False,False,True,True,None,None), critical=True)
      .add_extension(x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key()), critical=False)
      .sign(ca_key, hashes.SHA256()))
leaf = (x509.CertificateBuilder()
        .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'localhost')]))
        .issuer_name(ca_name).public_key(leaf_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now-timedelta(minutes=5)).not_valid_after(now+timedelta(days=30))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()), critical=False)
        .add_extension(x509.SubjectAlternativeName([
            x509.DNSName('localhost'), x509.IPAddress(ipaddress.ip_address('127.0.0.1')),
            x509.IPAddress(ipaddress.ip_address('::1'))]), critical=False)
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
        .sign(ca_key, hashes.SHA256()))
(lab/'ca.pem').write_bytes(ca.public_bytes(serialization.Encoding.PEM))
(lab/'server.pem').write_bytes(leaf.public_bytes(serialization.Encoding.PEM))
(lab/'server-key.pem').write_bytes(leaf_key.private_bytes(serialization.Encoding.PEM,
    serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
signer = ed25519.Ed25519PrivateKey.generate()
public = base64.b64encode(signer.public_key().public_bytes_raw()).decode()
settings = {
    'OGK_ENV': 'development',
    'OGK_DATABASE_URL': 'sqlite:///'+(lab/'server.db').as_posix(),
    'OGK_ENROLLMENT_PEPPER': secrets.token_urlsafe(48),
    'OGK_POLICY_SIGNING_KEY_ID': 'project-lab',
    'OGK_POLICY_SIGNING_PRIVATE_KEY': base64.b64encode(signer.private_bytes_raw()).decode(),
    'OGK_DATA_ENCRYPTION_KEYS': json.dumps({
        'project-lab-data-v1': base64.b64encode(secrets.token_bytes(32)).decode(),
    }, separators=(',', ':')),
    'OGK_ACTIVE_DATA_ENCRYPTION_KEY_ID': 'project-lab-data-v1',
    'OGK_LOOKUP_HMAC_KEY': base64.b64encode(secrets.token_bytes(32)).decode(),
    'OGK_LOOKUP_HMAC_KEY_ID': 'project-lab-lookup-v1',
}
(lab/'server.env.json').write_text(json.dumps(settings, indent=2), encoding='utf-8')
os.environ.update(settings)
from alembic import command
from alembic.config import Config
command.upgrade(Config('server/alembic.ini'), 'head')
from server.app.auth.security import hash_password, utc_now
from server.app.db.session import SessionLocal
from server.app.models.entities import User, Child
accounts = {'parent_email': 'lab-parent@ogk.local', 'parent_password': secrets.token_urlsafe(18),
            'child_email': 'lab-child@ogk.local', 'child_password': secrets.token_urlsafe(18)}
parent_id, child_id = str(uuid4()), str(uuid4())
with SessionLocal() as db:
    db.add(User(id=parent_id, email=accounts['parent_email'],
                password_hash=hash_password(accounts['parent_password']), role='parent', created_at=utc_now()))
    db.flush()
    db.add(Child(id=child_id, owner_id=parent_id, display_name='Child Lab',
                 age_band='9-11', timezone='Asia/Ho_Chi_Minh'))
    db.flush()
    db.add(User(id=str(uuid4()), email=accounts['child_email'], child_id=child_id,
                password_hash=hash_password(accounts['child_password']), role='child-view', created_at=utc_now()))
    db.commit()
(lab/'accounts.json').write_text(json.dumps(accounts, indent=2), encoding='utf-8')
from agent.net.https import spki_sha256_pin
network = {'server': {'url': 'https://127.0.0.1:8443',
           'pins': [spki_sha256_pin(leaf.public_bytes(serialization.Encoding.DER))],
           'ca_bundle': str(lab/'ca.pem'), 'policy_keys': {'project-lab': public}},
           'dns': {'enabled': False}}
(lab/'network.json').write_text(json.dumps(network, indent=2), encoding='utf-8')
print('Lab initialized. Read accounts.json locally; do not share secrets.')
