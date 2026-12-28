"""Drop `users.notification_preferences`, which no code has ever read or written.

Every row still holds the server default, so downgrade restores the column without loss.

Revision ID: 0028_drop_notification_prefs
Revises: 0027_reset_action_status_cleanup
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0028_drop_notification_prefs"
down_revision: str | None = "0027_reset_action_status_cleanup"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_column("users", "notification_preferences")


def downgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "notification_preferences",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text(
                '\'{"overdue_task_alerts": true, "dormant_roadmap_reminders": true}\'::jsonb'
            ),
        ),
    )
