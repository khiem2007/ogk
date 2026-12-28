# Deployment

This guide covers the Backend and Dashboard deployment, with the Windows Agent installed separately on the supervised PC. Start with the [whole-system deployment and acceptance guide](../agent/windows/DEPLOYMENT.md) for lab accounts, HTTPS, enrollment, Tray, DNS and stability checks. The Dockerfile builds Dashboard in API mode and copies `dashboard/dist` into the server image. FastAPI serves the UI at `/`; Nginx forwards UI, API and WebSocket traffic to the same backend. Rebuild the image after frontend changes. Static serving has automated HTTP coverage; the updated Compose image still needs a real deployment check.

Compose runs one FastAPI worker with SQLite on a persistent volume behind Nginx. The app port is internal to the Compose network; only HTTPS port 443 is published. Nginx accepts TLS 1.2 and TLS 1.3. The mounted certificate must include the hostname used by agents.

## Configure and start

1. Copy `.env.example` to `.env` in this directory and set unique production values. Keep `.env` and all key/certificate files out of source control.
   - Generate an enrollment pepper with `python -c "import secrets; print(secrets.token_urlsafe(32))"`.
   - Generate the Ed25519 seed with `python -c "import base64, secrets; print(base64.b64encode(secrets.token_bytes(32)).decode())"`. Set a stable `OGK_POLICY_SIGNING_KEY_ID`; provision the corresponding public key to agents using `OGK_POLICY_VERIFY_PUBLIC_KEYS`.
   - Generate the AES-GCM key ring and separate blind-index key with `python -c "import base64,json,secrets; kid='ogk-data-v1'; print('OGK_DATA_ENCRYPTION_KEYS='+json.dumps({kid:base64.b64encode(secrets.token_bytes(32)).decode()},separators=(',',':'))); print('OGK_ACTIVE_DATA_ENCRYPTION_KEY_ID='+kid); print('OGK_LOOKUP_HMAC_KEY='+base64.b64encode(secrets.token_bytes(32)).decode()); print('OGK_LOOKUP_HMAC_KEY_ID=ogk-lookup-v1')"`. Store output only in the secret manager/environment; the lookup key ID and HMAC key must remain stable for existing indexes.
   - `OGK_POLICY_SIGNING_PRIVATE_KEY`, AES data keys, and lookup HMAC key are base64-encoded 32-byte values (the data-key setting is a JSON key ring). Production startup rejects missing or malformed values.
2. Obtain a trusted certificate and private key for the deployment hostname. Place `fullchain.pem` and `privkey.pem` in `deploy/certs/`; Compose mounts this directory read-only. Do not use a test/fixture key for deployment.
3. From the repository root, build and start:

   ```powershell
   docker compose --env-file deploy/.env -f deploy/docker-compose.yml up -d --build
   ```

4. Confirm the application is healthy and inspect the TLS protocol:

   ```powershell
   docker compose --env-file deploy/.env -f deploy/docker-compose.yml ps
   docker compose --env-file deploy/.env -f deploy/docker-compose.yml exec proxy nginx -T
   openssl s_client -connect <hostname>:443 -servername <hostname> -tls1_2
   ```

The database volume is mounted at `/data/ogk.db`; migrations run at app startup before Uvicorn starts. Keep one worker while using SQLite. The app is not directly published, and the proxy has no plaintext HTTP listener.

For an existing pre-encryption database, do not let the app start against legacy rows. Stop it, apply the schema revision in a one-off container, run the backup-first data migration, then start the app:

```powershell
docker compose --env-file deploy/.env -f deploy/docker-compose.yml stop app proxy
docker compose --env-file deploy/.env -f deploy/docker-compose.yml run --rm --no-deps app python -m alembic -c server/alembic.ini upgrade head
docker compose --env-file deploy/.env -f deploy/docker-compose.yml run --rm --no-deps app python -m server.app.db.encrypt --database /data/ogk.db --backup /backups/ogk-pre-aes.sqlite3 --confirm
docker compose --env-file deploy/.env -f deploy/docker-compose.yml up -d app proxy
```

The migration backup contains the legacy plaintext values. Keep `/backups` on an encrypted, access-restricted volume and preserve the matching AES key material separately from the database.

## Agent TLS pinning

The agent transport requires an `https://` origin, normal certificate-chain and hostname validation, TLS 1.2 or newer, and at least one SHA-256 SPKI pin. Configure `OGK_AGENT_SERVER_URL` and `OGK_AGENT_SPKI_PINS` on the agent; the latter is a JSON array such as `["sha256/<active-pin>","sha256/<backup-pin>"]`. `OGK_AGENT_CA_BUNDLE` can select a managed CA bundle; it cannot disable verification.

Compute the pin from the leaf certificate's public key with `python -m agent.net.pin_tool deploy/certs/fullchain.pem` and provision the active and backup pins before certificate rotation. Deploy a certificate whose SPKI matches one configured pin, verify agent connectivity, then remove the retired pin only after managed devices have received the replacement configuration. A CA/hostname error or pin mismatch fails closed; the transport does not retry over HTTP. Do not log request authorization headers or credential bodies.

Policy snapshots use Ed25519 independently of TLS. For a signing-key rotation, distribute the new public key while retaining the old key ID in `OGK_POLICY_VERIFY_PUBLIC_KEYS`; remove the old key only after agents have received snapshots signed by the new key.

## SQLite backup and restore

Create a consistent online backup while the service is running. SQLite's backup API includes committed WAL data; the command verifies SQLite integrity, foreign keys, and the Alembic revision before publishing the backup. Compose provides a separate persistent `/backups` volume; use a new destination name:

```powershell
docker compose --env-file deploy/.env -f deploy/docker-compose.yml exec app python -m server.app.db.backup backup --database /data/ogk.db --destination /backups/ogk-<unique-name>.sqlite3
```

Treat this volume as sensitive child/family data. Restrict host access and configure encrypted storage/backups at the infrastructure layer; do not save live data inside the image or repository.

For restore, stop the app first so no process has the target database open. The command stages and verifies the restored database before atomic replacement, and retains a verified pre-restore backup beside the target:

```powershell
docker compose --env-file deploy/.env -f deploy/docker-compose.yml stop app
docker compose --env-file deploy/.env -f deploy/docker-compose.yml run --rm app python -m server.app.db.backup restore --source /backups/ogk-<unique-name>.sqlite3 --database /data/ogk.db
docker compose --env-file deploy/.env -f deploy/docker-compose.yml up -d app proxy
```

Review the command output and health check before treating recovery as complete. Protect backups with the host's access controls and encryption-at-rest policy; do not place live backups under a web-served directory.
