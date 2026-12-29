import os
from collections.abc import Mapping
from pathlib import Path


DEFAULT_DATABASE_URL = "sqlite:///./runtime/ogk.db"
DEFAULT_RETENTION_INTERVAL_SECONDS = 86400.0


def get_database_url() -> str:
    """Đọc OGK_DATABASE_URL; nếu chưa đặt thì dùng SQLite runtime/ogk.db cho môi trường phát triển."""
    return os.getenv("OGK_DATABASE_URL", DEFAULT_DATABASE_URL)


def get_retention_enabled(environ: Mapping[str, str] | None = None) -> bool:
    """Đọc OGK_RETENTION_ENABLED (mặc định bật) để điều khiển tác vụ tự động dọn dữ liệu 90 ngày."""
    config = os.environ if environ is None else environ
    raw = config.get("OGK_RETENTION_ENABLED", "true").strip().lower()
    return raw not in {"0", "false", "no", "off"}


def get_retention_interval_seconds(environ: Mapping[str, str] | None = None) -> float:
    """Đọc chu kỳ chạy tác vụ tự động dọn dữ liệu (giây), mặc định 86400 giây (24 giờ)."""
    config = os.environ if environ is None else environ
    raw = config.get("OGK_RETENTION_INTERVAL_SECONDS", "").strip()
    if not raw:
        return DEFAULT_RETENTION_INTERVAL_SECONDS
    try:
        value = float(raw)
    except ValueError as exc:
        raise ValueError("OGK_RETENTION_INTERVAL_SECONDS must be a positive number") from exc
    if value <= 0:
        raise ValueError("OGK_RETENTION_INTERVAL_SECONDS must be greater than 0")
    return value


def validate_runtime_config(environ: Mapping[str, str] | None = None) -> None:
    """Kiểm tra tên môi trường và bắt buộc URL DB cùng pepper/khóa ký hợp lệ trước khi chạy production."""
    config = os.environ if environ is None else environ
    environment = config.get("OGK_ENV", "development").strip().lower()
    if environment not in {"development", "test", "production", "prod"}:
        raise ValueError("OGK_ENV must be development, test, or production")
    retention_interval = get_retention_interval_seconds(config)
    if environment in {"production", "prod"} and retention_interval < 60:
        raise ValueError("Production OGK_RETENTION_INTERVAL_SECONDS must be at least 60 seconds")
    if environment not in {"production", "prod"}:
        return

    required = (
        "OGK_DATABASE_URL",
        "OGK_ENROLLMENT_PEPPER",
        "OGK_POLICY_SIGNING_KEY_ID",
        "OGK_POLICY_SIGNING_PRIVATE_KEY",
        "OGK_FIELD_ENCRYPTION_KEY",
    )
    missing = [name for name in required if not config.get(name, "").strip()]
    if missing:
        raise ValueError(f"Missing production configuration: {', '.join(missing)}")

    database_url = config["OGK_DATABASE_URL"].strip()
    if not database_url.startswith("sqlite:///") or database_url.endswith(":memory:"):
        raise ValueError("Production OGK_DATABASE_URL must be a file-backed SQLite URL")
    if len(config["OGK_ENROLLMENT_PEPPER"].encode("utf-8")) < 32:
        raise ValueError("Production OGK_ENROLLMENT_PEPPER must contain at least 32 bytes")

    from contracts.policy_signing import decode_private_key, validate_policy_key_id
    from server.app.auth.encryption import decode_encryption_key

    validate_policy_key_id(config["OGK_POLICY_SIGNING_KEY_ID"].strip())
    decode_private_key(config["OGK_POLICY_SIGNING_PRIVATE_KEY"].strip())
    decode_encryption_key(config["OGK_FIELD_ENCRYPTION_KEY"].strip())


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
