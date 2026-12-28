"""Add keyed indexes required by encrypted searchable identifiers.

Revision ID: 20261129_006
Revises: 20261128_005
Create Date: 2026-11-29
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect


revision = "20261129_006"
down_revision = "20261128_005"
branch_labels = None
depends_on = None


_INDEXES = (
    ("uq_users_email_index", "users", ["email_index"], True),
    ("uq_devices_windows_sid_index", "devices", ["windows_sid_index"], True),
    ("uq_login_attempt_email_ip_index", "login_attempts", ["email_index", "ip_address_index"], True),
    ("uq_enrollment_attempts_ip_index", "enrollment_attempts", ["ip_address_index"], True),
)

_COLUMNS = (
    ("users", "email_index"),
    ("devices", "windows_sid_index"),
    ("login_attempts", "email_index"),
    ("login_attempts", "ip_address_index"),
    ("enrollment_attempts", "ip_address_index"),
)


def upgrade() -> None:
    """Add nullable index columns so an explicit, backed-up data migration can populate them."""
    bind = op.get_bind()
    inspector = inspect(bind)
    for table_name, column_name in _COLUMNS:
        columns = {column["name"] for column in inspector.get_columns(table_name)}
        if column_name not in columns:
            op.add_column(table_name, sa.Column(column_name, sa.String(length=160), nullable=True))
            inspector = inspect(bind)

    for index_name, table_name, column_names, unique in _INDEXES:
        primary_key = inspector.get_pk_constraint(table_name).get("constrained_columns", [])
        if table_name == "enrollment_attempts" and column_names == ["ip_address_index"]:
            if "ip_address_index" in primary_key:
                continue
        indexes = {index["name"] for index in inspector.get_indexes(table_name)}
        if index_name not in indexes:
            op.create_index(index_name, table_name, column_names, unique=unique)
            inspector = inspect(bind)


def downgrade() -> None:
    """Refuse schema downgrade because data may already contain AES-GCM envelopes."""
    raise RuntimeError(
        "Storage-encryption schema cannot be downgraded safely; restore the pre-migration backup instead."
    )
