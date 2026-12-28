"""SQLAlchemy type for authenticated encryption of sensitive text columns."""

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.types import Text, TypeDecorator

from contracts.storage_encryption import StorageCipher


ENCRYPTED_TEXT_COLUMNS = (
    ("users", "email", "users.email"),
    ("children", "display_name", "children.display_name"),
    ("devices", "windows_sid", "devices.windows_sid"),
    ("devices", "name", "devices.name"),
    ("login_attempts", "email", "login_attempts.email"),
    ("login_attempts", "ip_address", "login_attempts.ip_address"),
    ("policies", "document_json", "policies.document_json"),
    ("app_catalog", "display_name", "app_catalog.display_name"),
    ("app_catalog", "normalized_exe_name", "app_catalog.normalized_exe_name"),
    ("app_catalog", "normalized_path", "app_catalog.normalized_path"),
    ("device_events", "payload_json", "device_events.payload_json"),
    ("requests", "payload_json", "requests.payload_json"),
    ("requests", "reason", "requests.reason"),
    ("grants", "scope_json", "grants.scope_json"),
    ("commands", "payload_json", "commands.payload_json"),
    ("commands", "result_json", "commands.result_json"),
    ("audit_logs", "before_json", "audit_logs.before_json"),
    ("audit_logs", "after_json", "audit_logs.after_json"),
    ("enrollment_attempts", "ip_address", "enrollment_attempts.ip_address"),
)

_REQUIRED_LOOKUP_COLUMNS = (
    ("users", "email", "email_index"),
    ("devices", "windows_sid", "windows_sid_index"),
    ("login_attempts", "email", "email_index"),
    ("login_attempts", "ip_address", "ip_address_index"),
    ("enrollment_attempts", "ip_address", "ip_address_index"),
)


class EncryptedText(TypeDecorator[str]):
    impl = Text
    cache_ok = True

    def __init__(self, context: str) -> None:
        if not context:
            raise ValueError("encrypted column context is required")
        self.context = context
        super().__init__()

    def process_bind_param(self, value: str | None, dialect) -> str | None:
        if value is None:
            return None
        return StorageCipher.from_environment().encrypt_text(value, context=self.context)

    def process_result_value(self, value: str | None, dialect) -> str | None:
        if value is None:
            return None
        cipher = StorageCipher.from_environment()
        if not cipher.is_envelope(value):
            raise ValueError(
                f"unencrypted legacy value in {self.context}; run the explicit storage migration"
            )
        return cipher.decrypt_text(value, context=self.context)


def verify_encrypted_database(engine: Engine) -> None:
    """Reject production startup unless the schema and all stored values are encrypted."""
    tables = set(inspect(engine).get_table_names())
    required_tables = {table for table, _, _ in ENCRYPTED_TEXT_COLUMNS}
    if not required_tables.issubset(tables):
        raise RuntimeError("encrypted storage schema is incomplete; run Alembic upgrade head")

    cipher = StorageCipher.from_environment()
    with engine.connect() as connection:
        for table, column, context in ENCRYPTED_TEXT_COLUMNS:
            found = connection.execute(
                text(
                    f'SELECT "{column}" FROM "{table}" '
                    f'WHERE "{column}" IS NOT NULL AND "{column}" NOT LIKE :prefix LIMIT 1'
                ),
                {"prefix": "ogkenc:v1:%"},
            ).first()
            if found is not None:
                raise RuntimeError(
                    f"unencrypted legacy values remain in {table}.{column}; "
                    "run the explicit storage migration before starting the server"
                )
            sample = connection.execute(
                text(f'SELECT "{column}" FROM "{table}" WHERE "{column}" IS NOT NULL LIMIT 1')
            ).first()
            if sample is not None:
                cipher.decrypt_text(sample[0], context=context)

        for table, value_column, index_column in _REQUIRED_LOOKUP_COLUMNS:
            missing = connection.execute(
                text(
                    f'SELECT 1 FROM "{table}" WHERE "{value_column}" IS NOT NULL '
                    f'AND "{index_column}" IS NULL LIMIT 1'
                )
            ).first()
            if missing is not None:
                raise RuntimeError(
                    f"blind indexes are missing in {table}.{index_column}; "
                    "run the explicit storage migration before starting the server"
                )
