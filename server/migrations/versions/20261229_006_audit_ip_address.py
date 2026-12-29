"""Add source IP address column to audit_logs for F4.3 compliance.

Revision ID: 20261229_006
Revises: 20261128_005
Create Date: 2026-12-29
"""

from alembic import op
import sqlalchemy as sa

revision = "20261229_006"
down_revision = "20261128_005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Bổ sung cột ip_address vào bảng audit_logs nếu chưa tồn tại (tương thích nâng cấp DB cũ và tạo mới)."""
    bind = op.get_bind()
    columns = {col["name"] for col in sa.inspect(bind).get_columns("audit_logs")}
    if "ip_address" not in columns:
        op.add_column("audit_logs", sa.Column("ip_address", sa.String(length=64), nullable=True))


def downgrade() -> None:
    """Gỡ cột ip_address khỏi bảng audit_logs (dùng batch_alter_table tương thích SQLite)."""
    bind = op.get_bind()
    columns = {col["name"] for col in sa.inspect(bind).get_columns("audit_logs")}
    if "ip_address" in columns:
        with op.batch_alter_table("audit_logs") as batch_op:
            batch_op.drop_column("ip_address")
