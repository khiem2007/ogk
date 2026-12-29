"""Add blind index column for AES-GCM encrypted device windows_sid (F5.5).

Revision ID: 20261229_007
Revises: 20261229_006
Create Date: 2026-12-29
"""

from alembic import op
import sqlalchemy as sa

revision = "20261229_007"
down_revision = "20261229_006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Bổ sung cột windows_sid_hash và chỉ mục duy nhất phục vụ tra cứu SID khi windows_sid được mã hóa AES-GCM."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {col["name"] for col in inspector.get_columns("devices")}
    if "windows_sid_hash" not in columns:
        op.add_column("devices", sa.Column("windows_sid_hash", sa.String(length=64), nullable=True))
    indexes = {idx["name"] for idx in inspector.get_indexes("devices")}
    if "ux_devices_windows_sid_hash" not in indexes:
        op.create_index("ux_devices_windows_sid_hash", "devices", ["windows_sid_hash"], unique=True)


def downgrade() -> None:
    """Gỡ chỉ mục và cột windows_sid_hash (tương thích SQLite qua batch_alter_table)."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    indexes = {idx["name"] for idx in inspector.get_indexes("devices")}
    if "ux_devices_windows_sid_hash" in indexes:
        op.drop_index("ux_devices_windows_sid_hash", table_name="devices")
    columns = {col["name"] for col in inspector.get_columns("devices")}
    if "windows_sid_hash" in columns:
        with op.batch_alter_table("devices") as batch_op:
            batch_op.drop_column("windows_sid_hash")
