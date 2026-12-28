import base64
import json

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient

from server.app.config import validate_runtime_config


def _production_config() -> dict[str, str]:
    private_key = Ed25519PrivateKey.generate().private_bytes(
        serialization.Encoding.Raw,
        serialization.PrivateFormat.Raw,
        serialization.NoEncryption(),
    )
    return {
        "OGK_ENV": "production",
        "OGK_DATABASE_URL": "sqlite:////data/ogk.db",
        "OGK_ENROLLMENT_PEPPER": "p" * 32,
        "OGK_POLICY_SIGNING_KEY_ID": "prod-key",
        "OGK_POLICY_SIGNING_PRIVATE_KEY": base64.b64encode(private_key).decode("ascii"),
        "OGK_DATA_ENCRYPTION_KEYS": json.dumps(
            {"prod-key-1": base64.b64encode(bytes(range(32))).decode("ascii")}
        ),
        "OGK_ACTIVE_DATA_ENCRYPTION_KEY_ID": "prod-key-1",
        "OGK_LOOKUP_HMAC_KEY": base64.b64encode(bytes(range(32, 64))).decode("ascii"),
        "OGK_LOOKUP_HMAC_KEY_ID": "lookup-1",
    }


def test_development_config_does_not_require_production_secrets() -> None:
    config = _production_config()
    config["OGK_ENV"] = "development"
    validate_runtime_config(config)


def test_production_config_requires_all_secrets() -> None:
    with pytest.raises(ValueError, match="OGK_DATABASE_URL"):
        validate_runtime_config({"OGK_ENV": "production"})


def test_application_startup_rejects_missing_production_config(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OGK_ENV", "production")
    for name in (
        "OGK_DATABASE_URL",
        "OGK_ENROLLMENT_PEPPER",
        "OGK_POLICY_SIGNING_KEY_ID",
        "OGK_POLICY_SIGNING_PRIVATE_KEY",
    ):
        monkeypatch.delenv(name, raising=False)

    from server.app.main import app

    with pytest.raises(ValueError, match="Missing production configuration"):
        with TestClient(app):
            pass


def test_production_config_accepts_valid_file_database_and_signing_key() -> None:
    validate_runtime_config(_production_config())


@pytest.mark.parametrize(
    ("name", "value", "message"),
    [
        ("OGK_ENROLLMENT_PEPPER", "short", "at least 32 bytes"),
        ("OGK_DATABASE_URL", "sqlite:///:memory:", "file-backed"),
        ("OGK_POLICY_SIGNING_PRIVATE_KEY", "not-base64", "base64-encoded"),
    ],
)
def test_production_config_rejects_invalid_values(
    name: str,
    value: str,
    message: str,
) -> None:
    config = _production_config()
    config[name] = value
    with pytest.raises(ValueError, match=message):
        validate_runtime_config(config)
