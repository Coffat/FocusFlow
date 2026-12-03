"""Add nullable phase_name and phase_order columns to milestones (0017).

Revision ID: 0017_milestone_phase_grouping
Revises: 0016_multi_gateway_billing
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0017_milestone_phase_grouping"
down_revision: str | None = "0016_multi_gateway_billing"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "milestones",
        sa.Column("phase_name", sa.String(length=120), nullable=True),
        schema="public",
    )
    op.add_column(
        "milestones",
        sa.Column("phase_order", sa.Integer(), nullable=True),
        schema="public",
    )
    op.create_check_constraint(
        "ck_milestones_phase_order_positive",
        "milestones",
        "phase_order IS NULL OR phase_order >= 1",
        schema="public",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_milestones_phase_order_positive",
        "milestones",
        schema="public",
        type_="check",
    )
    op.drop_column("milestones", "phase_order", schema="public")
    op.drop_column("milestones", "phase_name", schema="public")
