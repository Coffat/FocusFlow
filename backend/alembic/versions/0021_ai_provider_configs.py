"""Admin provider configuration history, initially empty (WP6).

Approved additional table by user 04/12/2026: 36 -> 37 tables.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0021_ai_provider_configs"
down_revision: str | None = "0020_review_cycles_revision"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "ai_provider_configs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("provider", sa.String(30), nullable=False),
        sa.Column("base_url", sa.String(2048)),
        sa.Column("api_key_encrypted", sa.Text()),
        sa.Column("api_key_last4", sa.String(4)),
        sa.Column("model", sa.String(200), nullable=False),
        sa.Column("model_low", sa.String(200)),
        sa.Column("model_medium", sa.String(200)),
        sa.Column("model_high", sa.String(200)),
        sa.Column("thinking_control", sa.String(30), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("updated_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "provider IN ('gemini','openai','anthropic')", name="chk_ai_config_provider"
        ),
        sa.CheckConstraint(
            "thinking_control IN ('model_suffix','param')", name="chk_ai_config_thinking"
        ),
        sa.CheckConstraint("version > 0", name="chk_ai_config_version"),
    )
    op.create_index(
        "uq_ai_provider_config_active",
        "ai_provider_configs",
        ["is_active"],
        unique=True,
        postgresql_where=sa.text("is_active"),
    )
    # No seed: an empty table must preserve Hydrogen via existing env settings.


def downgrade() -> None:
    op.drop_index("uq_ai_provider_config_active", table_name="ai_provider_configs")
    op.drop_table("ai_provider_configs")
