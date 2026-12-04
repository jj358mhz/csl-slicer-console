"""add failover_groups table and failover poll columns on uplynk_accounts

Revision ID: a3c8e5f17d42
Revises: a1c4e8f27b35
Create Date: 2026-12-03 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a3c8e5f17d42"
down_revision: str | None = "a1c4e8f27b35"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "failover_groups",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("uplynk_account_id", sa.Integer(), nullable=False),
        sa.Column("group_id", sa.String(length=100), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("mode", sa.String(length=20), nullable=True),
        sa.Column("auto_failback", sa.Boolean(), nullable=True),
        sa.Column("hot_warm", sa.Integer(), nullable=True),
        sa.Column("active_slicer_id", sa.String(length=100), nullable=True),
        sa.Column("failover_time_ms", sa.BigInteger(), nullable=True),
        sa.Column("channels_json", sa.Text(), nullable=False),
        sa.Column("members_json", sa.Text(), nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["uplynk_account_id"], ["uplynk_accounts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("uplynk_account_id", "group_id", name="uq_account_failover_group"),
    )
    op.create_index(
        "ix_failover_groups_uplynk_account_id", "failover_groups", ["uplynk_account_id"]
    )
    with op.batch_alter_table("uplynk_accounts") as batch:
        batch.add_column(
            sa.Column("failover_checked_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch.add_column(sa.Column("failover_error", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("uplynk_accounts") as batch:
        batch.drop_column("failover_error")
        batch.drop_column("failover_checked_at")
    op.drop_index("ix_failover_groups_uplynk_account_id", table_name="failover_groups")
    op.drop_table("failover_groups")
