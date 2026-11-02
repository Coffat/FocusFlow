"""Add notification_preferences JSONB column to users (0018).

Revision ID: 0018_user_notification_prefs
Revises: 0017_milestone_phase_grouping
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0018_user_notification_prefs"
down_revision: str | None = "0017_milestone_phase_grouping"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_DEFAULT_NOTIFICATION_PREFS_SQL = (
    '\'{"overdue_task_alerts": true, "dormant_roadmap_reminders": true}\'::jsonb'
)


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "notification_preferences",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text(_DEFAULT_NOTIFICATION_PREFS_SQL),
        ),
        schema="public",
    )


def downgrade() -> None:
    op.drop_column("users", "notification_preferences", schema="public")
