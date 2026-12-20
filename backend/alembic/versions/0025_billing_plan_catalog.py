"""Version paid catalog and snapshot purchased entitlement terms.

Revision ID: 0025_billing_plan_catalog
Revises: 0024_ai_provider_cfg_trigger
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0025_billing_plan_catalog"
down_revision: str | None = "0024_ai_provider_cfg_trigger"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "billing_plan_versions",
        sa.Column("version", sa.Integer(), primary_key=True),
        sa.Column("catalog", postgresql.JSONB(), nullable=False),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("version > 0", name="chk_billing_plan_version"),
    )
    op.add_column(
        "payment_transactions", sa.Column("plan_snapshot", postgresql.JSONB(), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("payment_transactions", "plan_snapshot")
    op.drop_table("billing_plan_versions")
