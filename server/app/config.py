import os
from collections.abc import Mapping
from pathlib import Path

from contracts.storage_encryption import StorageCipher


DEFAULT_DATABASE_URL = "sqlite:///./runtime/ogk.db"


def get_database_url() -> str:
    """Đọc OGK_DATABASE_URL; nếu chưa đặt thì dùng SQLite runtime/ogk.db cho môi trường phát triển."""
    return os.getenv("OGK_DATABASE_URL", DEFAULT_DATABASE_URL)


def validate_runtime_config(environ: Mapping[str, str] | None = None) -> None:
    """Kiểm tra tên môi trường và bắt buộc URL DB cùng pepper/khóa ký hợp lệ trước khi chạy production."""
    config = os.environ if environ is None else environ
    environment = config.get("OGK_ENV", "development").strip().lower()
    if environment not in {"development", "test", "production", "prod"}:
        raise ValueError("OGK_ENV must be development, test, or production")
    if environment not in {"production", "prod"}:
        StorageCipher.from_environment(config)
        return

    required = (
        "OGK_DATABASE_URL",
        "OGK_ENROLLMENT_PEPPER",
        "OGK_POLICY_SIGNING_KEY_ID",
        "OGK_POLICY_SIGNING_PRIVATE_KEY",
        "OGK_DATA_ENCRYPTION_KEYS",
        "OGK_ACTIVE_DATA_ENCRYPTION_KEY_ID",
        "OGK_LOOKUP_HMAC_KEY",
        "OGK_LOOKUP_HMAC_KEY_ID",
    )
    missing = [name for name in required if not config.get(name, "").strip()]
    if missing:
        raise ValueError(f"Missing production configuration: {', '.join(missing)}")

    database_url = config["OGK_DATABASE_URL"].strip()
    if not database_url.startswith("sqlite:///") or database_url.endswith(":memory:"):
        raise ValueError("Production OGK_DATABASE_URL must be a file-backed SQLite URL")
    if len(config["OGK_ENROLLMENT_PEPPER"].encode("utf-8")) < 32:
        raise ValueError("Production OGK_ENROLLMENT_PEPPER must contain at least 32 bytes")

    StorageCipher.from_environment(config)

    from contracts.policy_signing import decode_private_key, validate_policy_key_id

    validate_policy_key_id(config["OGK_POLICY_SIGNING_KEY_ID"].strip())
    decode_private_key(config["OGK_POLICY_SIGNING_PRIVATE_KEY"].strip())


def ensure_sqlite_parent(database_url: str) -> None:
    """Tạo thư mục cha của file SQLite nếu chưa tồn tại; bỏ qua memory DB và loại database khác."""
    if not database_url.startswith("sqlite:"):
        return

    raw_path = database_url.split(":///", 1)[-1]
    if raw_path in ("", ":memory:"):
        return

    if raw_path.startswith("/"):
        database_path = Path(raw_path)
    else:
        database_path = Path.cwd() / raw_path
    database_path.parent.mkdir(parents=True, exist_ok=True)
