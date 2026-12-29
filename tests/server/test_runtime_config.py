import base64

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
        "OGK_FIELD_ENCRYPTION_KEY": base64.b64encode(bytes(range(32))).decode("ascii"),
    }


def test_development_config_does_not_require_production_secrets() -> None:
    validate_runtime_config({"OGK_ENV": "development"})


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
        "OGK_FIELD_ENCRYPTION_KEY",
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
        ("OGK_FIELD_ENCRYPTION_KEY", "not-base64", "base64-encoded"),
        ("OGK_FIELD_ENCRYPTION_KEY", base64.b64encode(b"short").decode("ascii"), "32 bytes"),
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


def test_retention_config_validation() -> None:
    from server.app.config import get_retention_enabled, get_retention_interval_seconds

    assert get_retention_enabled({}) is True
    assert get_retention_enabled({"OGK_RETENTION_ENABLED": "false"}) is False
    assert get_retention_interval_seconds({}) == 86400.0
    assert get_retention_interval_seconds({"OGK_RETENTION_INTERVAL_SECONDS": "300"}) == 300.0

    with pytest.raises(ValueError, match="greater than 0"):
        validate_runtime_config({"OGK_ENV": "development", "OGK_RETENTION_INTERVAL_SECONDS": "0"})

    prod = _production_config()
    prod["OGK_RETENTION_INTERVAL_SECONDS"] = "10"
    with pytest.raises(ValueError, match="at least 60 seconds"):
        validate_runtime_config(prod)
